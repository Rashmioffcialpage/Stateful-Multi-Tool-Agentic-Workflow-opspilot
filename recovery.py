import time
from collections.abc import Callable
from typing import TypeVar

import httpx

T = TypeVar("T")


def is_retryable(error: Exception) -> bool:
    if isinstance(error, httpx.TransportError):
        return True
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in {
            408, 429, 500, 502, 503, 504
        }
    return False


def call_with_retry(
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.25,
    on_retry: Callable[[int, Exception], None] | None = None,
) -> T:
    """Limit total attempts, including the initial call."""
    if not 1 <= max_attempts <= 5:
        raise ValueError("max_attempts must be between 1 and 5.")
    if not 0 <= base_delay <= 5:
        raise ValueError("base_delay must be between 0 and 5 seconds.")

    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except Exception as error:
            if attempt == max_attempts or not is_retryable(error):
                raise
            if on_retry is not None:
                on_retry(attempt, error)
            time.sleep(base_delay * (2 ** (attempt - 1)))

    raise AssertionError("Unreachable")
