"""Start the built SiteWatch app and local services. Default mode is offline."""

import argparse
import http.server
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from functools import partial
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
BACK = ROOT / "backend"
sys.path.insert(0, str(BACK))


class AccountHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        # Never log auth redirects or query parameters.
        pass

    def end_headers(self):
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def wait_ready(child, url, token):
    for _ in range(360):
        if child.poll() is not None:
            raise SystemExit("A service exited during startup. Check the error above.")
        try:
            r = httpx.get(
                url,
                headers={"Authorization": "Bearer " + token},
                timeout=1,
                trust_env=False,
            )
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise SystemExit("Startup timed out")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("mock", "demo", "public", "accounts"), default="mock")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--risk-api", choices=("responses", "chat"), default="responses"
    )
    args = parser.parse_args()
    accounts = args.mode == "accounts"
    public = accounts or args.mode == "public"
    api_port, web_port, risk_port = (8011, 5181, 8111) if accounts else (8000, 5173, 8100)
    web_origin = f"http://127.0.0.1:{web_port}"
    dist = ROOT / "sitewatch" / ("dist-accounts" if accounts else "dist")
    real = args.mode != "mock"
    if os.getenv("DATABASE_URL") or os.getenv("FORGE_MODE", "demo") != "demo":
        raise SystemExit("Use an isolated demo environment")
    if not accounts and not (dist / "onboarding.html").is_file():
        raise SystemExit("Build SiteWatch first.")
    for port in [api_port, web_port] + ([risk_port] if real else []):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    # Explicitly separate credentials and avoid forwarding unrelated secrets.
    common = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "PATH",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATHEXT",
            "LANG",
            "HOME",
            "SYSTEMDRIVE",
            "PYTHONUTF8",
            "PROGRAMFILES",
        }
    }
    if accounts:
        from account_setup import build

        project = build(common)
    common["RISK_POLICY"] = os.getenv("RISK_POLICY", "v10")
    token = secrets.token_urlsafe(36)
    common.update(C_TOKEN=token, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    be = dict(
        common,
        FORGE_MODE=args.mode if public else "demo",
        FORGE_ADVISORIES="1" if public else "0",
        FORGE_ENGINE=args.mode,
        UI_ORIGIN=web_origin,
    )
    for k in ("FORGE_PG_PORT", "FORGE_PG_BIN", "FORGE_LOCAL_DSN"):
        if os.getenv(k):
            be[k] = os.environ[k]
    if accounts:
        be.update(SUPABASE_URL=project, FORGE_DEMO_C_PORT=str(risk_port))
    children = []
    try:
        if real:
            from forge.credentials import read_key

            risk = os.getenv("RISK_AGENT_API_KEY") or read_key(
                "ForgeHacks2026/OpenAI/Risk"
            )
            monitor = os.getenv("MONITORING_API_KEY") or read_key()
            if not risk and os.getenv("FORGE_ALLOW_SHARED_KEY") == "1":
                risk = monitor
            if not risk or not monitor:
                raise SystemExit(
                    "This mode requires separate Monitoring and Risk Agent credentials."
                )
            be.update(
                FORGE_MONITOR_PROVIDER="openai",
                MONITORING_API_KEY=monitor,
                FORGE_REVIEW_DEMO="1",
            )
            children.append(
                subprocess.Popen(
                    [sys.executable, "service.py"],
                    cwd=ROOT / "risk-agent",
                    env=dict(
                        common,
                        RISK_AGENT_API_KEY=risk,
                        RISK_API=args.risk_api,
                        RISK_MODE=args.mode,
                        RISK_DAILY_JOBS=os.getenv("RISK_DAILY_JOBS", "25"),
                    ),
                )
            )
            wait_ready(children[-1], f"http://127.0.0.1:{risk_port}/internal/v1/health", token)
        children.append(subprocess.Popen([sys.executable, "demo.py"], cwd=BACK, env=be))
        if accounts:
            wait_ready(children[-1], f"http://127.0.0.1:{api_port}/internal/v1/ready", token)
        else:
            wait_ready(children[-1], "http://127.0.0.1:8000/v1/watchlist", "demo-a")
        handler = partial(
            AccountHandler if accounts else http.server.SimpleHTTPRequestHandler, directory=str(dist)
        )
        with http.server.ThreadingHTTPServer(("127.0.0.1", web_port), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = web_origin + ("/dashboard.html" if accounts else "/onboarding.html")
            print("SiteWatch", args.mode, url, "| Ctrl+C to stop", flush=True)
            try:
                if not args.no_browser:
                    webbrowser.open(url)
                while all(p.poll() is None for p in children):
                    time.sleep(1)
                raise SystemExit("A service exited unexpectedly.")
            finally:
                server.shutdown()
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(children):
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=10)


if __name__ == "__main__":
    main()
