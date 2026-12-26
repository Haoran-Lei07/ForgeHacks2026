import os
from uuid import uuid4

import httpx
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from .auth import service_secret
from .contracts import Failure, Job, Report
from .db import LOCAL, MODE, db, health
from .monitoring import confirm_matches, queue_candidates


def engine():
    if MODE == "production":
        return "live/gpt-5.4-mini/v2"
    mode = os.getenv("FORGE_ENGINE", "mock" if MODE == "test" else "demo")
    if mode == "mock":
        return "mock/v2"
    if mode == "demo":
        return "demo/gpt-5.4-mini/v2"
    raise ValueError("Select mock or demo explicitly")


def target():
    if LOCAL:
        if engine() == "mock/v2":
            if os.getenv("FORGE_DEMO_C_PORT"):
                raise ValueError("Mock mode cannot use Agent C")
            return None
        port = os.getenv("FORGE_DEMO_C_PORT", "8100")
        if (
            not port.isascii()
            or not port.isdecimal()
            or not 1024 <= int(port) <= 65535
            or int(port) == 8000
        ):
            raise ValueError("Invalid Agent C port")
        return f"http://127.0.0.1:{port}/internal/v1/analysis-jobs"
    url = os.getenv("C_URL", "")
    if not url.startswith("https://") or not url.endswith("/internal/v1/analysis-jobs"):
        raise ValueError("C_URL must be the HTTPS jobs endpoint")
    return url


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
        # Never serve a simulation after enabling the model, or reuse an old policy.
        c.execute(
            "UPDATE analysis_jobs SET state='obsolete' WHERE state<>'obsolete' AND engine<>%s",
            (engine(),),
        )
        # Restore only final reports from this same engine and current revision.
        # Keep original alert IDs and feedback across demo -> mock -> demo.
        c.execute(
            """WITH reusable AS (
            SELECT DISTINCT ON (j.match_id) j.id
            FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
            JOIN incidents i ON i.id=m.incident_id AND i.revision=m.revision
            WHERE j.engine=%s AND j.state='obsolete' AND j.report_json IS NOT NULL
            AND i.state='active' AND m.decision='confirmed'
            AND NOT EXISTS(SELECT FROM analysis_jobs current_job
                WHERE current_job.match_id=m.id AND current_job.state<>'obsolete')
            ORDER BY j.match_id,j.finished_at DESC NULLS LAST,j.id
        )
        UPDATE analysis_jobs j SET state=CASE WHEN report_json->>'status'='verified'
            THEN 'completed' ELSE 'held' END FROM reusable WHERE j.id=reusable.id""",
            (engine(),),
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
        AND NOT EXISTS(SELECT FROM analysis_jobs WHERE match_id=m.id AND state<>'obsolete')""").fetchall()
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
                "INSERT INTO analysis_jobs(id,match_id,payload_json,engine) VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (job.job_id, r["id"], Jsonb(job.model_dump(mode="json")), engine()),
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
            job["state"] in ("obsolete", "failed")
            or job["engine"] != engine()
            or job["incident_state"] != "active"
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
            "UPDATE analysis_jobs SET state=%s,report_json=%s,finished_at=now(),lease_until=NULL,error_code=NULL WHERE id=%s",
            (state, Jsonb(data), report.job_id),
        )
        if state == "completed":
            distribute(c)
        return 200


def claim():
    with db() as c:
        c.execute("""UPDATE analysis_jobs SET state='failed',finished_at=now(),error_code='retry_exhausted'
        WHERE attempts>=4 AND ((state='processing' AND lease_until<=now()) OR state='queued')""")
        return c.execute(
            """WITH ready AS (
        SELECT j.id FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
        JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
        WHERE ((j.state='queued' AND j.next_attempt_at<=now()) OR (j.state='processing' AND j.lease_until<=now()))
        AND i.state='active' AND m.decision='confirmed' AND j.attempts<4 AND j.engine=%s
        AND EXISTS(SELECT FROM watchlist w WHERE w.service_id=m.service_id AND i.published_at>=w.created_at-interval '90 days')
        ORDER BY j.next_attempt_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED)
        UPDATE analysis_jobs j SET state='processing',started_at=now(),error_code=NULL,attempts=attempts+1,lease_until=now()+interval '5 minutes'
        FROM ready WHERE j.id=ready.id RETURNING j.*""",
            (engine(),),
        ).fetchone()


def failure(job_id, code, attempt=None):
    """Replay a lost delivery with its original ID. A model retry needs a fresh cache key."""
    with db() as c:
        job = c.execute(
            "SELECT * FROM analysis_jobs WHERE id=%s FOR UPDATE", (job_id,)
        ).fetchone()
        if (
            not job
            or job["state"] != "processing"
            or (attempt is not None and job["attempts"] != attempt)
        ):
            return False
        retry = code in ("provider_busy", "delivery_failed") and job["attempts"] < 4
        key = uuid4() if retry and code == "provider_busy" else job["id"]
        c.execute(
            """UPDATE analysis_jobs SET id=%s,payload_json=jsonb_set(payload_json,'{job_id}',to_jsonb(%s::text)),
             state=%s,error_code=%s,lease_until=NULL,
             next_attempt_at=now()+interval '10 seconds'*power(2,attempts-1),
             finished_at=CASE WHEN %s THEN NULL ELSE now() END WHERE id=%s""",
            (key, str(key), "queued" if retry else "failed", code, retry, job_id),
        )
        c.execute("INSERT INTO audit_log(job_id,reason) VALUES(%s,%s)", (job_id, code))
        return True


def dispatch(limit=50):
    url = target()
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
            if url is None:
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
                if response.status_code in (400, 401, 403, 404, 409, 422):
                    failure(
                        row["id"],
                        "configuration_error"
                        if response.status_code in (401, 403, 404)
                        else "invalid_job",
                        row["attempts"],
                    )
                    continue
                if response.status_code != 200:
                    raise ValueError()
                data = response.json()
                if data.get("error_code"):
                    failed = Failure.model_validate(data)
                    if failed.job_id != row["id"]:
                        raise ValueError()
                    failure(row["id"], failed.error_code, row["attempts"])
                    continue
                result = Report.model_validate(data)
            if result.job_id != row["id"] or receive(result) != 200:
                raise ValueError()
        except (ValueError, ValidationError, httpx.HTTPError, AttributeError):
            failure(row["id"], "delivery_failed", row["attempts"])
    return count
