from time import perf_counter

from recovery import call_with_retry


def _measure_tool(name, operation, records, trace, max_attempts=1):
    attempts = []
    started = perf_counter()
    status = "failed"
    error_type = None

    def attempt():
        attempt_started = perf_counter()
        entry = {"attempt": len(attempts) + 1}
        try:
            value = operation()
            entry["status"] = "succeeded"
            return value
        except Exception as error:
            entry["status"] = "failed"
            entry["error_type"] = type(error).__name__
            raise
        finally:
            entry["elapsed_ms"] = round(
                (perf_counter() - attempt_started) * 1000, 3
            )
            attempts.append(entry)

    try:
        value = call_with_retry(
            attempt,
            max_attempts=max_attempts,
            on_retry=lambda number, error: trace.append(
                f"tool:{name}:retry_after_attempt:{number}:"
                f"{type(error).__name__}"
            ),
        )
        status = "succeeded"
        return value
    except Exception as error:
        error_type = type(error).__name__
        raise
    finally:
        records.append({
            "tool": name,
            "status": status,
            "attempt_count": len(attempts),
            "retry_count": max(0, len(attempts) - 1),
            "elapsed_ms": round((perf_counter() - started) * 1000, 3),
            "error_type": error_type,
            "attempts": attempts,
        })


def measure_tool(name, operation, records, trace, max_attempts=1):
    from tool_tracing import trace_tool_call

    return trace_tool_call(
        name,
        operation,
        records,
        lambda traced_operation: _measure_tool(
            name, traced_operation, records, trace,
            max_attempts=max_attempts,
        ),
    )
