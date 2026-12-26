"""Windows-only optional development cluster, bound to loopback."""

import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

root = Path(__file__).resolve().parent
bin_dir = root / ".tools/node_modules/@embedded-postgres/windows-x64/native/bin"
bin_dir = Path(os.getenv("FORGE_PG_BIN", bin_dir))
port = int(os.getenv("FORGE_PG_PORT", "55439"))
local = root / ".local"
local.mkdir(exist_ok=True)
data = local / "pg"
pw = local / "password"


def run(tool, *args):
    subprocess.run([bin_dir / (tool + ".exe"), "-D", data, *args], check=True)


if sys.argv[1:] == ["stop"]:
    run("pg_ctl", "stop", "-m", "fast")
elif sys.argv[1:] == ["start"]:
    if not (data / "PG_VERSION").exists():
        if not pw.exists():
            pw.write_text(secrets.token_hex(24), encoding="ascii")
        run(
            "initdb",
            "-U",
            "postgres",
            "-A",
            "scram-sha-256",
            "--pwfile",
            pw,
            "-E",
            "UTF8",
            "--locale=C",
        )
    if (
        subprocess.run(
            [bin_dir / "pg_ctl.exe", "-D", data, "status"],
            stdout=subprocess.DEVNULL,
            check=False,
        ).returncode
        == 3
    ):
        run(
            "pg_ctl",
            "start",
            "-l",
            local / "pg.log",
            "-o",
            f"-h 127.0.0.1 -p {port}",
            "-w",
        )
    with psycopg.connect(
        host="127.0.0.1",
        port=port,
        dbname="postgres",
        user="postgres",
        password=pw.read_text(),
        autocommit=True,
    ) as c:
        for db in ["forge_demo", "forge_test", "forge_public", "forge_accounts"]:
            if not c.execute(
                "SELECT 1 FROM pg_database WHERE datname=%s", (db,)
            ).fetchone():
                c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db)))
        print(c.execute("SELECT version()").fetchone()[0])
else:
    sys.exit("python local_pg.py start | stop")
