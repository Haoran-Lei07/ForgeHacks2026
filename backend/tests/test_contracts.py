import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from forge import auth
from forge.api import app
from forge.contracts import BatchResult, Job, Report
from forge.db import ROOT
from scripts.validate_report import validate


def test_contract():
    assert app.openapi() == json.loads(
        (ROOT / "openapi.json").read_text(encoding="utf8")
    )
    for model, name in [
        (Job, "job"),
        (Report, "report"),
        (BatchResult, "batch-response"),
    ]:
        model.model_validate_json((ROOT / "fixtures" / f"{name}.json").read_bytes())
        if model in (Job, Report):
            assert model.model_json_schema() == json.loads(
                (ROOT / "handoff" / f"{name}.schema.json").read_bytes()
            )


def test_report_checker():
    job = Job.model_validate_json((ROOT / "fixtures/job.json").read_bytes())
    report = Report.model_validate_json((ROOT / "fixtures/report.json").read_bytes())
    validate(job, report)
    with pytest.raises(ValueError):
        validate(job, report.model_copy(update={"revision": report.revision + 1}))
    report.claims[0].evidence_ids = [job.job_id]
    with pytest.raises(ValueError):
        validate(job, report)


def test_signed_access_token(monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "LOCAL", False)
    monkeypatch.setenv("SUPABASE_URL", "https://example.org")
    monkeypatch.setattr(
        auth,
        "keys",
        lambda _: SimpleNamespace(
            get_signing_key_from_jwt=lambda t: SimpleNamespace(key=private.public_key())
        ),
    )
    good = {
        "sub": str(auth.USERS["demo-a"]),
        "iss": "https://example.org/auth/v1",
        "aud": "authenticated",
        "exp": int(time.time()) + 300,
    }

    def sign(payload, key=private):
        return jwt.encode(payload, key, algorithm="ES256")

    assert auth.user(sign(good)) == auth.USERS["demo-a"]
    for token in [
        "demo-a",
        sign(good, ec.generate_private_key(ec.SECP256R1())),
        *(
            sign(good | bad)
            for bad in [
                {"iss": "other"},
                {"exp": 0},
                {"sub": "not-a-uuid"},
                {"aud": "wrong"},
            ]
        ),
    ]:
        with pytest.raises(HTTPException) as error:
            auth.user(token)
        assert error.value.status_code == 401
