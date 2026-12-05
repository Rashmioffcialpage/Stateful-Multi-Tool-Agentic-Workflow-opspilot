import httpx
import pytest

from recovery import call_with_retry


def test_temporary_failure_recovers():
    calls = []
    retries = []

    def operation():
        calls.append(1)
        if len(calls) < 3:
            raise httpx.ConnectError("Temporary connection failure")
        return "recovered"

    result = call_with_retry(
        operation,
        base_delay=0,
        on_retry=lambda attempt, error: retries.append(attempt),
    )
    assert result == "recovered"
    assert len(calls) == 3
    assert retries == [1, 2]


def test_attempt_budget_is_enforced():
    calls = []

    def operation():
        calls.append(1)
        raise httpx.ReadTimeout("Timed out")

    with pytest.raises(httpx.ReadTimeout):
        call_with_retry(operation, max_attempts=3, base_delay=0)
    assert len(calls) == 3


def test_invalid_data_is_not_retried():
    calls = []

    def operation():
        calls.append(1)
        raise ValueError("Malformed tool output")

    with pytest.raises(ValueError, match="Malformed"):
        call_with_retry(operation, base_delay=0)
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("status", "expected_calls"),
    [(503, 3), (429, 3), (401, 1), (404, 1)],
)
def test_http_status_retry_policy(status, expected_calls):
    calls = []

    def operation():
        calls.append(1)
        response = httpx.Response(
            status,
            request=httpx.Request("GET", "http://example.test/deployments"),
        )
        response.raise_for_status()

    with pytest.raises(httpx.HTTPStatusError):
        call_with_retry(operation, base_delay=0)
    assert len(calls) == expected_calls
