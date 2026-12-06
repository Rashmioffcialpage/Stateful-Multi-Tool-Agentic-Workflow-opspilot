from unittest.mock import patch

import httpx
import pytest

from tool_performance import measure_tool


def test_success_records_one_attempt():
    records, trace = [], []
    result = measure_tool("example", lambda: "ok", records, trace)
    assert result == "ok"
    assert records[0]["status"] == "succeeded"
    assert records[0]["attempt_count"] == 1
    assert records[0]["retry_count"] == 0
    assert records[0]["elapsed_ms"] >= 0


def test_recovered_failure_keeps_attempt_history():
    records, trace, calls = [], [], []

    def operation():
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("Temporary failure")
        return "ok"

    with patch("recovery.time.sleep"):
        assert measure_tool(
            "example", operation, records, trace, max_attempts=3
        ) == "ok"

    assert records[0]["attempt_count"] == 2
    assert records[0]["retry_count"] == 1
    assert [a["status"] for a in records[0]["attempts"]] == [
        "failed", "succeeded"
    ]
    assert len(trace) == 1


def test_exhausted_budget_records_failure():
    records, trace = [], []

    def operation():
        raise httpx.ReadTimeout("Timed out")

    with patch("recovery.time.sleep"):
        with pytest.raises(httpx.ReadTimeout):
            measure_tool("example", operation, records, trace, max_attempts=3)

    assert records[0]["status"] == "failed"
    assert records[0]["attempt_count"] == 3
    assert records[0]["retry_count"] == 2
    assert records[0]["error_type"] == "ReadTimeout"


def test_invalid_data_is_not_retried():
    records, trace = [], []

    def operation():
        raise ValueError("Invalid data")

    with pytest.raises(ValueError):
        measure_tool("example", operation, records, trace, max_attempts=3)

    assert records[0]["attempt_count"] == 1
    assert records[0]["retry_count"] == 0
    assert trace == []
