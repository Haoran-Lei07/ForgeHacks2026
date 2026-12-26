"""Scheduled checks and dependency status. No provider calls in health probes."""

import logging
import os
from threading import Thread

from . import advisories
import time

import httpx

from .auth import service_secret
from .db import db
from .jobs import dispatch, engine, reconcile, target
from .source import sync

logger = logging.getLogger(__name__)


def beat(name, error=None):
    with db() as c:
        c.execute(
            """INSERT INTO worker_state(name,error_code) VALUES(%s,%s)
        ON CONFLICT(name) DO UPDATE SET beat=clock_timestamp(), error_code=excluded.error_code""",
            (name, error),
        )


def probe():
    url = target()
    if not url:
        return "mock"
    try:
        res = httpx.get(
            url.rsplit("/", 1)[0] + "/health",
            headers={"Authorization": "Bearer " + service_secret()},
            timeout=3,
            follow_redirects=False,
            trust_env=False,
        )
        if res.status_code == 200 and res.json().get("engine") == engine():
            return "connected"
        return "configuration_error"
    except (httpx.HTTPError, ValueError, AttributeError):
        return "unavailable"


def run(stop, initial_sync=True):
    from .mail import deliver

    due = 0 if initial_sync else time.monotonic() + 3600
    maintenance = 0
    feed_due = 0
    feed = None
    while not stop.is_set():
        try:
            now = time.monotonic()
            if now >= feed_due and os.getenv("FORGE_ADVISORIES") == "1":
                feed_due = now + 3600
                if feed is None or not feed.is_alive():
                    feed = Thread(target=advisories.refresh, daemon=True)
                    feed.start()
            if now >= due:
                due = now + 3600
                sync()
            if now >= maintenance:
                maintenance = now + 30
                beat("risk", probe())
                reconcile()
            dispatch(limit=3)
            beat("scheduler")
            deliver()
        except Exception as exc:  # noqa: BLE001 - isolate scheduler ticks
            # A failed tick must not permanently stop monitoring or expose input.
            logger.error("Worker tick failed (%s)", type(exc).__name__)
            try:
                beat("scheduler", "tick_failed")
            except Exception:  # noqa: BLE001 - the status store itself can be down
                logger.error("Unable to record worker status")
            stop.wait(5)
        stop.wait(2)
