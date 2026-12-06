import os
from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DependencyHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str = Field(min_length=1)
    dependency: str = Field(min_length=1)
    status: Literal["healthy", "degraded", "unavailable", "unknown"]
    observed_at: datetime
    detail: str = Field(min_length=1)

    @field_validator("observed_at")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Dependency timestamp needs a timezone.")
        return value


def get_dependency_health(
    service: str,
    base_url: str | None = None,
) -> list[DependencyHealth]:
    base_url = base_url or os.getenv(
        "MOCK_SERVICE_URL", "http://127.0.0.1:8010"
    )
    response = httpx.get(
        f"{base_url}/dependencies",
        params={"service": service},
        timeout=5,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError("Dependency API must return a list.")

    records = [DependencyHealth.model_validate(item) for item in payload]
    if any(item.service != service for item in records):
        raise ValueError("Dependency API returned another service.")
    return records
