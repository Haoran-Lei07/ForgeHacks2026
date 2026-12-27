"""Run one worker. Public HIBP evidence requires a separate, explicit live deployment."""
from contextlib import asynccontextmanager, closing
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
from threading import Event, Thread

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from jsonschema.exceptions import ValidationError
from bridge import inputs, assess
from shared.notice_guard import engine_version
from ai.notice_review import trusted_notice
from urllib.error import URLError
from urllib.parse import urlsplit
from ai.model import ProviderError, count_requests, verified_models

ACCOUNTS = os.getenv("RISK_MODE") == "accounts"
PUBLIC = ACCOUNTS or os.getenv("RISK_MODE") == "public"
LIVE = os.getenv("RISK_MODE", "demo") in ("live", "public", "accounts")
POLICY = os.getenv("RISK_POLICY", "v12")
ENGINE_VERSION = engine_version(POLICY)
MODE = "accounts" if ACCOUNTS else "public" if PUBLIC else ("live" if LIVE else "demo")
DB = Path(__file__).with_name(f"agent-{MODE}-{ENGINE_VERSION}.sqlite")
AUTH = 'Bearer ' + os.getenv('C_TOKEN','' if LIVE else 'demo-c')
CALLBACK = os.getenv("C_CALLBACK","") if LIVE and not PUBLIC else f'http://127.0.0.1:{8011 if ACCOUNTS else 8000}/internal/v1/analysis-results'


def allowed(job, live):
    if live:
        return (not job["demo"] and job["evidence"][0]["source"]=="hibp"
                and all(trusted_notice(job,e) for e in job["evidence"]))
    return (job["demo"] and job["service"]["domain"]=="notes.example"
        and len(job["evidence"])==1 and job["evidence"][0]["source"]=="demo_fixture"
        and job["evidence"][0]["excerpt"]=="Some Notes Example support requests exposed email addresses.")


def error_code(exc):
    if isinstance(exc, ProviderError):
        if exc.status in (401,403,404):
            return 'configuration_error'
        if exc.status in (408,429) or exc.status>=500:
            return 'provider_busy'
    if isinstance(exc,(TimeoutError,URLError,ConnectionError)):
        return 'provider_busy'
    return 'model_error'


