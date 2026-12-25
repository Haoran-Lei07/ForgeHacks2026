"""Standalone synthetic C. Bind to loopback only. No database or key required."""

import os

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from forge.auth import service
from forge.contracts import Job
from forge.db import LOCAL, MODE
from forge.mock_c import simulate

if not LOCAL:
    raise RuntimeError("Local demo only")

app = FastAPI(title="ForgeHacks mock risk agent")


def deliver(data):
    port = 8002 if MODE == "test" else 8000
    response = httpx.post(
        f"http://127.0.0.1:{port}/internal/v1/analysis-results",
        json=data,
        headers={"Authorization": "Bearer demo-c"},
        timeout=5,
        trust_env=False,
        follow_redirects=False,
    )
    response.raise_for_status()


@app.post("/internal/v1/analysis-jobs", dependencies=[Depends(service)])
def analyze(job: Job, background: BackgroundTasks, idempotency_key: str = Header()):
    if idempotency_key != str(job.job_id):
        raise HTTPException(409)
    result = simulate(job).model_dump(mode="json")
    if os.getenv("FORGE_MOCK_ASYNC") == "1":
        background.add_task(deliver, result)
        return JSONResponse({"job_id": str(job.job_id)}, 202)
    return result
