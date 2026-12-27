import os
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Response,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb

from . import mail
from .activity import snapshot
from .auth import service, user
from .contracts import (
    Batch,
    BatchResult,
    Check,
    Failure,
    Feedback,
    FeedbackResult,
    Inbox,
    Receipt, ReportV2, CheckReceipt, Minimum, Preferences,
    Report,
    WatchList,
)
from .db import LOCAL, MODE, SOURCE, db, digest, health
from .domains import normalize
from .jobs import engine, failure, receive, reconcile

app = FastAPI(title="ForgeHacks B", version="1.0")
if os.getenv("UI_ORIGIN"):
    origin = urlsplit(os.environ["UI_ORIGIN"])
    if (
        not origin.hostname
        or origin.username
        or origin.password
        or origin.path
        or origin.query
        or origin.fragment
        or (
            LOCAL
            and (
                origin.hostname not in {"127.0.0.1", "localhost", "::1"}
                or origin.scheme not in {"http", "https"}
            )
        )
        or (not LOCAL and origin.scheme != "https")
    ):
        raise RuntimeError(
            "Use one exact UI origin without a path. Demo requires loopback. Production requires HTTPS."
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[os.environ["UI_ORIGIN"]],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Idempotency-Key", "Content-Type"],
    )


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    if request.url.path == "/internal/v1/analysis-results":
        with db() as c:
            c.execute("INSERT INTO audit_log(reason) VALUES ('invalid_report')")
    return JSONResponse({"detail": "invalid_request"}, 422)


@app.get("/v1/notifications", response_model=Preferences)
def preferences(uid=Depends(user)):
    with db() as c:
        row = c.execute(
            "SELECT minimum FROM mail_settings WHERE user_id=%s", (uid,)
        ).fetchone()
    return {"available": mail.available(), "minimum": row["minimum"] if row else "off"}


@app.post("/v1/notifications", response_model=Minimum)
def set_preferences(
    minimum: Literal["off", "medium", "high", "critical"], uid=Depends(user)
):
    with db() as c:
        if minimum == "off":
            c.execute("DELETE FROM mail_settings WHERE user_id=%s", (uid,))
        else:
            if not mail.available():
                raise HTTPException(503)
            if not c.execute(
                "SELECT id FROM auth.users WHERE id=%s AND email_confirmed_at IS NOT NULL AND email IS NOT NULL",
                (uid,),
            ).fetchone():
                raise HTTPException(403)
            c.execute(
                """INSERT INTO mail_settings(user_id,minimum) VALUES(%s,%s)
            ON CONFLICT(user_id) DO UPDATE SET minimum=excluded.minimum,enabled_at=now()""",
                (uid, minimum),
            )
    return {"minimum": minimum}


@app.get("/v1/services/aliases", response_model=dict[str, str])
def aliases(uid=Depends(user)):
    with db() as c:
        return {
            r["host"]: r["canonical_domain"]
            for r in c.execute(
                """SELECT host,canonical_domain FROM service_aliases JOIN services ON service_id=id WHERE coverage='mapped'"""
            )
        }


@app.get("/v1/watchlist", response_model=WatchList)
def watches(uid=Depends(user)):
    with db() as c:
        return dict(
            items=c.execute(
                """SELECT w.id,canonical_domain AS domain,created_at,coverage FROM watchlist w
        JOIN services s ON s.id=w.service_id WHERE w.user_id=%s ORDER BY created_at,w.id""",
                (uid,),
            ).fetchall(),
            monitoring=snapshot(c, uid),
            **health(c),
        )


def lock(c, uid):
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (str(uid),))