def initialize():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, fingerprint TEXT, payload TEXT, report TEXT, reason TEXT)''')
        db.execute("CREATE TABLE IF NOT EXISTS budget(day TEXT PRIMARY KEY, used INTEGER NOT NULL)")
        # Interrupted inference is ambiguous. Never bill twice on a restart.
        for key, raw in db.execute("SELECT id,payload FROM jobs WHERE reason='running'").fetchall():
            db.execute("UPDATE jobs SET report=?,reason='interrupted',payload=NULL WHERE id=?",
                       (json.dumps(dict(job_id=key,error_code="interrupted")),key))


def reserve(db):
    """Persist a per-day job ceiling across restarts. A retry consumes a new slot."""
    maximum=int(os.getenv("RISK_DAILY_JOBS","25"))
    return db.execute("""INSERT INTO budget VALUES(date('now'),1)
        ON CONFLICT(day) DO UPDATE SET used=used+1 WHERE used<?""",(maximum,)).rowcount==1


def process():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT id,payload FROM jobs WHERE reason='queued' ORDER BY rowid LIMIT 1").fetchone()
        if not row:
            return False
        key, raw = row
        eligible=reserve(db)
        db.execute("UPDATE jobs SET reason='running' WHERE id=?", (key,))
    job = json.loads(raw)
    diagnostics = {}
    try:
        if not eligible:
            reason = "daily_limit"
            report = dict(job_id=key,error_code=reason)
        else:
            with count_requests() as calls, verified_models() as models:
                try:
                    report, reason = assess(job, diagnostics=diagnostics, policy=POLICY)
                finally:
                    if job.get("schema_version") == "2.0":
                        diagnostics.update(policy=ENGINE_VERSION, engine=ENGINE_VERSION, model_calls=sum(calls.values()),
                                           requests=calls, snapshots=sorted(set(models)))
    except Exception as exc:
        reason = error_code(exc)
        report = dict(job_id=key,error_code=reason)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('UPDATE jobs SET report=?,reason=?,payload=NULL WHERE id=?',
                   (json.dumps(report),reason,key))
    detail = json.dumps(diagnostics, separators=(',', ':')) if diagnostics else ''
    print('Agent C:', key, reason, detail, flush=True)
    # Persist before delivery. Never repeat inference to recover a lost receipt.
    for attempt in range(2):
        try:
            with httpx.Client(trust_env=False, timeout=5, follow_redirects=False) as client:
                response = client.post(CALLBACK, json=report, headers={'Authorization': AUTH})
                if response.status_code in (400, 401, 403, 404, 409, 413, 422):
                    print('Callback rejected', response.status_code, flush=True)
                    break
                response.raise_for_status()
                receipt = response.json()
                if (isinstance(receipt, dict) and receipt.get('job_id') == key
                        and receipt.get('accepted') is True):
                    return True
        except (httpx.HTTPError, ValueError):
            pass
    print('Callback unconfirmed. Cached result available on redelivery.', flush=True)
    return True


def work(stop):
    while not stop.is_set():
        try:
            if not process():
                stop.wait(0.25)
        except sqlite3.Error:
            print("Risk Agent queue unavailable. Retrying.",flush=True)
            stop.wait(5)


@asynccontextmanager
async def lifespan(app):
    if os.getenv("RISK_MODE","demo") not in ("demo","live", "public", "accounts") or os.getenv("RISK_API","chat") not in ("responses","chat"):
        raise RuntimeError("Invalid risk configuration")
    if int(os.getenv("RISK_DAILY_JOBS","25"))<1:
        raise RuntimeError("Set a positive daily job limit")
    if PUBLIC and (len(AUTH)<39 or not os.getenv("RISK_AGENT_API_KEY")):
        raise RuntimeError("Public replay requires a private service token and a Risk Agent key")
    if LIVE and not PUBLIC:
        url=urlsplit(CALLBACK)
        if not os.getenv("RISK_AGENT_API_KEY") or len(AUTH)<39 or url.scheme!="https" or not url.hostname or url.username or url.path!="/internal/v1/analysis-results" or url.query or url.fragment:
            raise RuntimeError("Set a private C_TOKEN and HTTPS C_CALLBACK")
    if not (os.getenv('RISK_AGENT_API_KEY') or os.getenv('OPENAI_API_KEY','')).strip():
        raise RuntimeError('Set OPENAI_API_KEY for the live demo')
    initialize()
    stop = Event()
    thread = Thread(target=work,args=(stop,),daemon=True)
    app.state.worker=thread
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(1)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def engine():
    return ("live" if LIVE else "demo") + f"/gpt-5.4-mini/{ENGINE_VERSION}"


@app.get('/internal/v1/health')
def health(authorization:str=Header('')):
    if not secrets.compare_digest(authorization.encode(),AUTH.encode()):
        raise HTTPException(401)
    if not app.state.worker.is_alive():
        raise HTTPException(503)
    return {"engine": engine()}


@app.post('/internal/v1/analysis-jobs')
async def receive(request: Request, authorization: str = Header(''), idempotency_key: str = Header('')):
    if not secrets.compare_digest(authorization.encode(), AUTH.encode()):
        raise HTTPException(401)
    expected_engine = request.headers.get("X-Risk-Engine")
    if expected_engine is not None and expected_engine != engine():
        raise HTTPException(409)
    body = await request.body()
    if len(body)>65536:
        raise HTTPException(413)
    try:
        job = json.loads(body)
        inputs(job)
    except (ValueError, ValidationError, RecursionError):
        raise HTTPException(422) from None
    if LIVE and POLICY == "v12" and job["schema_version"] != "2.0":
        raise HTTPException(422)
    if not allowed(job,LIVE):
        raise HTTPException(403)
    key = job['job_id']
    if idempotency_key != key:
        raise HTTPException(409)
    raw = json.dumps(job, sort_keys=True)
    fingerprint = hashlib.sha256(raw.encode()).hexdigest()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('INSERT OR IGNORE INTO jobs VALUES (?,?,?,NULL,?)',(key,fingerprint,raw,'queued'))
        saved, report = db.execute('SELECT fingerprint,report FROM jobs WHERE id=?',(key,)).fetchone()
        if saved != fingerprint:
            raise HTTPException(409)
        if report:
            return json.loads(report)
    return JSONResponse({'job_id':key},202)


if __name__ == '__main__':
    import uvicorn
    from ai.model import prompt_for_key
    if not os.getenv('RISK_AGENT_API_KEY'):
        prompt_for_key()
    uvicorn.run(app, host='127.0.0.1',port=8111 if ACCOUNTS else 8100,proxy_headers=False,access_log=False)
