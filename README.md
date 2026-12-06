# OpsPilot — Stateful Multi-Tool Agentic Workflow

A local prototype using LangGraph, Gemini, Pydantic, SQLite,
FastAPI, and Docker.

## Workflow

Goal → Validated plan → Three tools → Rule-based verifier → Structured result

Tools inspect fictional SQL metrics, HTTP deployment history,
and local runbooks. Gemini chooses tool order and reasons.

## Verified results

- 27 automated tests passed locally.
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

The verifier does not gather additional evidence. Dependency health is
not checked. Before/after timing does not establish causation.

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

The current checkout scenario still recommends gathering more evidence.
Eligible rollback paths are covered using synthetic test fixtures.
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