@app.post(
    "/v1/watchlist/batch",
    response_model=BatchResult,
    responses={
        202: {"description": "Queued", "model": BatchResult},
        422: {"model": BatchResult | dict[str, str], "description": "Invalid batch or rejected domains"},
        409: {"description": "Key conflict"},
        429: {"description": "Rate limited"},
    },
)
def batch(
    body: Batch,
    bg: BackgroundTasks,
    key: str = Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
        pattern=r"^[a-zA-Z0-9._:-]+$",
    ),
    uid=Depends(user),
):
    fingerprint = digest(body.model_dump())
    key = digest(key)
    with db() as c:
        lock(c, uid)
        c.execute(
            """UPDATE checks SET request_key=NULL,request_digest=NULL,response_json=NULL WHERE user_id=%s AND request_key IS NOT NULL AND created_at<=now()-interval '24 hours'""",
            (uid,),
        )
        prev = c.execute(
            "SELECT * FROM checks WHERE user_id=%s AND request_key=%s", (uid, key)
        ).fetchone()
        if prev:
            if prev["response_json"] is None or prev["request_digest"] != fingerprint:
                raise HTTPException(409)
            return JSONResponse(prev["response_json"], prev["http_code"])
        if (
            c.execute(
                "SELECT count(*) n FROM checks WHERE user_id=%s AND created_at>now()-interval '1 minute'",
                (uid,),
            ).fetchone()["n"]
            >= 30
        ):
            raise HTTPException(429)
        items, rejected, added = [], [], []
        groups = {}
        for idx, value in enumerate(body.domains):
            host = normalize(value)
            if not host:
                rejected.append({"index": idx, "code": "invalid_domain"})
                continue
            alias = c.execute(
                "SELECT canonical_domain FROM service_aliases a JOIN services s ON s.id=a.service_id WHERE host=%s",
                (host,),
            ).fetchone()
            groups.setdefault(alias["canonical_domain"] if alias else host, idx)
        for host in sorted(groups):
            s = c.execute(
                """INSERT INTO services(canonical_domain,display_name,coverage) VALUES(%s,%s,'exact_only')
                ON CONFLICT(canonical_domain) DO UPDATE SET canonical_domain=excluded.canonical_domain RETURNING id,coverage""",
                (host, host),
            ).fetchone()
            row = c.execute(
                """INSERT INTO watchlist(user_id,service_id) VALUES(%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
                (uid, s["id"]),
            ).fetchone()
            if row:
                added.append(row["id"])
                result = "added"
            else:
                row = c.execute(
                    "SELECT id FROM watchlist WHERE user_id=%s AND service_id=%s",
                    (uid, s["id"]),
                ).fetchone()
                result = "existing"
            items.append(
                {
                    "id": str(row["id"]),
                    "domain": host,
                    "result": result,
                    "coverage": s["coverage"],
                }
            )
        items.sort(key=lambda r: groups[r["domain"]])
        check = uuid4()
        status = "queued" if added else "done"
        code = 202 if added else 200 if items else 422
        reply = {
            "items": items,
            "rejected": rejected,
            "check_id": str(check) if added else None,
            "status": status,
        }
        c.execute(
            """INSERT INTO checks(id,user_id,request_key,request_digest,response_json,status,http_code)
        VALUES(%s,%s,%s,%s,%s,%s,%s)""",
            (check, uid, key, fingerprint, Jsonb(reply), status, code),
        )
        for wid in added:
            c.execute("INSERT INTO check_items VALUES(%s,%s)", (check, wid))
    if added:
        bg.add_task(reconcile)
        if SOURCE == "hibp":
            from .monitoring import classifier, review_pending
            bg.add_task(review_pending, classifier(), limit=2)
    return JSONResponse(reply, code)


@app.delete("/v1/watchlist/{id}", status_code=204)
def remove(id: UUID, uid=Depends(user)):
    with db() as c:
        lock(c, uid)
        row = c.execute(
            "DELETE FROM watchlist WHERE id=%s AND user_id=%s RETURNING service_id",
            (id, uid),
        ).fetchone()
        if not row:
            raise HTTPException(404)
        c.execute(
            """DELETE FROM services s WHERE id=%s AND coverage='exact_only' AND NOT EXISTS(SELECT FROM watchlist WHERE service_id=s.id)""",
            (row["service_id"],),
        )
    return Response(status_code=204)


@app.post("/v1/checks", status_code=202, response_model=CheckReceipt)
def scan(
    bg: BackgroundTasks,
    retry_failed: bool = False,
    watch_id: UUID | None = None,
    uid=Depends(user),
):
    from .monitoring import retry_reviews
    from .source import refresh

    retry_ids = []

    with db() as c:
        lock(c, uid)
        if c.execute(
            "SELECT id FROM checks WHERE user_id=%s AND manual AND created_at>now()-interval '30 seconds'",
            (uid,),
        ).fetchone():
            raise HTTPException(429)
        check_id = uuid4()
        c.execute(
            "INSERT INTO checks(id,user_id,manual) VALUES(%s,%s,true)", (check_id, uid)
        )
        n = c.execute(
            """INSERT INTO check_items SELECT %s,id FROM watchlist
            WHERE user_id=%s AND (%s::uuid IS NULL OR id=%s)""",
            (check_id, uid, watch_id, watch_id),
        ).rowcount
        if not n:
            raise HTTPException(404)
        if retry_failed:
            c.execute("SELECT pg_advisory_xact_lock(92175)")
            scheduled = c.execute(
                """UPDATE analysis_jobs SET state='obsolete' WHERE id IN (
              SELECT j.id FROM analysis_jobs j JOIN matches m ON m.id=j.match_id
              JOIN watchlist w ON w.service_id=m.service_id JOIN check_items ci ON ci.watch_id=w.id
              WHERE ci.check_id=%s AND j.state='failed' AND j.engine=%s AND j.error_code IS DISTINCT FROM 'input_too_large'
              ORDER BY j.queued_at LIMIT 3)""",
                (check_id, engine()),
            ).rowcount
            retry_ids = [
                row["id"]
                for row in c.execute(
                    """
                SELECT m.id FROM matches m JOIN incidents i ON i.id=m.incident_id AND m.revision=i.revision
                JOIN watchlist w ON w.service_id=m.service_id JOIN check_items ci ON ci.watch_id=w.id
                WHERE ci.check_id=%s AND m.method='candidate' AND m.review_error IS NOT NULL
                AND i.state='active' AND i.published_at>=w.created_at-interval '90 days'
                ORDER BY m.matched_at LIMIT %s""",
                    (check_id, 3 - scheduled),
                )
            ]
    bg.add_task(refresh)
    if retry_ids:
        bg.add_task(retry_reviews, retry_ids)
    return {"check_id": check_id, "watch_count": n}


@app.get("/v1/checks/{id}", response_model=Check)
def check(id: UUID, uid=Depends(user)):
    with db() as c:
        row = c.execute(
            """SELECT id,status FROM checks WHERE id=%s AND user_id=%s""", (id, uid)
        ).fetchone()
        if not row:
            raise HTTPException(404)
        counts = c.execute(
            """SELECT count(*) matched_count,
        count(*) FILTER(WHERE j.state IN ('processing','queued') OR j.state IS NULL) pending_reports,
        count(*) FILTER(WHERE j.state='held') held_reports, count(*) FILTER(WHERE j.state='failed' OR m.review_error IS NOT NULL) failed_reports
        FROM check_items ci JOIN watchlist w ON w.id=ci.watch_id
        JOIN matches m ON m.service_id=w.service_id AND m.decision='confirmed'
        JOIN incidents i ON i.id=m.incident_id AND i.revision=m.revision AND i.state='active'
        LEFT JOIN analysis_jobs j ON j.match_id=m.id AND j.engine=%s AND j.state<>'obsolete'
        WHERE ci.check_id=%s AND w.user_id=%s AND i.published_at>=w.created_at-interval '90 days' AND (i.published_at<=w.created_at OR EXISTS(SELECT FROM checks WHERE id=ci.check_id AND manual))""",
            (engine(), id, uid),
        ).fetchone()
        return row | counts | health(c)


@app.get("/v1/alerts", response_model=Inbox)
def inbox(
    detailed: bool = False, cursor: UUID | None = None, limit: int = Query(20, ge=1, le=100), uid=Depends(user)
):
    with db() as c:
        rows = c.execute(
            """SELECT a.id,a.status,a.created_at,a.watch_id,j.engine,j.report_json report,
        j.payload_json->'incident' incident,j.payload_json->'evidence' sources,j.payload_json->'service' service,
        j.payload_json->'demo' demo FROM alerts a JOIN watchlist w ON w.id=a.watch_id
        JOIN analysis_jobs j ON j.id=a.job_id WHERE w.user_id=%s AND j.state='completed' AND j.engine=%s
        AND (%s OR j.report_json->>'status'<>'partial')
        AND (%s::uuid IS NULL OR (a.created_at,a.id)<(SELECT b.created_at,b.id FROM alerts b JOIN watchlist v ON v.id=b.watch_id WHERE b.id=%s AND v.user_id=%s))
        ORDER BY a.created_at DESC,a.id DESC LIMIT %s""",
            (uid, engine(), detailed, cursor, cursor, uid, limit + 1),
        ).fetchall()
        for row in rows:
            row["sources"] = [
                {k: v for k,v in e.items() if k not in ("original_length", "origin_id")}
                for e in row["sources"]
            ]
            if row["report"]["status"] == "partial" and row["engine"].endswith("/claims-v12"):
                # Only publish the cited passages, retaining code-point offsets.
                refs = row["report"]["citations"]
                row["incident"]["data_classes"] = list(dict.fromkeys(
                    ref["field"].replace("_", " ") for ref in refs))
                for source in row["sources"]:
                    text = source["excerpt"]
                    visible = [" "] * len(text)
                    for ref in refs:
                        if ref["source_id"] == source["id"]:
                            start, end = ref["start"], ref["end"]
                            visible[start:end] = text[start:end]
                    source["excerpt"] = "".join(visible)
            if not detailed and row["report"]["schema_version"] == "2.0":
                row["report"] = {k:v for k,v in row["report"].items() if k in Report.model_fields}
                row["report"]["schema_version"] = "1.0"
                row["sources"] = [s for s in row["sources"] if s["source"] != "vendor"]
                allowed = {s["id"] for s in row["sources"]}
                for claim in row["report"]["claims"]:
                    claim["evidence_ids"] = [i for i in claim["evidence_ids"] if i in allowed]
        return {
            "items": rows[:limit],
            "next_cursor": rows[limit - 1]["id"] if len(rows) > limit else None,
        }


@app.patch("/v1/alerts/{id}", response_model=FeedbackResult)
def feedback(id: UUID, body: Feedback, uid=Depends(user)):
    with db() as c:
        row = c.execute(
            """UPDATE alerts a SET status=%s FROM watchlist w,analysis_jobs j WHERE w.id=a.watch_id AND a.id=%s AND w.user_id=%s AND j.id=a.job_id AND j.state='completed' AND j.engine=%s RETURNING a.id,a.status""",
            (body.status, id, uid, engine()),
        ).fetchone()
        if not row:
            raise HTTPException(404)
        return row


@app.post(
    "/internal/v1/analysis-results",
    dependencies=[Depends(service)],
    response_model=Receipt,
)
def callback(report: ReportV2 | Report | Failure):
    if isinstance(report, Failure):
        if not failure(report.job_id, report.error_code, acknowledge_duplicate=True):
            raise HTTPException(409)
        return {"job_id": report.job_id, "accepted": True}
    code = receive(report)
    if code != 200:
        raise HTTPException(code)
    return {"job_id": report.job_id, "accepted": True}


if MODE == "accounts":
    @app.get("/internal/v1/ready", dependencies=[Depends(service)], include_in_schema=False)
    def ready():
        return {"engine": engine()}


if LOCAL and MODE != "accounts":
    from fastapi.responses import FileResponse

    from .contracts import Job
    from .db import ROOT
    from .mock_c import simulate

    @app.get("/v1/demo/decisions", include_in_schema=False)
    def decisions(uid=Depends(user)):
        with db() as c:
            return c.execute("""SELECT i.title,m.method,m.decision,m.reason_code FROM matches m
            JOIN incidents i ON i.id=m.incident_id AND i.revision=m.revision
            JOIN services s ON s.id=m.service_id
            WHERE i.source='demo_fixture' AND i.external_id IN ('NotesDemo','ParentDemo')
            AND i.state='active' AND s.canonical_domain='notes.example' ORDER BY i.title""").fetchall()

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def demo_page():
        return FileResponse(
            ROOT / "extension/index.html", headers={"Cache-Control": "no-store"}
        )

    @app.get("/page.js", include_in_schema=False)
    def demo_script():
        return FileResponse(
            ROOT / "extension/page.js",
            media_type="text/javascript",
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/internal/v1/analysis-jobs", dependencies=[Depends(service)])
    def mock_endpoint(job: Job) -> Report:
        if engine() != "mock/v2":
            raise HTTPException(403)
        return simulate(job)
