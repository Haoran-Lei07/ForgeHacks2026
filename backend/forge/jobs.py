import os
from uuid import uuid4

import httpx
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from .auth import service_secret
from .contracts import Job, Report
from .db import LOCAL, db, health
from .monitoring import confirm_matches, queue_candidates


# Re-evaluate the current revision and subscription on every fan-out.
def distribute(c):
    c.execute("""INSERT INTO alerts(watch_id,job_id)
    SELECT w.id,j.id FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
    JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
    JOIN watchlist w ON w.service_id=m.service_id
    WHERE i.state='active' AND m.decision='confirmed' AND j.state='completed'
    AND i.published_at>=w.created_at-interval '90 days'
    ON CONFLICT DO NOTHING""")


def reconcile():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(92175)")
        c.execute(
            "UPDATE checks SET status='running' WHERE status IN ('queued','partial','failed')"
        )
        confirm_matches(c)
        queue_candidates(c)
        rows = c.execute("""SELECT m.id,m.method,m.reason_code,m.evidence_ids,i.id incident_id,i.title,i.revision,i.kind,
        i.occurred_on,i.published_at,i.data_classes,s.id service_id,s.canonical_domain,s.display_name,
        e.id evidence_id,e.source,e.source_url,e.excerpt,e.retrieved_at
        FROM matches m JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
        JOIN services s ON s.id=m.service_id JOIN evidence e ON e.id=m.evidence_ids[1] AND e.incident_id=i.id AND e.digest=i.digest
        WHERE m.decision='confirmed' AND i.state='active'
        AND EXISTS(SELECT FROM watchlist w WHERE w.service_id=m.service_id AND i.published_at>=w.created_at-interval '90 days')
        AND NOT EXISTS(SELECT FROM analysis_jobs WHERE match_id=m.id)""").fetchall()
        for r in rows:
            job = Job(
                schema_version="1.0",
                job_id=uuid4(),
                scope="service_only",
                demo=LOCAL,
                personal_exposure="unknown",
                incident=dict(
                    id=r["incident_id"],
                    **{
                        k: r[k]
                        for k in (
                            "title",
                            "revision",
                            "kind",
                            "occurred_on",
                            "published_at",
                            "data_classes",
                        )
                    },
                ),
                service={
                    "id": r["service_id"],
                    "name": r["display_name"],
                    "domain": r["canonical_domain"],
                },
                match={
                    "decision": "confirmed",
                    "method": r["method"],
                    "reason_code": r["reason_code"],
                    "evidence_ids": r["evidence_ids"],
                },
                evidence=[
                    {
                        "id": r["evidence_id"],
                        "source": r["source"],
                        "url": r["source_url"],
                        "excerpt": r["excerpt"],
                        "retrieved_at": r["retrieved_at"],
                    }
                ],
            )
            c.execute(
                "INSERT INTO analysis_jobs(id,match_id,payload_json) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                (job.job_id, r["id"], Jsonb(job.model_dump(mode="json"))),
            )
        distribute(c)
        status = health(c)["source_health"]
        c.execute(
            "UPDATE checks SET status=%s WHERE status='running'",
            (
                "done"
                if status == "ok"
                else "failed"
                if status == "unavailable"
                else "partial",
            ),
        )
        c.execute(
            """UPDATE checks SET request_key=NULL,request_digest=NULL,response_json=NULL WHERE request_key IS NOT NULL AND created_at<=now()-interval '24 hours'"""
        )
        c.execute(
            """DELETE FROM services s WHERE coverage='exact_only' AND NOT EXISTS(SELECT FROM watchlist WHERE service_id=s.id)"""
        )


