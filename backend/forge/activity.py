"""Subscription-scoped activity. Old evidence and feedback remain visible as history only."""

from shared.notice_guard import unsafe
from .advisories import summary
from .jobs import engine
from .monitoring import model_mode


def snapshot(c, uid):
    workers = {
        r["name"]: r
        for r in c.execute(
            "SELECT *,beat>now()-interval '90 seconds' fresh FROM worker_state"
        )
    }

    def status(name):
        row = workers.get(name)
        if not row or not row["fresh"]:
            return "offline"
        return row["error_code"] or "running"

    rows = c.execute(
        """
    WITH activity AS (
        SELECT w.id watch_id,coalesce(j.payload_json->'incident'->>'title',i.title) title,
          m.revision, m.method, m.reason_code reason,j.report_json->>'review_reason' review_reason,m.quote,e.source,j.engine,
          CASE WHEN e.source='hibp' AND m.decision='confirmed' AND i.state='active'
            AND m.revision=i.revision AND j.state='held' AND j.report_json->>'status'='unclear'
            THEN e.external_id END bulletin_id,
          CASE WHEN i.state='withdrawn' THEN 'withdrawn'
               WHEN j.state='obsolete' OR m.revision<>i.revision OR j.engine<>%s THEN 'superseded'
               WHEN m.review_error IS NOT NULL THEN 'failed'
               WHEN j.state='completed' AND j.report_json->>'status'='partial' THEN 'partial'
               WHEN j.state='held' AND j.report_json->>'status'='rejected' THEN 'rejected'
               ELSE coalesce(j.state,m.decision) END state,
          coalesce(j.error_code,m.review_error) error,m.reviewer,a.status feedback,e.retrieved_at detected,m.matched_at matched,
          m.reviewed_at reviewed,j.queued_at queued,j.started_at started,j.finished_at finished,a.created_at delivered
        FROM watchlist w JOIN matches m ON m.service_id=w.service_id
        JOIN incidents i ON i.id=m.incident_id JOIN evidence e ON e.id=m.evidence_ids[1]
        LEFT JOIN analysis_jobs j ON j.match_id=m.id
        LEFT JOIN alerts a ON a.watch_id=w.id AND a.job_id=j.id
        WHERE w.user_id=%s AND (a.id IS NOT NULL OR
        (m.revision=i.revision AND i.published_at>=w.created_at-interval '90 days'
         AND (j.id IS NULL OR j.state<>'obsolete')))
    )
    SELECT *,count(*) FILTER(WHERE state IN ('processing','queued','confirmed')) OVER() pending,
        count(*) FILTER(WHERE state IN ('held','rejected')) OVER() held,
        count(*) FILTER(WHERE state='failed') OVER() failed FROM activity
    ORDER BY (state IN ('superseded','withdrawn')),matched DESC,watch_id LIMIT 101
    """,
        (engine(), uid),
    ).fetchall()
    counts = {k: rows[0][k] if rows else 0 for k in ("pending", "failed", "held")}
    for row in rows:
        if row["state"] == "rejected" or unsafe((row["title"], row["quote"])):
            row.update(title="Service notice blocked", quote=None, bulletin_id=None)
        for k in counts:
            del row[k]
    return dict(
        engine=engine(),
        advisories=summary(c),
        classifier=model_mode(),
        scheduler=status("scheduler"),
        last_beat=workers.get("scheduler", {}).get("beat"),
        risk=status("risk"),
        truncated=len(rows) > 100,
        decisions=rows[:100],
        **counts,
    )
