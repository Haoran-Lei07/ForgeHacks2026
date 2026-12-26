"""Local Windows runner for fictional and public catalog modes."""

import os
import subprocess
import sys
from pathlib import Path
from threading import Event, Thread

import uvicorn


def main():
    if os.getenv("FORGE_MODE", "demo") not in ("demo", "public", "accounts") or os.getenv("DATABASE_URL"):
        sys.exit("Use a clean demo environment with DATABASE_URL unset")
    root = Path(__file__).resolve().parent
    os.chdir(root)
    from forge.runtime import probe, run

    from forge.db import migrate
    from forge.jobs import engine
    from forge.source import sync

    if not os.getenv("FORGE_LOCAL_DSN"):
        subprocess.run([sys.executable, "local_pg.py", "start"], check=True)
    print("Risk analysis:", engine(), flush=True)
    if probe() not in ("mock", "connected"):
        sys.exit(
            "Agent C is unavailable or misconfigured. Start it first or choose explicit mock mode."
        )
    migrate()
    if not sync():
        if os.getenv("FORGE_MODE") not in ("public", "accounts"):
            sys.exit("Demo sync failed. Check source_runs.error_code.")
        print("Public catalog unavailable. Showing the last sync status. Retry with Check now.")
    stop = Event()

    thread = Thread(target=run, args=(stop, False), daemon=True)
    thread.start()
    try:
        port = 8011 if os.getenv("FORGE_MODE") == "accounts" else 8000
        print(f"Local API | http://127.0.0.1:{port}/ | Keep this window open. Ctrl+C to stop.")
        uvicorn.run(
            "forge.api:app",
            host="127.0.0.1",
            port=port,
            access_log=False,
            proxy_headers=False,
        )
    finally:
        stop.set()
        thread.join(5)


if __name__ == "__main__":
    main()
