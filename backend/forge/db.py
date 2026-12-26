import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
MODE = os.getenv("FORGE_MODE", "demo")
if MODE not in ("demo", "test", "production", "public", "accounts"):
    raise RuntimeError("Invalid FORGE_MODE")
LOCAL = MODE != "production"
if MODE in ("demo", "public", "accounts") and os.getenv("DATABASE_URL"):
    raise RuntimeError("Unset DATABASE_URL before starting local mode")
SOURCE = "demo_fixture" if MODE in ("demo","test") else "hibp"


def dsn():
    if not LOCAL:
        url = os.environ["DATABASE_URL"]
        if conninfo_to_dict(url).get("sslmode") != "verify-full":
            raise RuntimeError("Require verified TLS")
        return url
    url = os.getenv("FORGE_LOCAL_DSN")
    if not url:
        password = (ROOT / ".local/password").read_text().strip()
        url = f"postgresql://postgres:{password}@127.0.0.1:{int(os.getenv('FORGE_PG_PORT', '55439'))}/forge_{MODE}"
    info = conninfo_to_dict(url)
    if (
        info.get("host") != "127.0.0.1"
        or info.get("dbname") != "forge_" + MODE
        or info.get("hostaddr", "127.0.0.1") != "127.0.0.1"
        or "service" in info
    ):
        raise RuntimeError("Local mode requires dedicated loopback database")
    return url


@contextmanager
def db():
    with psycopg.connect(
        dsn(), row_factory=dict_row, connect_timeout=5, prepare_threshold=None
    ) as c:
        c.execute("SET LOCAL search_path=forge,pg_catalog")
        c.execute("SET LOCAL TIME ZONE 'UTC'")
        if LOCAL and c.info.dbname != "forge_" + MODE:
            raise RuntimeError("Wrong local database")
        yield c


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode()
    ).hexdigest()


def migrate(reset=False):
    if not LOCAL:
        raise RuntimeError("Apply reviewed SQL separately in production")
    with db() as c:
        if MODE == "accounts":
            if reset:
                raise RuntimeError("Refusing to reset account data")
            # Bind this private store to one issuer even if project settings change.
            issuer = os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1"
            c.execute((ROOT / "migrations/accounts.sql").read_text(encoding="utf8"))
            c.execute("INSERT INTO auth.project(issuer) VALUES (%s) ON CONFLICT DO NOTHING", (issuer,))
            if c.execute("SELECT issuer FROM auth.project").fetchone()["issuer"] != issuer:
                raise RuntimeError("This database belongs to another Supabase project")
        if reset:
            c.execute("DROP SCHEMA IF EXISTS forge CASCADE")
        if not c.execute("SELECT to_regclass('forge.services') AS t").fetchone()["t"]:
            files = {"accounts": ["001"], "public": ["demo", "001"]}
            for file in files.get(MODE, ["demo", "001", "seed"]):
                c.execute(
                    (ROOT / "migrations" / f"{file}.sql").read_text(encoding="utf8")
                )
        for file in ("002", "003", "004", "005"):
            c.execute((ROOT / f"migrations/{file}.sql").read_text(encoding="utf8"))


def health(c):
    return c.execute(
        """WITH runs AS (
    SELECT max(finished_at) FILTER (WHERE status IN ('ok','partial')) last_success_at,
    (array_agg(status ORDER BY started_at DESC))[1] latest FROM source_runs WHERE source=%s)
    SELECT last_success_at,CASE WHEN last_success_at IS NULL THEN 'unavailable'
    WHEN last_success_at < now()-interval '2 hours' THEN 'stale'
    WHEN latest IN ('failed','partial') THEN latest ELSE 'ok' END source_health FROM runs""",
        (SOURCE,),
    ).fetchone()
