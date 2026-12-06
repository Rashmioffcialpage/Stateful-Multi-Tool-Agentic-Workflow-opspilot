from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator

from tools import MetricsResult


class MetricRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time: datetime
    error_rate: FiniteFloat = Field(ge=0, le=1)
    latency_ms: FiniteFloat = Field(ge=0)

    @field_validator("time")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Metric timestamps require a timezone.")
        return value


class MetricSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str
    captured_at: datetime
    source: str
    rows: list[MetricRow] = Field(min_length=1)

    @field_validator("captured_at")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Capture timestamp requires a timezone.")
        return value


def snapshot_rows(snapshot, service):
    validated = MetricSnapshot.model_validate(snapshot)
    if validated.service != service:
        raise ValueError("Metric snapshot belongs to another service.")
    return [
        (row.time.isoformat(), row.error_rate, row.latency_ms)
        for row in validated.rows
    ]


def summarize_snapshot(snapshot, service):
    rows = snapshot_rows(snapshot, service)
    return MetricsResult(
        service=service,
        observations=len(rows),
        average_error_rate=sum(row[1] for row in rows) / len(rows),
        average_latency_ms=sum(row[2] for row in rows) / len(rows),
    )
