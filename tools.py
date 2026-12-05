import os
from pathlib import Path
import json
import sqlite3

import httpx
from pydantic import BaseModel, ConfigDict, Field


ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "data" / "incidents.db"
RUNBOOKS = ROOT / "data" / "runbooks.json"


class MetricsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str = Field(min_length=1)


class MetricsResult(BaseModel):
    service: str
    observations: int
    average_error_rate: float
    average_latency_ms: float


class Deployment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployment_id: str
    service: str
    version: str
    deployed_at: str
    status: str


def query_metrics(service: str) -> MetricsResult:
    """Read metrics using a fixed, parameterized SQL query."""
    request = MetricsRequest(service=service)

    if not DATABASE.is_file():
        raise FileNotFoundError("Run seed_data.py first.")

    with sqlite3.connect(DATABASE) as connection:
        rows = connection.execute(
            """
            SELECT error_rate, latency_ms
            FROM metrics
            WHERE service = ?
            ORDER BY observed_at
            """,
            (request.service,),
        ).fetchall()

    if not rows:
        raise ValueError(f"No metrics for service: {request.service}")

    return MetricsResult(
        service=request.service,
        observations=len(rows),
        average_error_rate=sum(row[0] for row in rows) / len(rows),
        average_latency_ms=sum(row[1] for row in rows) / len(rows),
    )


def search_runbooks(query: str) -> list[dict[str, str]]:
    """Search the fictional runbooks by matching query words."""
    terms = set(query.lower().split())
    documents = json.loads(RUNBOOKS.read_text(encoding="utf-8"))
    matches = []

    for document in documents:
        searchable = (
            document["title"] + " " + document["content"]
        ).lower()
        score = sum(term in searchable for term in terms)

        if score:
            matches.append((score, document))

    matches.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [document for _, document in matches[:3]]


def get_deployments(
    service: str,
    base_url: str | None = None,
) -> list[Deployment]:
    """Read deployment history from the local mock HTTP service."""
    base_url = base_url or os.getenv(
        "MOCK_SERVICE_URL", "http://127.0.0.1:8010"
    )
    response = httpx.get(
        f"{base_url}/deployments",
        params={"service": service},
        timeout=5,
    )
    response.raise_for_status()
    payload = response.json()

    if not isinstance(payload, list):
        raise ValueError("Deployment API must return a list.")

    deployments = [
        Deployment.model_validate(item)
        for item in payload
    ]

    if any(item.service != service for item in deployments):
        raise ValueError("Deployment API returned another service.")

    return deployments