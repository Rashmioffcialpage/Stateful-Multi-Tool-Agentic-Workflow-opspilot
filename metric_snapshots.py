import sqlite3
from datetime import datetime, timezone

from tools import DATABASE


def capture_metrics(service):
    if not DATABASE.is_file():
        raise FileNotFoundError("Run seed_data.py first.")

    with sqlite3.connect(
        DATABASE.resolve().as_uri() + "?mode=ro", uri=True
    ) as connection:
        rows = connection.execute(
            """
            SELECT observed_at, error_rate, latency_ms
            FROM metrics
            WHERE service = ?
            ORDER BY observed_at
            """,
            (service,),
        ).fetchall()

    if not rows:
        raise ValueError(f"No chart observations for {service}.")

    return {
        "service": service,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "source": "fictional local metrics captured at investigation start",
        "rows": [
            {
                "time": timestamp,
                "error_rate": error_rate,
                "latency_ms": latency,
            }
            for timestamp, error_rate, latency in rows
        ],
    }
