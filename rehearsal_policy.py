import json

from pydantic import BaseModel, ConfigDict, Field


class RehearsalPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str
    active_version: str
    target_version: str
    min_observations_per_window: int = Field(ge=3)
    min_error_rate_increase: float = Field(gt=0, le=1)
    simulation_only: bool


def qualifies_for_rehearsal(service, observations, comparison, errors):
    """Apply an explicit fictional mitigation policy, not causal inference."""
    if service != "checkout-rehearsal" or errors or comparison is None:
        return False

    policies = [
        item for item in observations.get("search_runbooks", [])
        if item["id"] == "RB-REHEARSAL"
    ]
    if len(policies) != 1:
        return False

    policy = RehearsalPolicy.model_validate_json(policies[0]["content"])
    if policy.service != service or policy.simulation_only is not True:
        return False

    deployments = observations.get("get_deployments", [])
    active = [item for item in deployments if item["status"] == "active"]
    previous = [item for item in deployments if item["status"] == "previous"]
    if len(active) != 1 or len(previous) != 1:
        return False
    if any(item["service"] != service for item in deployments):
        return False
    if active[0]["version"] != policy.active_version:
        return False
    if previous[0]["version"] != policy.target_version:
        return False
    if policy.active_version == policy.target_version:
        return False

    dependencies = observations.get("get_dependency_health", [])
    if (
        len(dependencies) != 1
        or dependencies[0]["service"] != service
        or dependencies[0]["dependency"] != "payments"
        or dependencies[0]["status"] != "healthy"
    ):
        return False

    minimum = policy.min_observations_per_window
    return (
        comparison.before.observations >= minimum
        and comparison.after.observations >= minimum
        and comparison.error_rate_change >= policy.min_error_rate_increase
    )
