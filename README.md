# OpsPilot — Stateful Incident Investigation Agent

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

Approval is a separate simulated rollback exercise, not integrated
remediation. Langfuse, authentication, and production deployment are
not implemented.

Docker stores checkpoints in the opspilot-data volume.
docker compose down retains data; adding -v deletes it.
