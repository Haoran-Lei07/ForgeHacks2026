"""Use the backend's disposable test DB. Never call the model."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from forge.contracts import ReportV2
from forge.db import MODE, db, migrate
from forge.jobs import claim, receive, reconcile
from forge.source import sync
from scripts.reanalyze_held import reanalyze


@pytest.fixture
def held(monkeypatch):
    assert MODE == "test"
    monkeypatch.setenv("FORGE_ENGINE", "demo")
    migrate(reset=True)
    with db() as c:
        c.execute(
            """INSERT INTO watchlist(user_id,service_id)
               SELECT u.id,s.id FROM auth.users u CROSS JOIN services s
               WHERE s.canonical_domain='notes.example' LIMIT 1"""
        )
    assert sync()
    job = claim()
    report = ReportV2(
        schema_version="2.0", review_reason="catalog_review", citations=[], scope_notes=[], plan=[],
        job_id=job["id"],
        revision=1,
        status="unclear",
        personal_exposure="unknown",
        severity="unknown",
        confidence="limited",
        claims=[],
        actions=[],
        notification_title="Pending",
    )
    assert receive(report) == 200
    return job, report


def test_preview_and_replay_preserve_old_result(held):
    job, report = held
    assert reanalyze(job["id"]) is None
    assert claim() is None
    new_id = reanalyze(job["id"], apply=True)
    assert new_id != job["id"]
    reconcile()
    fresh = claim()
    assert fresh["id"] == new_id
    assert fresh["payload_json"] == dict(job["payload_json"], job_id=str(new_id))
    assert receive(report) == 409
    with db() as c:
        old = c.execute("SELECT * FROM analysis_jobs WHERE id=%s", (job["id"],)).fetchone()
        assert old["state"] == "obsolete"
        assert old["report_json"] == report.model_dump(mode="json")
        assert (
            c.execute(
                "SELECT FROM audit_log WHERE job_id=%s AND reason=%s",
                (job["id"], f"manual_reanalysis:{new_id}"),
            ).fetchone()
            is not None
        )
        assert not c.execute("SELECT * FROM alerts").fetchall()


def test_concurrent_retries_queue_only_one_job(held):
    job, _ = held

    def attempt(_):
        try:
            return reanalyze(job["id"], apply=True)
        except ValueError:
            return None

    with ThreadPoolExecutor(2) as pool:
        assert sum(bool(key) for key in pool.map(attempt, range(2))) == 1
    assert claim() and not claim()


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE incidents SET revision=revision+1",
        "DELETE FROM watchlist",
        "UPDATE analysis_jobs SET state='completed'",
        "UPDATE analysis_jobs SET engine='older'",
        'UPDATE analysis_jobs SET report_json=\'{"status":"rejected"}\'::jsonb',
        "UPDATE analysis_jobs SET state='failed'",
        "UPDATE incidents SET published_at=now()-interval '91 days'",
        "UPDATE evidence SET excerpt='Changed'",
    ],
)
def test_ineligible_job_stays_untouched(held, change):
    job, _ = held
    with db() as c:
        c.execute(change)
    for key in (job["id"], uuid4()):
        with pytest.raises(ValueError):
            reanalyze(key, apply=True)
    with db() as c:
        assert not c.execute("SELECT * FROM analysis_jobs WHERE state='queued'").fetchall()