def receive(report: Report):
    data = report.model_dump(mode="json")
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(92175)")
        job = c.execute(
            """SELECT j.*,i.revision,i.state incident_state,m.revision match_revision
        FROM analysis_jobs j JOIN matches m ON m.id=j.match_id JOIN incidents i ON i.id=m.incident_id
        WHERE j.id=%s FOR UPDATE OF j""",
            (report.job_id,),
        ).fetchone()

        def refuse(status, reason):
            c.execute(
                "INSERT INTO audit_log(job_id,reason) VALUES(%s,%s)",
                (report.job_id, reason),
            )
            return status

        if not job:
            return refuse(404, "unknown_job")
        if (
            job["incident_state"] != "active"
            or not job["revision"] == job["match_revision"] == report.revision
        ):
            return refuse(409, "obsolete")
        allowed = {e["id"] for e in job["payload_json"]["evidence"]}
        if any(
            str(i) not in allowed for claim in report.claims for i in claim.evidence_ids
        ):
            return refuse(422, "unknown_evidence")
        if job["report_json"]:
            return 200 if job["report_json"] == data else refuse(409, "conflict")
        state = "completed" if report.status == "verified" else "held"
        c.execute(
            "UPDATE analysis_jobs SET state=%s,report_json=%s,lease_until=NULL,error_code=NULL WHERE id=%s",
            (state, Jsonb(data), report.job_id),
        )
        if state == "completed":
            distribute(c)
        return 200


def claim():
    with db() as c:
        c.execute("""UPDATE analysis_jobs SET state='failed',error_code='retry_exhausted'
        WHERE attempts>=4 AND ((state='processing' AND lease_until<=now()) OR state='queued')""")
        return c.execute("""WITH ready AS (
        SELECT j.id FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
        JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
        WHERE ((j.state='queued' AND j.next_attempt_at<=now()) OR (j.state='processing' AND j.lease_until<=now()))
        AND i.state='active' AND m.decision='confirmed' AND j.attempts<4
        AND EXISTS(SELECT FROM watchlist w WHERE w.service_id=m.service_id AND i.published_at>=w.created_at-interval '90 days')
        ORDER BY j.next_attempt_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED)
        UPDATE analysis_jobs j SET state='processing',attempts=attempts+1,lease_until=now()+interval '5 minutes'
        FROM ready WHERE j.id=ready.id RETURNING j.*""").fetchone()


def dispatch(limit=50):
    port = os.getenv("FORGE_DEMO_C_PORT", "") if LOCAL else ""
    if port and (
        not port.isascii() or not port.isdecimal() or not 1024 <= int(port) <= 65535
    ):
        raise ValueError("FORGE_DEMO_C_PORT must be a local port from 1024 to 65535")
    url = (
        f"http://127.0.0.1:{port}/internal/v1/analysis-jobs"
        if port
        else os.getenv("C_URL", "")
    )
    if not LOCAL and not url.startswith("https://"):
        return 0
    token = service_secret()
    count = 0
    for _ in range(limit):
        row = claim()
        if not row:
            break
        count += 1
        payload = row["payload_json"]
        try:
            if payload.get("demo") is not LOCAL:
                raise ValueError("Mixed deployment modes")
            if LOCAL and not port:
                from .mock_c import simulate

                result = simulate(Job.model_validate(payload))
            else:
                response = httpx.post(
                    url,
                    json=payload,
                    timeout=15,
                    follow_redirects=False,
                    trust_env=False,
                    headers={
                        "Idempotency-Key": str(row["id"]),
                        "Authorization": "Bearer " + token,
                    },
                )
                if response.status_code == 202 and response.json().get("job_id") == str(
                    row["id"]
                ):
                    continue
                if response.status_code != 200:
                    raise ValueError()
                result = Report.model_validate(response.json())
            if result.job_id != row["id"] or receive(result) != 200:
                raise ValueError()
        except (ValueError, ValidationError, httpx.HTTPError, AttributeError):
            with db() as c:
                c.execute(
                    """UPDATE analysis_jobs SET state=CASE WHEN attempts>=4 THEN 'failed' ELSE 'queued' END,
                error_code='delivery_failed',next_attempt_at=now()+interval '30 seconds'*power(2,attempts),
                lease_until=NULL WHERE id=%s AND state='processing' AND attempts=%s""",
                    (row["id"], row["attempts"]),
                )
    return count
