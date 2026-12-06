from execution_settings import resolve_settings
from followup import dependency_followup_node
from recovery import call_with_retry
import json
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from schemas import Evidence, InvestigationPlan, InvestigationResult
from timeline import compare_deployment, parse_time
from tools import get_deployments, query_metrics, search_runbooks


class InvestigationState(TypedDict, total=False):
    service: str
    tool_performance: list[dict[str, Any]]
    execution_settings: dict[str, Any]
    metric_snapshot: dict[str, Any]
    followup_attempts: int
    approval_request: dict[str, Any] | None
    approval_decision: str
    simulation_outcome: str
    goal: str
    plan: dict[str, Any]
    observations: dict[str, Any]
    errors: list[str]
    trace: list[str]
    result: dict[str, Any]


def plan_node(state: InvestigationState) -> dict:
    # Fixed plan for initial integration; no LLM is used yet.
    plan = InvestigationPlan(
        service=state["service"],
        steps=[
            {"tool": "query_metrics", "reason": "Inspect service metrics."},
            {"tool": "get_deployments", "reason": "Inspect deployment history."},
            {"tool": "search_runbooks", "reason": "Find investigation guidance."},
        ],
    )
    return {
        "plan": plan.model_dump(),
        "observations": {},
        "errors": [],
        "trace": ["planner:fixed_plan"],
    }


def execute_node(state: InvestigationState) -> dict:
    from tool_performance import measure_tool

    plan = InvestigationPlan.model_validate(state["plan"])
    observations = {}
    errors = []
    trace = list(state["trace"])
    performance = list(state.get("tool_performance", []))

    def read_metrics():
        if state.get("metric_snapshot") is not None:
            from snapshot_evidence import summarize_snapshot
            return summarize_snapshot(
                state["metric_snapshot"], plan.service
            ).model_dump()
        return query_metrics(plan.service).model_dump()

    for step in plan.steps:
        trace.append(f"tool:{step.tool}:started")
        try:
            if step.tool == "query_metrics":
                operation = read_metrics
            elif step.tool == "get_deployments":
                operation = lambda: [
                    item.model_dump()
                    for item in get_deployments(plan.service)
                ]
            else:
                operation = lambda: search_runbooks(
                    f"{plan.service} deployment errors"
                )

            observations[step.tool] = measure_tool(
                step.tool,
                operation,
                performance,
                trace,
                max_attempts=3 if step.tool == "get_deployments" else 1,
            )
            trace.append(f"tool:{step.tool}:succeeded")
        except Exception as error:
            errors.append(
                f"{step.tool}: {type(error).__name__}: {error}"
            )
            trace.append(f"tool:{step.tool}:failed")

    return {
        "observations": observations,
        "errors": errors,
        "trace": trace,
        "tool_performance": performance,
    }


def verify_node(state: InvestigationState) -> dict:
    observations = dict(state["observations"])
    errors = list(state["errors"])
    trace = list(state["trace"])
    evidence = []

    metrics = observations.get("query_metrics")
    if metrics:
        evidence.append(Evidence(
            source="query_metrics",
            finding=f"Found {metrics['observations']} metric observations.",
        ))

    deployments = observations.get("get_deployments", [])
    active = [item for item in deployments if item["status"] == "active"]

    comparison = None
    if active:
        try:
            latest = max(
                active,
                key=lambda item: parse_time(item["deployed_at"]),
            )
            if state.get("metric_snapshot") is not None:
                comparison = compare_deployment(
                    state["service"],
                    latest["deployed_at"],
                    metric_snapshot=state["metric_snapshot"],
                )
            else:
                comparison = compare_deployment(
                    state["service"], latest["deployed_at"]
                )
            observations["deployment_comparison"] = comparison.model_dump()
            evidence.append(Evidence(
                source="get_deployments",
                finding=(
                    f"Active deployment {latest['deployment_id']} "
                    f"at {latest['deployed_at']}."
                ),
            ))
            evidence.append(Evidence(
                source="query_metrics",
                finding=(
                    "Average error rate before deployment: "
                    f"{comparison.before.average_error_rate:.1%}; "
                    "at/after deployment: "
                    f"{comparison.after.average_error_rate:.1%}."
                ),
            ))
        except Exception as error:
            errors.append(
                f"deployment_comparison: {type(error).__name__}: {error}"
            )

    runbooks = observations.get("search_runbooks", [])
    if runbooks:
        evidence.append(Evidence(
            source="search_runbooks",
            finding="Matched runbooks: " + ", ".join(
                item["id"] for item in runbooks
            ),
        ))

    if errors:
        status = "tool_failure"
        summary = "Investigation incomplete because an evidence step failed."
        action = "escalate"
    elif comparison is None or not runbooks:
        status = "insufficient_evidence"
        summary = "More evidence is required before recommending a change."
        action = "gather_more_evidence"
    elif comparison.error_rate_change > 0:
        status = "insufficient_evidence"
        summary = (
            "Errors increased after the deployment. This is a temporal "
            "association; the cause has not been established."
        )
        action = "gather_more_evidence"
    else:
        status = "recommendation_ready"
        summary = (
            "Available observations do not show an increase in average "
            "error rate after deployment. Continue monitoring."
        )
        action = "monitor"

    limitations = [
        "Fictional data; no production systems were inspected.",
        "Dependency health has not been checked.",
        "No corrective action was executed.",
    ]
    if comparison:
        limitations.append(comparison.limitation)
    limitations.extend(errors)


    if state.get("followup_attempts", 0):
        limitations = [
            item for item in limitations
            if item != "Dependency health has not been checked."
        ]
        records = observations.get("get_dependency_health", [])
        for item in records:
            evidence.append(Evidence(
                source="get_dependency_health",
                finding=(
                    f"{item['dependency']}: {item['status']} "
                    f"at {item['observed_at']}. {item['detail']}"
                ),
            ))

        if not errors:
            status = "insufficient_evidence"
            action = "escalate"
            if any(
                item["status"] in ("degraded", "unavailable")
                for item in records
            ):
                summary = (
                    "A dependency alert provides an alternative explanation "
                    "for the incident. Escalate for investigation; deployment "
                    "causation and rollback benefit remain unproven."
                )
            else:
                summary = (
                    "The dependency check did not establish a cause. "
                    "The follow-up budget is exhausted; escalate."
                )
        limitations.append(
            "Dependency observations are a fictional historical snapshot; "
            "they do not establish root cause or current health."
        )


    from rehearsal_policy import qualifies_for_rehearsal

    if qualifies_for_rehearsal(
        state["service"], observations, comparison, errors
    ):
        status = "recommendation_ready"
        action = "request_rollback_approval"
        summary = (
            "The fictional mitigation policy conditions are met. "
            "Request operator approval for a simulated rollback. "
            "This does not establish deployment causation."
        )
        evidence.append(Evidence(
            source="search_runbooks",
            finding=(
                "RB-REHEARSAL: sufficient window observations, error-rate "
                "increase threshold met, expected versions present, and "
                "the required payment dependency snapshot is healthy."
            ),
        ))
        limitations.append(
            "Approval eligibility follows a fictional rehearsal policy; "
            "no production rollback or root-cause conclusion is authorized."
        )

    result = InvestigationResult(
        service=state["service"],
        status=status,
        summary=summary,
        evidence=evidence,
        limitations=limitations,
        recommended_action=action,
    )
    trace.append("verifier:completed")

    return {
        "observations": observations,
        "errors": errors,
        "trace": trace,
        "result": result.model_dump(),
    }



