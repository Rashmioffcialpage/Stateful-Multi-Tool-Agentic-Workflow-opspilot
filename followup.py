from dependency_tool import get_dependency_health
from recovery import call_with_retry


def dependency_followup_node(state):
    from tool_performance import measure_tool

    attempts = state.get("followup_attempts", 0)
    if attempts >= 1:
        raise ValueError("Dependency follow-up budget exhausted.")

    observations = dict(state["observations"])
    errors = list(state.get("errors", []))
    trace = list(state["trace"])
    performance = list(state.get("tool_performance", []))
    trace.append("tool:get_dependency_health:started")

    try:
        observations["get_dependency_health"] = measure_tool(
            "get_dependency_health",
            lambda: [
                record.model_dump(mode="json")
                for record in get_dependency_health(state["service"])
            ],
            performance,
            trace,
            max_attempts=3,
        )
        trace.append("tool:get_dependency_health:succeeded")
    except Exception as error:
        errors.append(
            f"get_dependency_health: {type(error).__name__}: {error}"
        )
        trace.append("tool:get_dependency_health:failed")

    return {
        "observations": observations,
        "errors": errors,
        "trace": trace,
        "tool_performance": performance,
        "followup_attempts": attempts + 1,
    }
