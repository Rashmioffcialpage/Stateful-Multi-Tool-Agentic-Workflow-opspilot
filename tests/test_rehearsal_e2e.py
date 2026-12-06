from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

import dependency_tool
import mock_service
import seed_data
import timeline
import tools
from workflow import build_workflow


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_real_evidence_reaches_persisted_approval(tmp_path, monkeypatch, decision):
    data = tmp_path / "data"
    monkeypatch.setattr(seed_data, "DATA", data)
    seed_data.main()

    monkeypatch.setattr(tools, "DATABASE", data / "incidents.db")
    monkeypatch.setattr(tools, "RUNBOOKS", data / "runbooks.json")
    monkeypatch.setattr(timeline, "DATABASE", data / "incidents.db")

    database = str(tmp_path / "checkpoints.sqlite")
    config = {"configurable": {"thread_id": f"rehearsal-{decision}"}}

    with TestClient(mock_service.app) as client:
        def local_get(url, **kwargs):
            # TestClient handles the real FastAPI route and JSON response.
            path = httpx.URL(url).path
            return client.get(path, params=kwargs.get("params"))

        with (
            patch.object(tools.httpx, "get", side_effect=local_get),
            SqliteSaver.from_conn_string(database) as saver,
        ):
            graph = build_workflow(
                checkpointer=saver,
                enable_followup=True,
            )
            output = graph.invoke(
                {"service": "checkout-rehearsal"},
                config=config,
            )

            assert output["result"]["recommended_action"] == (
                "request_rollback_approval"
            )
            assert output["__interrupt__"]
            assert graph.get_state(config).next == ("approval",)
            assert output["followup_attempts"] == 1
            assert len(output["result"]["evidence"]) >= 5
            assert "simulation_outcome" not in output

    # Reopen the database; only the pending approval node should execute.
    with SqliteSaver.from_conn_string(database) as saver:
        graph = build_workflow(checkpointer=saver, enable_followup=True)
        output = graph.invoke(Command(resume=decision), config=config)

        assert output["approval_decision"] == decision
        assert output["result"]["action_executed"] is False
        assert graph.get_state(config).next == ()
        assert output["trace"].count("tool:query_metrics:started") == 1
        assert output["trace"].count("tool:get_dependency_health:started") == 1
        assert "no deployment was changed" in output["simulation_outcome"]


def test_degraded_dependency_blocks_rehearsal_approval(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(seed_data, "DATA", data)
    seed_data.main()

    monkeypatch.setattr(tools, "DATABASE", data / "incidents.db")
    monkeypatch.setattr(tools, "RUNBOOKS", data / "runbooks.json")
    monkeypatch.setattr(timeline, "DATABASE", data / "incidents.db")

    with TestClient(mock_service.app) as client:
        def local_get(url, **kwargs):
            path = httpx.URL(url).path
            if path == "/dependencies":
                return httpx.Response(
                    200,
                    request=httpx.Request("GET", url),
                    json=[{
                        "service": "checkout-rehearsal",
                        "dependency": "payments",
                        "status": "degraded",
                        "observed_at": "2026-01-15T10:10:00Z",
                        "detail": "Injected conflicting dependency evidence.",
                    }],
                )
            return client.get(path, params=kwargs.get("params"))

        with patch.object(tools.httpx, "get", side_effect=local_get):
            output = build_workflow(enable_followup=True).invoke({
                "service": "checkout-rehearsal",
            })

    assert output["result"]["recommended_action"] == "escalate"
    assert output["approval_request"] is None
    assert output["result"]["action_executed"] is False
