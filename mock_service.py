from fastapi import FastAPI, Query


app = FastAPI(title="OpsPilot Fictional Deployment Service")

DEPLOYMENTS = [
    {
        "deployment_id": "deploy-102",
        "service": "checkout",
        "version": "v1.2.0",
        "deployed_at": "2026-01-15T10:03:00Z",
        "status": "active",
    },
    {
        "deployment_id": "deploy-101",
        "service": "checkout",
        "version": "v1.1.0",
        "deployed_at": "2026-01-14T09:00:00Z",
        "status": "previous",
    },
]


@app.get("/health")
def health():
    return {"status": "ok", "data": "fictional"}


@app.get("/deployments")
def deployments(service: str = Query(min_length=1)):
    return [
        item for item in DEPLOYMENTS
        if item["service"] == service
    ]