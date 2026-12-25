"""Deterministic test double. No model or mail transport."""

from fastapi import HTTPException

from .contracts import Job, Report


def simulate(job: Job) -> Report:
    if not job.demo or any(e.source != "demo_fixture" for e in job.evidence):
        raise HTTPException(422)
    return Report(
        schema_version="1.0",
        job_id=job.job_id,
        revision=job.incident.revision,
        status="verified",
        severity="medium",
        confidence="limited",
        personal_exposure="unknown",
        claims=[
            {
                "text": "Demo: A service incident was listed in the simulated catalog.",
                "evidence_ids": [job.evidence[0].id],
            }
        ],
        actions=["Review the service’s official notice."],
        notification_title="Demo · Service security notice",
    )
