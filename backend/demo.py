"""Local Windows shortcut for the synthetic demo only."""

import os
import subprocess
import sys
from pathlib import Path
from threading import Event, Thread

import uvicorn


def main():
    if os.getenv("FORGE_MODE", "demo") != "demo" or os.getenv("DATABASE_URL"):
        sys.exit("Use a clean demo environment with DATABASE_URL unset")
    root = Path(__file__).resolve().parent
    os.chdir(root)
    from forge.db import migrate
    from forge.jobs import dispatch, reconcile
    from forge.source import sync

    if not os.getenv("FORGE_LOCAL_DSN"):
        subprocess.run([sys.executable, "local_pg.py", "start"], check=True)
    migrate()
    if not sync():
        sys.exit("Demo sync failed. Check source_runs.error_code.")
    stop = Event()

    def worker():
        tick = 0
        while not stop.wait(2):
            tick += 1
            if tick % 1800 == 0:
                sync()
            elif tick % 30 == 0:
                reconcile()
            dispatch()

    thread = Thread(target=worker, daemon=True)
    thread.start()
    try:
        print("Demo | http://127.0.0.1:8000/ | Keep this window open. Ctrl+C to stop.")
        uvicorn.run(
            "forge.api:app",
            host="127.0.0.1",
            port=8000,
            access_log=False,
            proxy_headers=False,
        )
    finally:
        stop.set()
        thread.join(5)


if __name__ == "__main__":
    main()
