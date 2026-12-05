import json

import pytest
from pydantic import ValidationError

from planner import validate_plan


def valid_payload():
    return {
        "service": "checkout",
        "steps": [
            {"tool": "query_metrics", "reason": "Inspect metrics."},
            {"tool": "get_deployments", "reason": "Inspect deployments."},
            {"tool": "search_runbooks", "reason": "Find guidance."},
        ],
    }


def test_valid_plan_is_accepted():
    plan = validate_plan(json.dumps(valid_payload()), "checkout")
    assert plan.service == "checkout"
    assert len(plan.steps) == 3


def test_changed_service_is_rejected():
    payload = valid_payload()
    payload["service"] = "catalog"
    with pytest.raises(ValueError, match="changed"):
        validate_plan(json.dumps(payload), "checkout")


def test_unknown_tool_is_rejected():
    payload = valid_payload()
    payload["steps"][0]["tool"] = "execute_shell"
    with pytest.raises(ValidationError):
        validate_plan(json.dumps(payload), "checkout")


def test_duplicate_tools_are_rejected():
    payload = valid_payload()
    payload["steps"].append(dict(payload["steps"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_plan(json.dumps(payload), "checkout")


def test_missing_required_tool_is_rejected():
    payload = valid_payload()
    payload["steps"].pop()
    with pytest.raises(ValueError, match="each investigation tool"):
        validate_plan(json.dumps(payload), "checkout")


def test_unexpected_action_field_is_rejected():
    payload = valid_payload()
    payload["execute_rollback"] = True
    with pytest.raises(ValidationError):
        validate_plan(json.dumps(payload), "checkout")


def test_malformed_json_is_rejected():
    with pytest.raises(ValidationError):
        validate_plan("not valid JSON", "checkout")
