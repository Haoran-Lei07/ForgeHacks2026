"""Operator-only, single-job reanalysis. No HTTP route or automatic retry."""

import argparse
from uuid import UUID, uuid4

from forge.contracts import parse_job, JobV2
from forge.db import SOURCE, db
from forge.jobs import engine, collect_evidence
from psycopg.types.json import Jsonb


def reanalyze(job_id: UUID, *, apply: bool = False) -> UUID | None:
    """Return the fresh ID on enqueue, or None for a successful preview."""
    policy = engine()
    if policy == "mock/v2":
        raise ValueError("Select the real agent for this environment first.")
    with db() as c:
        # Serialize with reconcile(), ingestion and receive(). Keep a queued
        # replacement in this same transaction so the old result isn't restored.
        c.execute("SELECT pg_advisory_xact_lock(92175)")
        row = c.execute(
            """SELECT j.match_id,j.payload_json,m.revision,e.id evidence_id,
                      i.id incident_id,m.service_id,e.excerpt,i.digest,m.evidence_ids
               FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
               JOIN incidents i ON i.id=m.incident_id AND i.revision=m.revision
               JOIN evidence e ON e.id=m.evidence_ids[1] AND e.incident_id=i.id
                 AND e.digest=i.digest AND e.source=i.source
               WHERE j.id=%s AND j.engine=%s AND j.state='held'
                 AND j.report_json->>'status'='unclear'
                 AND m.decision='confirmed' AND i.state='active' AND i.source=%s
                 AND EXISTS (SELECT FROM watchlist w WHERE w.service_id=m.service_id
                   AND i.published_at>=w.created_at-interval '90 days')
                 AND NOT EXISTS (SELECT FROM alerts a WHERE a.job_id=j.id)
               FOR UPDATE OF j""",
            (job_id, policy, SOURCE),
        ).fetchone()
        if row is None:
            raise ValueError("No eligible current, subscribed, unclear job for this engine.")
        old = parse_job(row["payload_json"])
        current = collect_evidence(c, row, isinstance(old, JobV2))
        if (
            old.job_id != job_id
            or old.demo != (SOURCE=="demo_fixture")
            or old.incident.id != row["incident_id"]
            or old.incident.revision != row["revision"]
            or old.service.id != row["service_id"]
            or current is None
            or [e.id for e in old.evidence] != row["evidence_ids"]
            or any(e.excerpt != new["excerpt"] or e.source != new["source"]
                   or (isinstance(old, JobV2) and (e.origin_id != new["origin_id"]
                       or e.original_length != new["original_length"]))
                   or str(e.url) != new["url"] or getattr(e,"original_length",len(e.excerpt)) != len(e.excerpt)
                   for e,new in zip(old.evidence, current))
        ):
            raise ValueError("The stored job or evidence is inconsistent or incomplete.")
        if not apply:
            return None
        new_id = uuid4()
        payload = dict(row["payload_json"], job_id=str(new_id))
        c.execute("UPDATE analysis_jobs SET state='obsolete' WHERE id=%s", (job_id,))
        c.execute(
            """INSERT INTO analysis_jobs(id, match_id, payload_json, engine)
               VALUES (%s,%s,%s,%s)""",
            (new_id, row["match_id"], Jsonb(payload), policy),
        )
        c.execute(
            "INSERT INTO audit_log(job_id, reason) VALUES (%s,%s)",
            (job_id, f"manual_reanalysis:{new_id}"),
        )
        return new_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_id", type=UUID, help="Existing held job UUID")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Queue one fresh analysis. May incur API charges and deliver alerts.",
    )
    args = parser.parse_args()
    try:
        new_id = reanalyze(args.job_id, apply=args.apply)
    except ValueError as exc:
        parser.error(str(exc) if type(exc) is ValueError else "Invalid stored job.")
    if new_id:
        print(f"Queued {new_id} for the existing worker.")
    else:
        print("Eligible. Preview only. Add --apply to queue one billable analysis.")


if __name__ == "__main__":
    main()
