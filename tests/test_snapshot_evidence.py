from unittest.mock import patch

import pytest

import timeline
import workflow
from snapshot_evidence import snapshot_rows


def snapshot():
    return {
        "service": "checkout",
        "captured_at": "2026-12-06T12:00:00Z",
        "source": "fictional test snapshot",
        "rows": [
            {"time": "2026-01-15T10:00:00Z",
             "error_rate": 0.01, "latency_ms": 140},
            {"time": "2026-01-15T10:05:00Z",
             "error_rate": 0.15, "latency_ms": 960},
        ],
    }


def test_comparison_uses_snapshot_without_database(tmp_path, monkeypatch):
    monkeypatch.setattr(timeline, "DATABASE", tmp_path / "missing.db")
    with patch.object(
        timeline.sqlite3, "connect",
        side_effect=AssertionError("Database must not be read"),
    ):
        comparison = timeline.compare_deployment(
            "checkout",
            "2026-01-15T10:03:00Z",
            metric_snapshot=snapshot(),
        )
    assert comparison.error_rate_change == pytest.approx(0.14)
    assert comparison.latency_change_ms == pytest.approx(820)


def test_executor_summary_uses_same_snapshot():
    state = {
        "service": "checkout",
        "metric_snapshot": snapshot(),
        "trace": [],
        "plan": {
            "service": "checkout",
            "steps": [{"tool": "query_metrics", "reason": "Inspect metrics."}],
        },
    }
    with patch.object(
        workflow, "query_metrics",
        side_effect=AssertionError("Live metrics must not be read"),
    ):
        output = workflow.execute_node(state)

    assert output["errors"] == []
    metrics = output["observations"]["query_metrics"]
    assert metrics["observations"] == 2
    assert metrics["average_error_rate"] == pytest.approx(0.08)
    assert metrics["average_latency_ms"] == pytest.approx(550)


def test_wrong_service_snapshot_is_rejected():
    with pytest.raises(ValueError, match="another service"):
        snapshot_rows(snapshot(), "catalog")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 1.5])
def test_invalid_error_rates_are_rejected(value):
    data = snapshot()
    data["rows"][0]["error_rate"] = value
    with pytest.raises(ValueError):
        snapshot_rows(data, "checkout")
