"""Exercise the account auth boundary against forge_test with ephemeral signing keys."""
import time
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from forge import auth
from forge.api import app
from forge.db import MODE, db, migrate


@pytest.fixture
def accounts(monkeypatch):
    assert MODE == "test"
    migrate(reset=True)
    private = ec.generate_private_key(ec.SECP256R1())
    url = "https://project.example"
    monkeypatch.setenv("SUPABASE_URL", url)
    monkeypatch.setattr(auth, "MODE", "accounts")
    monkeypatch.setattr(auth, "keys", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=private.public_key())))

    def headers(uid, **changes):
        claims = dict(sub=str(uid), role="authenticated", aud="authenticated",
                      iss=url + "/auth/v1", exp=int(time.time()) + 300)
        encoded = jwt.encode(claims | changes, private, algorithm="ES256")
        return {"Authorization": "Bearer " + encoded}

    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 40001)) as client:
        yield client, headers


def test_accounts_reject_invalid_identities_before_provisioning(accounts):
    client, headers = accounts
    uid = uuid4()
    for invalid in [{}, {"Authorization": "Bearer demo-a"}, headers(uid, role="service_role"),
                    headers(uid, is_anonymous=True), headers(uid, exp=0),
                    headers(uid, iss="https://other.example/auth/v1"), headers(uid, aud="other")]:
        assert client.get("/v1/watchlist", headers=invalid).status_code == 401
    with db() as c:
        assert not c.execute("SELECT id FROM auth.users WHERE id=%s", (uid,)).fetchone()


def test_verified_accounts_have_separate_watchlists(accounts):
    client, headers = accounts
    a, b = headers(uuid4()), headers(uuid4())
    batch = client.post("/v1/watchlist/batch", headers={**a, "Idempotency-Key": str(uuid4())},
                        json={"domains": ["notes.example"], "origin": "manual"})
    assert batch.status_code == 202
    item = client.get("/v1/watchlist", headers=a).json()["items"][0]
    assert item["domain"] == "notes.example"
    assert client.get("/v1/watchlist", headers=b).json()["items"] == []
    path = "/v1/watchlist/" + item["id"]
    assert client.delete(path, headers=b).status_code == 404
    assert client.delete(path, headers=a).status_code == 204


def test_account_migration_binds_issuer_without_demo_seed(monkeypatch):
    from contextlib import nullcontext
    from forge import db as store

    assert MODE == "test"
    with db() as c, c.transaction(force_rollback=True):
        assert c.info.dbname == "forge_test"
        c.execute("DROP SCHEMA IF EXISTS forge CASCADE")
        c.execute("DROP SCHEMA IF EXISTS auth CASCADE")
        monkeypatch.setattr(store, "db", lambda: nullcontext(c))
        monkeypatch.setattr(store, "MODE", "accounts")
        monkeypatch.setenv("SUPABASE_URL", "https://first.example")
        migrate()
        migrate()
        assert c.execute("SELECT count(*) AS n FROM auth.users").fetchone()["n"] == 0
        assert c.execute("SELECT count(*) AS n FROM incidents").fetchone()["n"] == 0
        monkeypatch.setenv("SUPABASE_URL", "https://second.example")
        with pytest.raises(RuntimeError, match="another Supabase project"):
            migrate()
        with pytest.raises(RuntimeError, match="reset"):
            migrate(reset=True)


def test_public_config_rejects_secrets_and_foreign_hosts(monkeypatch, tmp_path):
    from forge.db import ROOT

    monkeypatch.syspath_prepend(str(ROOT.parent))
    import account_setup
    from account_setup import project_url, settings

    ref = "abcdefghijklmnopqrst"
    dashboard = f"https://supabase.com/dashboard/project/{ref}/settings/api-keys"
    url = f"https://{ref}.supabase.co"
    assert project_url(dashboard) == url
    config = settings(url, "sb_publishable_" + "a" * 24)
    assert config["VITE_SUPABASE_URL"] == url
    monkeypatch.setattr(account_setup, "CONFIG", tmp_path / ".env.accounts.local")
    account_setup.save(config)
    values = account_setup.CONFIG.read_text().splitlines()
    assert dict(line.split("=", 1) for line in values) == config
    for invalid in [url + ".other.example", url + "/auth/v1", "http://127.0.0.1", url + "@example.org"]:
        with pytest.raises(SystemExit):
            project_url(invalid)
    for invalid in ["sb_secret_" + "a" * 24, "service_role", "sb_publishable_REPLACE_ME"]:
        with pytest.raises(SystemExit):
            settings(url, invalid)
