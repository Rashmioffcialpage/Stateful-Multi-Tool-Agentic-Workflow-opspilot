import pytest

from approval_policy import build_rollback_request
from schemas import InvestigationResult
from tools import Deployment


def result(status="recommendation_ready",
           action="request_rollback_approval"):
    return InvestigationResult(
        service="checkout",
        status=status,
        summary="Controlled policy test; not a real diagnosis.",
        evidence=[{
            "source": "query_metrics",
            "finding": "Synthetic evidence for policy testing.",
        }],
        limitations=["Synthetic test case."],
        recommended_action=action,
    )


def deployments():
    return [
        Deployment(
            deployment_id="current",
            service="checkout",
            version="v2",
            deployed_at="2026-01-15T10:03:00Z",
            status="active",
        ),
        Deployment(
            deployment_id="previous",
            service="checkout",
            version="v1",
            deployed_at="2026-01-14T09:00:00Z",
            status="previous",
        ),
    ]


def test_insufficient_evidence_does_not_request_rollback():
    assert build_rollback_request(
        result("insufficient_evidence", "gather_more_evidence"),
        deployments(),
    ) is None


def test_tool_failure_does_not_request_rollback():
    assert build_rollback_request(
        result("tool_failure", "escalate"), deployments()
    ) is None


def test_eligible_request_includes_evidence_and_target():
    request = build_rollback_request(result(), deployments())
    assert request["target_deployment_id"] == "previous"
    assert request["target_version"] == "v1"
    assert request["evidence"]
    assert request["action"] == "SIMULATED rollback"


def test_missing_previous_deployment_is_rejected():
    with pytest.raises(ValueError, match="active and previous"):
        build_rollback_request(result(), deployments()[:1])


def test_missing_evidence_is_rejected():
    recommendation = result()
    recommendation.evidence = []
    with pytest.raises(ValueError, match="recorded evidence"):
        build_rollback_request(recommendation, deployments())
