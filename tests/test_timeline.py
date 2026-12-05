import sqlite3

import pytest

import timeline


def test_comparison_uses_timestamp_order_and_cutoff(tmp_path, monkeypatch):
    database = tmp_path / "metrics.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            "CREATE TABLE metrics "
            "(service TEXT, observed_at TEXT, error_rate REAL, latency_ms REAL)"
        )
        connection.executemany(
            "INSERT INTO metrics VALUES (?, ?, ?, ?)",
            [
                ("checkout", "2026-01-15T10:00:00Z", 0.01, 140),
                ("checkout", "2026-01-15T10:03:00Z", 0.12, 820),
                ("checkout", "2026-01-15T10:10:00Z", 0.18, 1100),
                ("catalog", "2026-01-15T10:00:00Z", 0.99, 9999),
            ],
        )
    monkeypatch.setattr(timeline, "DATABASE", database)

    result = timeline.compare_deployment(
        "checkout", "2026-01-15T05:03:00-05:00"
    )

    assert result.before.observations == 1
    assert result.after.observations == 2
    assert result.error_rate_change == pytest.approx(0.14)
    assert result.latency_change_ms == pytest.approx(820)


def test_missing_window_is_rejected():
    with pytest.raises(ValueError, match="Both comparison windows"):
        timeline.summarize([])


def test_timezone_is_required():
    with pytest.raises(ValueError, match="timezone"):
        timeline.parse_time("2026-01-15T10:03:00")
