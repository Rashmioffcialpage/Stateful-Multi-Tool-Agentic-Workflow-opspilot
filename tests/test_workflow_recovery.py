import httpx

import recovery
import workflow


def prepare(monkeypatch):
    monkeypatch.setattr(recovery.time, "sleep", lambda _: None)
    monkeypatch.setattr(
        workflow, "query_metrics",
        lambda service: type(
            "Metrics", (), {"model_dump": lambda self: {"observations": 3}}
        )(),
    )
    monkeypatch.setattr(
        workflow, "search_runbooks",
        lambda query: [{"id": "RB-001"}],
    )
    return workflow.plan_node({"service": "checkout"})


def test_executor_recovers_and_records_retries(monkeypatch):
    state = prepare(monkeypatch)
    calls = []

    def deployments(service):
        calls.append(service)
        if len(calls) < 3:
            raise httpx.ConnectError("Temporary failure")
        return []

    monkeypatch.setattr(workflow, "get_deployments", deployments)
    output = workflow.execute_node(state)

    assert len(calls) == 3
    assert output["errors"] == []
    assert output["observations"]["get_deployments"] == []
    assert sum(
        ":retry_after_attempt:" in event for event in output["trace"]
    ) == 2
    assert "tool:get_deployments:succeeded" in output["trace"]


def test_executor_stops_after_budget_and_preserves_other_evidence(monkeypatch):
    state = prepare(monkeypatch)
    calls = []

    def deployments(service):
        calls.append(service)
        raise httpx.ReadTimeout("Unavailable")

    monkeypatch.setattr(workflow, "get_deployments", deployments)
    output = workflow.execute_node(state)

    assert len(calls) == 3
    assert len(output["errors"]) == 1
    assert "tool:get_deployments:failed" in output["trace"]
    assert "query_metrics" in output["observations"]
    assert "search_runbooks" in output["observations"]


def test_executor_does_not_retry_malformed_output(monkeypatch):
    state = prepare(monkeypatch)
    calls = []

    def deployments(service):
        calls.append(service)
        raise ValueError("Malformed deployment output")

    monkeypatch.setattr(workflow, "get_deployments", deployments)
    output = workflow.execute_node(state)

    assert len(calls) == 1
    assert len(output["errors"]) == 1
    assert not any(
        ":retry_after_attempt:" in event for event in output["trace"]
    )
