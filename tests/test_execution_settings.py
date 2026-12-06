from unittest.mock import patch

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

import workflow


@pytest.mark.parametrize("use_llm", [False, True])
@pytest.mark.parametrize("followup", [False, True])
def test_saved_settings_survive_rebuild(tmp_path, use_llm, followup):
    database = str(tmp_path / "checkpoints.sqlite")
    config = {"configurable": {"thread_id": "settings-test"}}

    with SqliteSaver.from_conn_string(database) as saver:
        graph = workflow.build_workflow(
            checkpointer=saver,
            use_llm=use_llm,
            enable_followup=followup,
            interrupt_before=["planner"],
        )
        graph.invoke({"service": "checkout"}, config=config)
        state = graph.get_state(config)
        assert state.next == ("planner",)
        assert state.values["execution_settings"] == {
            "version": 1,
            "planner": "gemini" if use_llm else "fixed",
            "enable_followup": followup,
        }

    chosen = []

    def planner(state):
        chosen.append(state["execution_settings"]["planner"])
        return {
            "observations": {},
            "errors": [],
            "trace": ["planner:test-fixture"],
        }

    def executor(state):
        return {"observations": {}, "errors": [], "trace": state["trace"]}

    def dependency(state):
        return {
            "observations": {},
            "errors": [],
            "trace": state["trace"] + ["dependency:test-fixture"],
            "followup_attempts": 1,
        }

    with (
        patch.object(workflow, "plan_node", side_effect=planner),
        patch.object(workflow, "llm_plan_node", side_effect=planner),
        patch.object(workflow, "execute_node", side_effect=executor),
        patch.object(workflow, "dependency_followup_node", side_effect=dependency),
        SqliteSaver.from_conn_string(database) as saver,
    ):
        graph = workflow.build_workflow(
            checkpointer=saver,
            use_llm=not use_llm,
            enable_followup=not followup,
        )
        output = graph.invoke(None, config=config)

    assert chosen == ["gemini" if use_llm else "fixed"]
    assert output.get("followup_attempts", 0) == int(followup)
    assert ("dependency:test-fixture" in output["trace"]) == followup