def llm_plan_node(state: InvestigationState) -> dict:
    from planner import generate_plan

    plan = generate_plan(
        state["service"],
        state.get(
            "goal",
            "Investigate service errors and their possible relationship "
            "to recent deployments. Recommend evidence-based next steps.",
        ),
    )
    return {
        "plan": plan.model_dump(),
        "observations": {},
        "errors": [],
        "trace": ["planner:gemini:validated_plan"],
    }



def approval_gate_node(state: InvestigationState) -> dict:
    from approval_policy import build_rollback_request
    from tools import Deployment

    result = InvestigationResult.model_validate(state["result"])
    deployments = [
        Deployment.model_validate(item)
        for item in state["observations"].get("get_deployments", [])
    ]
    request = build_rollback_request(result, deployments)
    return {"approval_request": request}


def approval_decision_node(state: InvestigationState) -> dict:
    from langgraph.types import interrupt

    decision = interrupt(state["approval_request"])
    if decision not in ("approve", "reject"):
        raise ValueError("Decision must be approve or reject.")

    return {
        "approval_decision": decision,
        "simulation_outcome": (
            "Approved simulation recorded; no deployment was changed."
            if decision == "approve"
            else "Rejected; no deployment was changed."
        ),
    }


def approval_route(state: InvestigationState) -> str:
    return "approval" if state.get("approval_request") else "finish"


def build_workflow(checkpointer=None, interrupt_before=None, use_llm=False, node_wrapper=None, enable_followup=False):
    wrap = node_wrapper or (lambda name, function: function)
    builder = StateGraph(InvestigationState)
    def save_run_settings(state):
        settings = resolve_settings(state, use_llm, enable_followup)
        return {"execution_settings": settings.model_dump()}

    def dispatch_planner(state):
        settings = resolve_settings(state, use_llm, enable_followup)
        if settings.planner == "gemini":
            return llm_plan_node(state)
        return plan_node(state)

    builder.add_node("save_run_settings", save_run_settings)
    builder.add_node("planner", wrap("planner", dispatch_planner))
    builder.add_node("executor", wrap("executor", execute_node))
    builder.add_node("verifier", wrap("verifier", verify_node))
    builder.add_edge(START, "save_run_settings")
    builder.add_edge("save_run_settings", "planner")
    builder.add_edge("planner", "executor")
    builder.add_edge("executor", "verifier")
    builder.add_node("approval_gate", approval_gate_node)
    builder.add_node("approval", approval_decision_node)
    def route_after_verification(state):
        needs_evidence = (
            state["result"]["status"] == "insufficient_evidence"
            and state["result"]["recommended_action"] == "gather_more_evidence"
        )
        settings = resolve_settings(state, use_llm, enable_followup)
        if settings.enable_followup and needs_evidence and state.get("followup_attempts", 0) < 1:
            return "followup"
        return "approval_gate"

    builder.add_node(
        "dependency_followup",
        wrap("dependency_followup", dependency_followup_node),
    )
    builder.add_conditional_edges(
        "verifier",
        route_after_verification,
        {"followup": "dependency_followup", "approval_gate": "approval_gate"},
    )
    builder.add_edge("dependency_followup", "verifier")
    builder.add_conditional_edges(
        "approval_gate",
        approval_route,
        {"approval": "approval", "finish": END},
    )
    builder.add_edge("approval", END)
    return builder.compile(checkpointer=checkpointer, interrupt_before=interrupt_before)


if __name__ == "__main__":
    output = build_workflow().invoke({"service": "checkout"})
    print(json.dumps(output["result"], indent=2))
    print("\nExecution trace:")
    for event in output["trace"]:
        print(" -", event)
    if output["errors"]:
        raise SystemExit("Investigation finished with errors.")
