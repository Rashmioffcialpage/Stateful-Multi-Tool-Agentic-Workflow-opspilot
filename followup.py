from dependency_tool import get_dependency_health
from recovery import call_with_retry


def dependency_followup_node(state):
    attempts = state.get("followup_attempts", 0)
    if attempts >= 1:
        raise ValueError("Dependency follow-up budget exhausted.")

    observations = dict(state["observations"])
    errors = list(state.get("errors", []))
    trace = list(state["trace"])
    trace.append("tool:get_dependency_health:started")

    try:
        records = call_with_retry(
            lambda: get_dependency_health(state["service"]),
            max_attempts=3,
            on_retry=lambda attempt, error: trace.append(
                f"tool:get_dependency_health:retry_after_attempt:{attempt}:"
                f"{type(error).__name__}"
            ),
        )
        observations["get_dependency_health"] = [
            record.model_dump(mode="json") for record in records
        ]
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
        "followup_attempts": attempts + 1,
    }
