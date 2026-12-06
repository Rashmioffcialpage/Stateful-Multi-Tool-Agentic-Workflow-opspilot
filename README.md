# OpsPilot — Stateful Multi-Tool Agentic Workflow

[![Tests](https://github.com/Rashmioffcialpage/Stateful-Multi-Tool-Agentic-Workflow-opspilot/actions/workflows/tests.yml/badge.svg)](https://github.com/Rashmioffcialpage/Stateful-Multi-Tool-Agentic-Workflow-opspilot/actions/workflows/tests.yml)

A local prototype using LangGraph, Gemini, Pydantic, SQLite,
FastAPI, and Docker.

## Workflow

Goal → Validated plan → Three tools → Rule-based verifier → Structured result

Tools inspect fictional SQL metrics, HTTP deployment history,
and local runbooks. Gemini chooses tool order and reasons.

## Verified results

- 53 automated tests passed locally.
- 4/4 controlled trajectory scenarios passed.
- Gemini investigations ran locally and inside Docker.
- Saved investigations reloaded across processes and containers.
- Separate approval/rejection simulation tested with persisted state.

## Run with Docker

Create .env from .env.example and configure your Gemini key locally.
Never commit .env.

    docker compose build mock-api
    docker compose up -d --wait mock-api
    docker compose run --rm investigator start --thread example-001 --llm
    docker compose run --rm investigator show --thread example-001

Omit --llm to use the fixed planner without a Gemini request.
Use a new thread ID for each investigation.

API documentation: http://127.0.0.1:8011/docs

## Tests and evaluation

    python -m pytest tests/ -q
    python evaluate_trajectories.py

Report: [Trajectory evaluation](reports/trajectory_evaluation.json)

## Limits

All operational data is fictional. Planning requires three fixed tools.
Invalid plans receive one correction attempt. Deployment HTTP calls
allow at most three attempts for temporary failures.

With --followup, the verifier requests one dependency-health check and verifies again. Before/after timing does not establish causation.

Rollback approval is integrated into the investigation graph; execution remains simulated. Authentication and production deployment are not implemented.

Docker stores checkpoints in the opspilot-data volume.
docker compose down retains data; adding -v deletes it.

## Langfuse tracing

Verified locally with Langfuse SDK 5.3.0.

The traced runner records an investigation root span with planner,
executor, and verifier child spans, including the validated plan,
execution trace, and structured result.

Configure LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY, and
LANGFUSE_SECRET_KEY in your local .env, then run:

    python run_traced.py

Keep the local mock API running on port 8010.
This command calls Gemini and sends fictional investigation data
to Langfuse. Token usage and cost tracking are not yet implemented.

## Integrated investigation approval

The investigation graph now checks rollback recommendations before
creating an approval request.

- Insufficient evidence and tool failures do not request rollback.
- An eligible recommendation requires evidence and one active and one
  previous deployment with different versions.
- The graph pauses with SQLite-persisted state for approve/reject input.
- Approval records a simulation only; no deployment changes occur.
- Decisions are refused when no approval is pending.

For an investigation with a pending request:

    python decide_investigation.py approve --thread THREAD_ID

Or:

    python decide_investigation.py reject --thread THREAD_ID

Checkout with --followup escalates after checking dependency evidence. The checkout-rehearsal scenario reaches approval through actual tools and the real verifier under an explicit fictional mitigation policy.
The standalone approval_demo.py remains available as a training example.

## Local dashboard

Install the dashboard dependencies:

    python -m pip install -r requirements-dashboard.txt

Start the Docker mock API:

    docker compose up -d --wait mock-api

Launch the dashboard against that API:

    MOCK_SERVICE_URL=http://127.0.0.1:8011 python -m streamlit run dashboard.py --server.port 8503

Open http://localhost:8503.

The dashboard supports fixed or Gemini planning, optional bounded
dependency follow-up, saved-thread loading, evidence inspection,
execution traces, JSON download, and pending simulation decisions.

The checkout scenario demonstrates escalation after one dependency
follow-up. Dashboard investigations are not currently Langfuse-instrumented;
use run_traced.py for traced investigations.

## Demo screenshots

### Investigation dashboard
![OpsPilot investigation dashboard](screenshots/opspilot-dashboard.png)

### Langfuse workflow trace
Planner, executor, verifier, dependency follow-up, and second verification.
![OpsPilot Langfuse trace](screenshots/opspilot-trace.png)

## Completion checks

| Evaluation | Verified result |
| --- | --- |
| Automated tests | 53 passed locally |
| Original retry trajectory scenarios | 4/4 passed |
| Evidence and approval workflow paths | 4/4 passed |
| Live Gemini planner contract checks | 5/5 passed |

Three additional end-to-end rehearsal tests cover approval, rejection,
and conflicting dependency evidence. Run the suite for the current total.

Reports:
- [Retry trajectories](reports/trajectory_evaluation.json)
- [Evidence and approval paths](reports/workflow_paths.json)
- [Live planner contract checks](reports/planner_evaluation.json)

Offline workflow evaluation uses actual SQL queries, runbook search,
validation, verification, and checkpoints. FastAPI runs in-process.

The live planner evaluation checks validated outputs after up to one
correction. It does not independently measure diagnostic quality,
first-response accuracy, or general prompt-injection safety.
Live Gemini evaluation is manual and is not run in CI.

## Reachable approval rehearsal

Seed the fictional data and start the Docker mock API before running:

    MOCK_SERVICE_URL=http://127.0.0.1:8011 python run_investigation.py start --thread rehearsal-example-001 --service checkout-rehearsal --followup

This scenario evaluates an explicit fictional mitigation policy:
minimum metric-window sizes, an error-rate increase threshold,
expected deployment versions, and a healthy dependency snapshot.

If eligible, execution pauses for operator review:

    python decide_investigation.py approve --thread rehearsal-example-001

Use reject instead of approve to decline.
The saved decision survives reopening the process.
Approval records a simulation only; no deployment is changed.
Policy eligibility does not establish root cause.

## Reproducible dashboard investigations

- Scenario selection supports checkout investigation and rollback rehearsal.
- New dashboard runs save their metric observations.
- Charts, metric summaries, and before/after verification use those same
  observations instead of rereading changing metrics.
- Planner mode and follow-up settings are saved before planning.
- Resumed runs use their saved settings.
- Older checkpoints remain readable; those without saved settings require
  their original execution flags.

Metric snapshots currently cover dashboard runs. Other evidence sources
are not captured in a single atomic snapshot.

The dashboard also provides node-completion progress, metric charts,
recent-investigation selection, and saved run details.

## Tool-level tracing validation

The local test suite passed **58 tests** after adding optional
Langfuse tool and attempt spans.

- Tool calls appear beneath executor and dependency follow-up spans.
- Individual attempts appear beneath their tool span.
- Tool outputs record status, attempt count, retry count, and elapsed time.
- An offline test verifies temporary-failure recovery, nested retry spans,
  and tracing context cleanup.
- A Docker investigation was checked in Langfuse to confirm span nesting.

Tracing is enabled by `run_traced.py`. Ordinary offline runs do not
require a Langfuse connection. With tracing enabled, recorded tool
elapsed times include span handling overhead.

The demo uses fictional operational data. Rollback outcomes remain
simulations.
