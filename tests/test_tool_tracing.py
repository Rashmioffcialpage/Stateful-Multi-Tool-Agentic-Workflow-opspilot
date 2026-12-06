from contextlib import contextmanager

import httpx

from tool_performance import measure_tool
from tool_tracing import trace_tools


class FakeSpan:
    def __init__(self, name):
        self.name = name
        self.updates = []

    def update(self, **values):
        self.updates.append(values)


class FakeClient:
    def __init__(self):
        self.spans = []
        self.stack = []

    @contextmanager
    def start_as_current_observation(self, **values):
        span = FakeSpan(values["name"])
        parent = self.stack[-1].name if self.stack else None
        self.spans.append((span, parent))
        self.stack.append(span)
        try:
            yield span
        finally:
            self.stack.pop()


def test_retry_attempts_are_nested_and_context_resets(monkeypatch):
    monkeypatch.setattr("recovery.time.sleep", lambda _: None)
    client = FakeClient()
    records, trace = [], []
    calls = 0

    def operation():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("Injected temporary failure")
        return "recovered"

    with trace_tools(client):
        result = measure_tool(
            "get_deployments", operation, records, trace,
            max_attempts=3,
        )

    assert result == "recovered"
    assert records[-1]["attempt_count"] == 2
    assert records[-1]["retry_count"] == 1

    tool, parent = client.spans[0]
    assert tool.name == "opspilot.tool.get_deployments"
    assert parent is None

    attempts = client.spans[1:]
    assert len(attempts) == 2
    assert all(parent == tool.name for _, parent in attempts)
    assert any(
        update.get("level") == "ERROR"
        for update in attempts[0][0].updates
    )
    assert tool.updates[-1]["output"]["status"] == "succeeded"

    span_count = len(client.spans)
    assert measure_tool(
        "offline", lambda: "ok", [], []
    ) == "ok"
    assert len(client.spans) == span_count
