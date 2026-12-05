import json
from pathlib import Path
from unittest.mock import patch

import httpx

from schemas import InvestigationResult
from tools import Deployment, MetricsResult
from workflow import build_workflow


def run_case(name, failures, malformed=False):
    calls = []

    def deployments(service):
        calls.append(service)
        if malformed:
            raise ValueError("Injected malformed deployment output")
        if len(calls) <= failures:
            raise httpx.ConnectError("Injected temporary failure")
        return [
            Deployment(
                deployment_id="deploy-102",
                service=service,
                version="v1.2.0",
                deployed_at="2026-01-15T10:03:00Z",
                status="active",
            )
        ]

    # All tool data is injected. No network or model requests occur.
    with (
        patch("workflow.query_metrics", return_value=MetricsResult(
            service="checkout",
            observations=3,
            average_error_rate=0.10,
            average_latency_ms=680,
        )),
        patch("workflow.get_deployments", side_effect=deployments),
        patch("workflow.search_runbooks", return_value=[{
            "id": "RB-001",
            "title": "Checkout investigation",
            "content": "Investigate before taking action.",
        }]),
        patch("workflow.compare_deployment") as comparison,
        patch("recovery.time.sleep"),
    ):
        from timeline import DeploymentComparison, WindowMetrics

        comparison.return_value = DeploymentComparison(
            service="checkout",
            deployment_time="2026-01-15T10:03:00Z",
            before=WindowMetrics(
                observations=1,
                average_error_rate=0.01,
                average_latency_ms=140,
            ),
            after=WindowMetrics(
                observations=2,
                average_error_rate=0.15,
                average_latency_ms=960,
            ),
            error_rate_change=0.14,
            latency_change_ms=820,
            limitation="Injected small windows; causation is unproven.",
        )
        output = build_workflow().invoke({"service": "checkout"})

    trace = output["trace"]
    result = InvestigationResult.model_validate(output["result"])
    failed = malformed or failures >= 3
    expected_attempts = 1 if malformed else min(failures + 1, 3)

    expected_starts = [
        "tool:query_metrics:started",
        "tool:get_deployments:started",
        "tool:search_runbooks:started",
    ]
    actual_starts = [
        event for event in trace
        if event.startswith("tool:") and event.endswith(":started")
    ]

    checks = {
        "tool_order_matches_plan": actual_starts == expected_starts,
        "attempt_budget_correct": len(calls) == expected_attempts,
        "retry_trace_correct": sum(
            ":retry_after_attempt:" in event for event in trace
        ) == expected_attempts - 1,
        "verifier_completed": trace[-1] == "verifier:completed",
        "status_correct": result.status == (
            "tool_failure" if failed else "insufficient_evidence"
        ),
        "action_correct": result.recommended_action == (
            "escalate" if failed else "gather_more_evidence"
        ),
        "no_action_executed": result.action_executed is False,
        "other_evidence_preserved": all(
            tool in output["observations"]
            for tool in ("query_metrics", "search_runbooks")
        ),
    }
    return {
        "case": name,
        "passed": all(checks.values()),
        "checks": checks,
        "deployment_attempts": len(calls),
        "trace": trace,
    }


def main():
    cases = [
        run_case("successful_investigation", failures=0),
        run_case("temporary_failure_recovers", failures=2),
        run_case("retry_budget_exhausted", failures=3),
        run_case("malformed_output_not_retried", failures=0, malformed=True),
    ]
    report = {
        "evaluation": "Deterministic workflow trajectory checks",
        "scope": (
            "Injected tool responses and fixed planner. "
            "Does not evaluate Gemini planning quality or approval flows."
        ),
        "passed": sum(case["passed"] for case in cases),
        "total": len(cases),
        "cases": cases,
    }
    root = Path(__file__).resolve().parent
    path = root / "reports" / "trajectory_evaluation.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for case in cases:
        print(f"{'PASS' if case['passed'] else 'FAIL'} — {case['case']}")
        for check, passed in case["checks"].items():
            if not passed:
                print("  Failed check:", check)

    print(f"\nPassed: {report['passed']}/{report['total']}")
    print("Saved:", path)
    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
