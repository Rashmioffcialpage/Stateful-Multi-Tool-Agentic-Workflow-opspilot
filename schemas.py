from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolStep(StrictModel):
    tool: Literal[
        "query_metrics",
        "search_runbooks",
        "get_deployments",
    ]
    reason: str = Field(min_length=1)


class InvestigationPlan(StrictModel):
    service: str = Field(min_length=1)
    steps: list[ToolStep] = Field(min_length=1, max_length=6)


class Evidence(StrictModel):
    source: Literal[
        "get_dependency_health",
        "query_metrics",
        "search_runbooks",
        "get_deployments",
    ]
    finding: str = Field(min_length=1)


class InvestigationResult(StrictModel):
    service: str = Field(min_length=1)
    status: Literal[
        "insufficient_evidence",
        "recommendation_ready",
        "tool_failure",
    ]
    summary: str = Field(min_length=1)
    evidence: list[Evidence]
    limitations: list[str]
    recommended_action: Literal[
        "gather_more_evidence",
        "request_rollback_approval",
        "monitor",
        "escalate",
    ]
    action_executed: Literal[False] = False
