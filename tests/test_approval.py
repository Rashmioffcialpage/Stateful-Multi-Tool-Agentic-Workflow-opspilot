import pytest

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from approval_demo import build_approval_graph


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_approval_survives_reopening_database(tmp_path, decision):
    database = str(tmp_path / "approvals.sqlite")
    config = {"configurable": {"thread_id": f"test-{decision}"}}

    with SqliteSaver.from_conn_string(database) as saver:
        graph = build_approval_graph(saver)
        output = graph.invoke(
            {"service": "checkout", "target_version": "v1.1.0"},
            config=config,
        )
        assert output["__interrupt__"]
        state = graph.get_state(config)
        assert state.next == ("approval",)
        assert "outcome" not in state.values
        assert "decision" not in state.values

    # Reopen the saved database, as a later process would.
    with SqliteSaver.from_conn_string(database) as saver:
        graph = build_approval_graph(saver)
        graph.invoke(Command(resume=decision), config=config)
        state = graph.get_state(config)

        assert state.next == ()
        assert state.values["decision"] == decision
        assert state.values["simulated"] is True

        if decision == "approve":
            assert state.values["outcome"] == (
                "SIMULATED rollback of checkout to v1.1.0."
            )
        else:
            assert state.values["outcome"] == (
                "Rejected. No simulated rollback performed."
            )


def test_invalid_decision_does_not_produce_outcome(tmp_path):
    database = str(tmp_path / "approvals.sqlite")
    config = {"configurable": {"thread_id": "invalid-decision"}}

    with SqliteSaver.from_conn_string(database) as saver:
        graph = build_approval_graph(saver)
        graph.invoke(
            {"service": "checkout", "target_version": "v1.1.0"},
            config=config,
        )

        with pytest.raises(ValueError, match="approve or reject"):
            graph.invoke(Command(resume="yes"), config=config)

        assert "outcome" not in graph.get_state(config).values
