import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from forge import advisories, jobs, source
from forge.api import app
from forge.contracts import JobV2, ReportV2
from forge.db import MODE, ROOT, db, migrate
from scripts import attach_notice

client = TestClient(app, base_url="http://127.0.0.1")
auth = {"Authorization": "Bearer demo-a"}


def sql(q, params=()):
    with db() as c:
        result = c.execute(q, params)
        return result.fetchall() if result.description else []


@pytest.fixture
def job(monkeypatch):
    assert MODE == "test"
    monkeypatch.setenv("FORGE_ENGINE", "demo")
    migrate(reset=True)
    assert source.sync()
    r = client.post("/v1/watchlist/batch", headers={**auth, "Idempotency-Key":str(uuid4())},
                    json={"domains":["notes.example"],"origin":"manual"})
    assert r.status_code == 202
    jobs.reconcile()
    return sql("SELECT payload_json FROM analysis_jobs")[0]["payload_json"]


def test_contract_and_clipping(job):
    JobV2.model_validate(job)
    for model, name in [(JobV2,"job"), (ReportV2,"report")]:
        path = ROOT/"handoff"/"v2"/(name+".schema.json")
        assert json.loads(path.read_bytes()) == model.model_json_schema()
        assert path.read_bytes() == (ROOT.parent/"risk-agent"/"v2"/path.name).read_bytes()
    record = source.fixtures()[0]
    for suffix in ["", "a", "b"]:
        record.update(Description="x"*1500+suffix)
        assert source.sync(lambda:[record])
    assert sql("SELECT revision FROM incidents WHERE external_id='NotesDemo'")[0]["revision"] == 4
    assert sql("SELECT original_length FROM evidence WHERE original_length>=1500 ORDER BY original_length") == [
        {"original_length":n} for n in [1500,1501,1501]]


def test_limited_report_is_detailed_only_and_requires_citations(job):
    evidence = job["evidence"][0]
    end = evidence["excerpt"].index(".") + 1
    report = ReportV2(
        schema_version="2.0", job_id=job["job_id"], revision=job["incident"]["revision"],
        personal_exposure="unknown", status="partial", confidence="limited", severity="medium",
        review_reason=None, notification_title="Partially verified service notice",
        scope_notes=["Only the confirmed findings are shown."],
        claims=[dict(text="Email addresses were exposed.", evidence_ids=[evidence["id"]])],
        actions=["Verify messages."],
        plan=[dict(id="verify_messages", priority="monitor", title="Verify messages",
                   reason="Email addresses were exposed.", steps=["Check the sender independently."],
                   done_when="Sender verified.", remaining_risk="Further phishing messages.")],
        citations=[dict(offset_unit="unicode_code_point", claim_index=0, field="email_addresses",
                        source_id=evidence["id"], passage=1, start=0, end=end, form="none", verdict="exposed")],
    )
    with pytest.raises(ValueError):
        ReportV2.model_validate({**report.model_dump(), "scope_notes": []})
    jobs.claim()
    broken = report.model_copy(deep=True)
    broken.citations[0].end += 1
    assert jobs.receive(broken) == 422
    assert jobs.receive(report) == jobs.receive(report) == 200
    assert client.get("/v1/alerts", headers=auth).json()["items"] == []
    items = client.get("/v1/alerts?detailed=true", headers=auth).json()["items"]
    assert len(items) == 1 and items[0]["report"]["status"] == "partial"
    assert client.get("/v1/watchlist", headers=auth).json()["monitoring"]["decisions"][0]["state"] == "partial"


def test_missing_evidence_stays_local(job):
    sql("DELETE FROM analysis_jobs")
    sql("UPDATE matches SET evidence_ids=array_append(evidence_ids,gen_random_uuid()) WHERE decision='confirmed'")
    jobs.reconcile()
    assert not jobs.claim()
    assert sql("SELECT 1 FROM matches WHERE review_error='incomplete_evidence'")


def test_oversize_rejected_locally(job,monkeypatch):
    job["incident"]["title"] = "🍁"*17000
    sql("UPDATE analysis_jobs SET payload_json=%s",(Jsonb(job),))
    monkeypatch.setattr(jobs.httpx,"post",lambda *a,**k:pytest.fail("Oversized job left backend"))
    assert jobs.dispatch() == 1
    assert sql("SELECT state,error_code FROM analysis_jobs") == [{"state":"failed","error_code":"input_too_large"}]


def test_long_running_receipt(job,monkeypatch):
    reply = SimpleNamespace(status_code=202,json=lambda:dict(job_id=job["job_id"]))
    monkeypatch.setattr(jobs.httpx,"post",lambda *a,**k:reply)
    for _ in range(5):
        assert jobs.dispatch() == 1
        sql("UPDATE analysis_jobs SET lease_until=now()-interval '1 second'")
    assert sql("SELECT state FROM analysis_jobs")[0]["state"] == "processing"
    sql("UPDATE analysis_jobs SET accepted_at=now()-interval '61 minutes'")
    assert not jobs.claim()
    assert sql("SELECT state FROM analysis_jobs")[0]["state"] == "failed"


def test_failure_receipt_replay(job):
    jobs.claim()
    assert jobs.failure(job["job_id"],"provider_busy",acknowledge_duplicate=True)
    assert jobs.failure(job["job_id"],"provider_busy",acknowledge_duplicate=True)
    assert not jobs.failure(job["job_id"],"model_error",acknowledge_duplicate=True)
    assert len(sql("SELECT * FROM analysis_jobs WHERE state='queued'")) == 1


def test_supplement_replaces_revision(job,monkeypatch):
    monkeypatch.setattr(attach_notice,"SOURCE","hibp")
    sql("UPDATE incidents SET source='hibp' WHERE external_id='NotesDemo'")
    sql("UPDATE evidence SET source='hibp' WHERE external_id='NotesDemo'")
    text = "The incident exposed email addresses."
    with pytest.raises(ValueError):
        attach_notice.attach("NotesDemo",1,"https://elsewhere.example/post",text,apply=True)
    attach_notice.attach("NotesDemo",1,"https://notes.example/post",text,apply=True)
    updated = jobs.claim()["payload_json"]
    assert updated["incident"]["revision"] == 2
    assert [e["source"] for e in updated["evidence"]] == ["hibp","vendor"]
    assert [e["id"] for e in updated["evidence"]] == updated["match"]["evidence_ids"]
    with pytest.raises(ValueError):
        attach_notice.attach("NotesDemo",1,"https://notes.example/post",text,apply=True)


def test_advisory_outage_keeps_prior_data(job, monkeypatch):
    monkeypatch.setenv("FORGE_ADVISORIES","1")
    monkeypatch.setattr(advisories,"read",lambda *a,**k:'<a href="/en-US/security/advisories/mfsa2026-99/">notice</a>')
    advisories.refresh()
    monkeypatch.setattr(advisories,"read",lambda *a,**k:"")
    advisories.refresh()
    with db() as c:
        feeds = advisories.summary(c)
    assert len(feeds)==3 and all(x["state"]=="failed" for x in feeds)
    assert next(x for x in feeds if x["source"]=="Mozilla")["success_at"]
    assert not sql("SELECT 1 FROM alerts")


def test_unicode_citation_boundaries():
    ref = SimpleNamespace(source_id="s",passage=2,start=3,end=10)
    report = SimpleNamespace(citations=[ref],claims=[SimpleNamespace(evidence_ids=["s"])])
    evidence=[dict(id="s",source="hibp",excerpt="🍁. Notice.")]
    assert jobs.valid_citations(report,evidence)
    ref.start=4
    assert not jobs.valid_citations(report,evidence)
