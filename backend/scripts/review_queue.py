"""List current held jobs for an operator. Does not trigger inference."""

from forge.db import db
from forge.jobs import engine


def pending():
    with db() as c:
        return c.execute("""SELECT j.id,i.external_id,i.revision,
                j.report_json->>'review_reason' AS reason,j.finished_at
            FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
            JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
            WHERE j.state='held' AND i.state='active' AND j.engine=%s
              AND EXISTS(SELECT FROM watchlist w WHERE w.service_id=m.service_id
                AND i.published_at>=w.created_at-interval '90 days')
            ORDER BY j.finished_at,j.id""", (engine(),)).fetchall()


if __name__ == "__main__":
    import json
    for job in pending():
        print(json.dumps(job, default=str))
