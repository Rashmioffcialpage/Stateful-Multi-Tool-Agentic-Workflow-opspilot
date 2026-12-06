import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

import mock_service
import seed_data
import timeline
import tools
from workflow import build_workflow


def run_case(name, service, decision=None, degraded=False):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        data = root / "data"
        database = str(root / "checkpoints.sqlite")
        config = {"configurable": {"thread_id": name}}

        with (
            patch.object(seed_data, "DATA", data),
            patch.object(tools, "DATABASE", data / "incidents.db"),
            patch.object(tools, "RUNBOOKS", data / "runbooks.json"),
            patch.object(timeline, "DATABASE", data / "incidents.db"),
            TestClient(mock_service.app) as client,
        ):
            seed_data.main()

            def local_get(url, **kwargs):
                path = httpx.URL(url).path
                if degraded and path == "/dependencies":
                    return httpx.Response(
                        200,
                        request=httpx.Request("GET", url),
                        json=[{
                            "service": service,
                            "dependency": "payments",
                            "status": "degraded",
                            "observed_at": "2026-01-15T10:10:00Z",
                            "detail": "Injected conflicting evidence.",
                        }],
                    )
                return client.get(path, params=kwargs.get("params"))

            with (
                patch.object(tools.httpx, "get", side_effect=local_get),
                SqliteSaver.from_conn_string(database) as saver,
            ):
                graph = build_workflow(
                    checkpointer=saver, enable_followup=True
                )
                output = graph.invoke({"service": service}, config=config)
                pending = graph.get_state(config).next

            checks = {
                "one_followup_round": output["followup_attempts"] == 1,
                "two_verifier_passes": (
                    output["trace"].count("verifier:completed") == 2
                ),
                "no_tool_errors": not output["errors"],
                "dependency_evidence_recorded": any(
                    item["source"] == "get_dependency_health"
                    for item in output["result"]["evidence"]
                ),
                "no_real_action": output["result"]["action_executed"] is False,
            }

            if decision:
                checks["paused_for_approval"] = pending == ("approval",)
                checks["no_outcome_before_decision"] = (
                    "simulation_outcome" not in output
                )
                checks["policy_recommendation"] = (
                    output["result"]["recommended_action"]
                    == "request_rollback_approval"
                )

                if pending == ("approval",):
                    # Reopen persisted state without rerunning evidence tools.
                    with SqliteSaver.from_conn_string(database) as saver:
                        graph = build_workflow(
                            checkpointer=saver, enable_followup=True
                        )
                        output = graph.invoke(
                            Command(resume=decision), config=config
                        )
                        checks["completed_after_decision"] = (
                            graph.get_state(config).next == ()
                        )
                    checks["decision_saved"] = (
                        output["approval_decision"] == decision
                    )
                    checks["tools_not_repeated"] = (
                        output["trace"].count(
                            "tool:get_dependency_health:started"
                        ) == 1
                    )
                else:
                    checks["decision_saved"] = False
            else:
                checks["finished_without_approval"] = pending == ()
                checks["no_rollback_request"] = (
                    output.get("approval_request") is None
                )
                checks["escalated"] = (
                    output["result"]["recommended_action"] == "escalate"
                )

            return {
                "case": name,
                "passed": all(checks.values()),
                "checks": checks,
                "result": output["result"],
                "decision": output.get("approval_decision"),
                "trace": output["trace"],
            }


def main():
    cases = [
        run_case("checkout_dependency_escalation", "checkout"),
        run_case("rehearsal_approved", "checkout-rehearsal", "approve"),
        run_case("rehearsal_rejected", "checkout-rehearsal", "reject"),
        run_case(
            "conflicting_dependency_blocks_approval",
            "checkout-rehearsal",
            degraded=True,
        ),
    ]
    report = {
        "scope": (
            "Fixed planner; real SQL, runbook search, response validation, "
            "verifier, and SQLite checkpoints. FastAPI HTTP runs in-process. "
            "Fictional data. Does not evaluate Gemini planning quality."
        ),
        "passed": sum(case["passed"] for case in cases),
        "total": len(cases),
        "cases": cases,
    }

    path = Path(__file__).resolve().parent / "reports" / "workflow_paths.json"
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
