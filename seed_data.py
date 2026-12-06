from pathlib import Path
import json
import sqlite3


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def main():
    DATA.mkdir(exist_ok=True)

    with sqlite3.connect(DATA / "incidents.db") as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS metrics (
                service TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                error_rate REAL NOT NULL,
                latency_ms REAL NOT NULL,
                PRIMARY KEY (service, observed_at)
            )
            """
        )

        connection.executemany(
            """
            INSERT OR REPLACE INTO metrics
            (service, observed_at, error_rate, latency_ms)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("checkout", "2026-01-15T10:00:00Z", 0.01, 140),
                ("checkout", "2026-01-15T10:05:00Z", 0.12, 820),
                ("checkout", "2026-01-15T10:10:00Z", 0.18, 1100),
                ("catalog", "2026-01-15T10:00:00Z", 0.01, 120),
                ("catalog", "2026-01-15T10:05:00Z", 0.01, 125),
            ],
        )

    runbooks = [
        {
            "id": "RB-001",
            "title": "Checkout errors after deployment",
            "content": (
                "Compare error rates before and after the deployment. "
                "Inspect deployment history and dependency health. "
                "A recent deployment is a hypothesis, not proof of cause. "
                "A rollback requires operator approval."
            ),
        },
        {
            "id": "RB-002",
            "title": "Dependency timeout investigation",
            "content": (
                "Check upstream service status when latency rises. "
                "Do not assume a deployment caused dependency failures. "
                "Escalate when the available evidence is insufficient."
            ),
        },
    ]


    # Dedicated fictional mitigation-policy rehearsal.
    with sqlite3.connect(DATA / "incidents.db") as connection:
        connection.executemany(
            "INSERT OR REPLACE INTO metrics VALUES (?, ?, ?, ?)",
            [
                ("checkout-rehearsal", "2026-01-15T10:00:00Z", 0.01, 140),
                ("checkout-rehearsal", "2026-01-15T10:01:00Z", 0.01, 145),
                ("checkout-rehearsal", "2026-01-15T10:02:00Z", 0.01, 150),
                ("checkout-rehearsal", "2026-01-15T10:05:00Z", 0.12, 820),
                ("checkout-rehearsal", "2026-01-15T10:10:00Z", 0.18, 1100),
                ("checkout-rehearsal", "2026-01-15T10:15:00Z", 0.15, 960),
            ],
        )
    runbooks.append({
        "id": "RB-REHEARSAL",
        "title": "checkout-rehearsal deployment errors mitigation policy",
        "content": json.dumps({
            "service": "checkout-rehearsal",
            "active_version": "v1.2.0",
            "target_version": "v1.1.0",
            "min_observations_per_window": 3,
            "min_error_rate_increase": 0.10,
            "simulation_only": True,
        }),
    })

    (DATA / "runbooks.json").write_text(
        json.dumps(runbooks, indent=2),
        encoding="utf-8",
    )

    print("PASS — fictional metrics and runbooks created.")


if __name__ == "__main__":
    main()