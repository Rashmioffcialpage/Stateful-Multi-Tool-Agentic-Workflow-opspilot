from unittest.mock import patch

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from workflow import build_workflow


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_investigation_pauses_and_resumes_for_approval(tmp_path, decision):
    # Synthetic eligible recommendation; not the normal incident conclusion.
    result = {
        "service": "checkout",
        "status": "recommendation_ready",
        "summary": "Synthetic eligible recommendation.",
        "evidence": [{
            "source": "query_metrics",
            "finding": "Synthetic policy-test evidence.",
        }],
        "limitations": ["Synthetic integration test."],
        "recommended_action": "request_rollback_approval",
        "action_executed": False,
    }
    deployments = [
        {
            "deployment_id": "current",
            "service": "checkout",
            "version": "v2",
            "deployed_at": "2026-01-15T10:03:00Z",
            "status": "active",
        },
        {
            "deployment_id": "previous",
            "service": "checkout",
            "version": "v1",
            "deployed_at": "2026-01-14T09:00:00Z",
            "status": "previous",
        },
    ]
    database = str(tmp_path / "checkpoints.sqlite")
    config = {"configurable": {"thread_id": decision}}

    with (
        patch("workflow.execute_node", return_value={
            "observations": {"get_deployments": deployments},
            "errors": [],
        }),
        patch("workflow.verify_node", return_value={"result": result}),
        SqliteSaver.from_conn_string(database) as saver,
    ):
        graph = build_workflow(checkpointer=saver)
        output = graph.invoke({"service": "checkout"}, config=config)
        assert output["__interrupt__"]
        assert graph.get_state(config).next == ("approval",)
        assert "simulation_outcome" not in output

    # Resume from disk with a newly built graph.
    with SqliteSaver.from_conn_string(database) as saver:
        graph = build_workflow(checkpointer=saver)
        output = graph.invoke(Command(resume=decision), config=config)
        assert output["approval_decision"] == decision
        assert output["result"]["action_executed"] is False
        assert "no deployment was changed" in output["simulation_outcome"]
        assert graph.get_state(config).next == ()
