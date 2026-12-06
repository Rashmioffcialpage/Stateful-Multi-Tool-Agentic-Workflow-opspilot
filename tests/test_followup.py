from unittest.mock import patch

import httpx
import pytest

from dependency_tool import DependencyHealth
from workflow import build_workflow


def run_case(dependency_operation):
    initial_result = {
        "service": "checkout",
        "status": "insufficient_evidence",
        "summary": "More evidence needed.",
        "evidence": [],
        "limitations": ["Synthetic test."],
        "recommended_action": "gather_more_evidence",
        "action_executed": False,
    }

    # Keep the real verifier for its second pass.
    import workflow
    real_verifier = workflow.verify_node

    def verify(state):
        if not state.get("followup_attempts"):
            return {
                "result": initial_result,
                "trace": state["trace"] + ["verifier:completed"],
            }
        return real_verifier(state)

    with (
        patch("workflow.execute_node", return_value={
            "observations": {},
            "errors": [],
            "trace": ["executor:fixture"],
        }),
        patch("workflow.verify_node", side_effect=verify),
        patch("followup.get_dependency_health", side_effect=dependency_operation),
        patch("recovery.time.sleep"),
    ):
        return build_workflow(enable_followup=True).invoke({
            "service": "checkout",
        })


def test_dependency_alert_escalates_without_rollback():
    def operation(service):
        return [DependencyHealth(
            service=service,
            dependency="payments",
            status="degraded",
            observed_at="2026-01-15T10:06:00Z",
            detail="Synthetic alert.",
        )]

    output = run_case(operation)
    assert output["followup_attempts"] == 1
    assert output["trace"].count("verifier:completed") == 2
    assert output["result"]["recommended_action"] == "escalate"
    assert output["result"]["action_executed"] is False
    assert output["approval_request"] is None


def test_temporary_failures_stop_after_three_attempts():
    calls = []

    def operation(service):
        calls.append(service)
        raise httpx.ConnectError("Injected failure")

    output = run_case(operation)
    assert len(calls) == 3
    assert output["followup_attempts"] == 1
    assert output["result"]["status"] == "tool_failure"
    assert output["result"]["recommended_action"] == "escalate"
    assert output["approval_request"] is None


def test_malformed_response_is_not_retried():
    calls = []

    def operation(service):
        calls.append(service)
        raise ValueError("Injected malformed output")

    output = run_case(operation)
    assert len(calls) == 1
    assert output["result"]["status"] == "tool_failure"
    assert output["approval_request"] is None


def test_empty_dependency_result_stops_and_escalates():
    output = run_case(lambda service: [])
    assert output["followup_attempts"] == 1
    assert output["result"]["recommended_action"] == "escalate"
    assert output["trace"].count("verifier:completed") == 2


def test_second_followup_is_refused():
    from followup import dependency_followup_node

    with pytest.raises(ValueError, match="budget exhausted"):
        dependency_followup_node({"followup_attempts": 1})
