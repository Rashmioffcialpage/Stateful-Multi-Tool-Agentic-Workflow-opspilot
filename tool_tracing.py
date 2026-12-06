from contextlib import contextmanager
from contextvars import ContextVar

_client = ContextVar("opspilot_tool_trace_client", default=None)


@contextmanager
def trace_tools(client):
    token = _client.set(client)
    try:
        yield
    finally:
        _client.reset(token)


def trace_tool_call(name, operation, records, measured_call):
    client = _client.get()
    if client is None:
        return measured_call(operation)

    attempt_number = 0
    record_count = len(records)

    with client.start_as_current_observation(
        as_type="tool",
        name=f"opspilot.tool.{name}",
    ) as tool_span:

        def traced_attempt():
            nonlocal attempt_number
            attempt_number += 1

            with client.start_as_current_observation(
                as_type="span",
                name=f"opspilot.attempt.{name}",
                metadata={"attempt": attempt_number},
            ) as attempt_span:
                try:
                    value = operation()
                except Exception as error:
                    attempt_span.update(
                        level="ERROR",
                        status_message=type(error).__name__,
                        output={"status": "failed"},
                    )
                    raise
                attempt_span.update(output={"status": "succeeded"})
                return value

        try:
            return measured_call(traced_attempt)
        except Exception as error:
            tool_span.update(
                level="ERROR",
                status_message=type(error).__name__,
            )
            raise
        finally:
            if len(records) > record_count:
                tool_span.update(output=records[-1])
