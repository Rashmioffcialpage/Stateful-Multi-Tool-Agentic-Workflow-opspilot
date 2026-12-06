from datetime import datetime, timezone
import sqlite3

from pydantic import BaseModel, Field

from tools import DATABASE


class WindowMetrics(BaseModel):
    observations: int = Field(ge=1)
    average_error_rate: float = Field(ge=0, le=1)
    average_latency_ms: float = Field(ge=0)


class DeploymentComparison(BaseModel):
    service: str
    deployment_time: str
    before: WindowMetrics
    after: WindowMetrics
    error_rate_change: float
    latency_change_ms: float
    limitation: str


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone.")
    return parsed.astimezone(timezone.utc)


def summarize(rows: list[tuple[float, float]]) -> WindowMetrics:
    if not rows:
        raise ValueError("Both comparison windows need observations.")
    return WindowMetrics(
        observations=len(rows),
        average_error_rate=sum(row[0] for row in rows) / len(rows),
        average_latency_ms=sum(row[1] for row in rows) / len(rows),
    )


def compare_deployment(
    service: str,
    deployed_at: str,
    *,
    metric_snapshot=None,
) -> DeploymentComparison:
    cutoff = parse_time(deployed_at)

    if metric_snapshot is not None:
        from snapshot_evidence import snapshot_rows
        rows = snapshot_rows(metric_snapshot, service)
    else:
        if not DATABASE.is_file():
            raise FileNotFoundError("Run seed_data.py first.")

        with sqlite3.connect(DATABASE) as connection:
            rows = connection.execute(
                """
                SELECT observed_at, error_rate, latency_ms
                FROM metrics
                WHERE service = ?
                ORDER BY observed_at
                """,
                (service,),
            ).fetchall()

    before_rows = []
    after_rows = []

    for observed_at, error_rate, latency_ms in rows:
        destination = (
            before_rows if parse_time(observed_at) < cutoff
            else after_rows
        )
        destination.append((error_rate, latency_ms))

    before = summarize(before_rows)
    after = summarize(after_rows)

    return DeploymentComparison(
        service=service,
        deployment_time=deployed_at,
        before=before,
        after=after,
        error_rate_change=(
            after.average_error_rate - before.average_error_rate
        ),
        latency_change_ms=(
            after.average_latency_ms - before.average_latency_ms
        ),
        limitation=(
            "Uses all available observations before and at/after the "
            "deployment. Small, unequal windows show temporal association; "
            "they do not establish causation."
        ),
    )
