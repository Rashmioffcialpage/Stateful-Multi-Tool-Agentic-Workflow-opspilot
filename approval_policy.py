from schemas import InvestigationResult
from tools import Deployment


def build_rollback_request(
    result: InvestigationResult,
    deployments: list[Deployment],
) -> dict | None:
    """Create a simulation request only for an eligible recommendation."""
    if (
        result.status != "recommendation_ready"
        or result.recommended_action != "request_rollback_approval"
        or result.action_executed is not False
    ):
        return None

    if not result.evidence:
        raise ValueError("Rollback approval requires recorded evidence.")

    matching = [
        item for item in deployments
        if item.service == result.service
    ]
    active = [item for item in matching if item.status == "active"]
    previous = [item for item in matching if item.status == "previous"]

    if len(active) != 1 or len(previous) != 1:
        raise ValueError("A single active and previous deployment are required.")
    if active[0].version == previous[0].version:
        raise ValueError("Rollback target must differ from the active version.")

    return {
        "action": "SIMULATED rollback",
        "service": result.service,
        "active_deployment_id": active[0].deployment_id,
        "target_deployment_id": previous[0].deployment_id,
        "target_version": previous[0].version,
        "summary": result.summary,
        "evidence": [item.model_dump() for item in result.evidence],
        "limitations": result.limitations,
        "notice": "Approval records a simulation only; no deployment changes.",
    }
