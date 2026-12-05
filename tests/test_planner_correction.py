import pytest

import planner
from schemas import InvestigationPlan


def valid_plan():
    return InvestigationPlan(
        service="checkout",
        steps=[
            {"tool": "query_metrics", "reason": "Inspect metrics."},
            {"tool": "get_deployments", "reason": "Inspect deployments."},
            {"tool": "search_runbooks", "reason": "Find guidance."},
        ],
    )


def test_valid_first_response_needs_one_call(monkeypatch):
    calls = []

    def generate(service, goal, feedback):
        calls.append(feedback)
        return valid_plan()

    monkeypatch.setattr(planner, "_generate_plan_once", generate)
    result = planner.generate_plan("checkout", "Investigate errors.")
    assert result.service == "checkout"
    assert calls == [""]


def test_invalid_response_receives_correction_guidance(monkeypatch):
    calls = []

    def generate(service, goal, feedback):
        calls.append(feedback)
        if len(calls) == 1:
            raise ValueError("Invalid plan")
        return valid_plan()

    monkeypatch.setattr(planner, "_generate_plan_once", generate)
    result = planner.generate_plan("checkout", "Investigate errors.")
    assert result.service == "checkout"
    assert len(calls) == 2
    assert calls[0] == ""
    assert "previous response failed validation" in calls[1]


def test_two_invalid_responses_stop(monkeypatch):
    calls = []

    def generate(service, goal, feedback):
        calls.append(feedback)
        raise ValueError("Invalid plan")

    monkeypatch.setattr(planner, "_generate_plan_once", generate)
    with pytest.raises(ValueError, match="after 2 attempts"):
        planner.generate_plan("checkout", "Investigate errors.")
    assert len(calls) == 2


def test_api_failure_does_not_trigger_validation_correction(monkeypatch):
    calls = []

    def generate(service, goal, feedback):
        calls.append(feedback)
        raise RuntimeError("Planner API returned HTTP 401.")

    monkeypatch.setattr(planner, "_generate_plan_once", generate)
    with pytest.raises(RuntimeError, match="401"):
        planner.generate_plan("checkout", "Investigate errors.")
    assert len(calls) == 1
