"""Loopback-only synthetic demo. Run exactly one worker."""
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
from bridge import inputs, assess, hold

DB = Path(__file__).with_name('agent.sqlite')
AUTH = 'Bearer demo-c'  # public demo sentinel from the backend
CALLBACK = 'http://127.0.0.1:8000/internal/v1/analysis-results'


def initialize():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, fingerprint TEXT, payload TEXT, report TEXT, reason TEXT)''')
        # Interrupted inference is ambiguous. Never bill twice on a restart.
        for key, raw in db.execute("SELECT id,payload FROM jobs WHERE reason='running'").fetchall():
            db.execute("UPDATE jobs SET report=?,reason='interrupted',payload=NULL WHERE id=?",
                       (json.dumps(hold(json.loads(raw))),key))


def process():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT id,payload FROM jobs WHERE reason='queued' ORDER BY rowid LIMIT 1").fetchone()
        if not row:
            return False
        key, raw = row
        db.execute("UPDATE jobs SET reason='running' WHERE id=?", (key,))
    job = json.loads(raw)
    try:
        report, reason = assess(job)
    except Exception as exc:
        reason = 'failure_'+type(exc).__name__
        report = hold(job)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('UPDATE jobs SET report=?,reason=?,payload=NULL WHERE id=?',
                   (json.dumps(report),reason,key))
    print('Agent C:', key, reason, flush=True)
    # The backend retries with the same key if the callback is lost.
    try:
        with httpx.Client(trust_env=False, timeout=5, follow_redirects=False) as client:
            client.post(CALLBACK, json=report, headers={'Authorization':AUTH}).raise_for_status()
    except httpx.HTTPError:
        print('Callback failed. Cached report available on redelivery.',flush=True)
    return True


def work(stop):
    while not stop.is_set():
        if not process():
            stop.wait(0.25)


@asynccontextmanager
async def lifespan(app):
    if not os.getenv('OPENAI_API_KEY','').strip():
        raise RuntimeError('Set OPENAI_API_KEY for the live demo')
    initialize()
    stop = Event()
    thread = Thread(target=work,args=(stop,),daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(1)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.post('/internal/v1/analysis-jobs')
async def receive(request: Request, authorization: str = Header(''), idempotency_key: str = Header('')):
    if not secrets.compare_digest(authorization.encode(), AUTH.encode()):
        raise HTTPException(401)
    body = await request.body()
    if len(body)>65536:
        raise HTTPException(413)
    try:
        job = json.loads(body)
        inputs(job)
    except (ValueError, ValidationError, RecursionError):
        raise HTTPException(422) from None
    if not job['demo'] or any(e['source']!='demo_fixture' for e in job['evidence']):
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
    prompt_for_key()
    uvicorn.run(app, host='127.0.0.1',port=8100,proxy_headers=False,access_log=False)
