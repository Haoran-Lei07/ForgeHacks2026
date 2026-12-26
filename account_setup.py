"""Configure the local account build using only public project settings."""

import re
import subprocess
import webbrowser
from pathlib import Path

import httpx

UI = Path(__file__).resolve().parent / "sitewatch"
CONFIG = UI / ".env.accounts.local"
API = "http://127.0.0.1:8011"


def project_url(url):
    url = url.strip().rstrip("/")
    match = re.fullmatch(r"https://supabase\.com/dashboard/project/([a-z0-9]{20})(?:/[^?#]*)?(?:[?#].*)?", url)
    if match:
        url = "https://" + match[1] + ".supabase.co"
    if not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url):
        raise SystemExit("Use the Project URL, e.g. https://abcdefghijklmnopqrst.supabase.co")
    return url


def settings(url, key):
    url = project_url(url)
    key = key.strip()
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{20,}", key):
        raise SystemExit("Use the sb_publishable_ key only. Never enter a secret key.")
    return {
        "VITE_SITEWATCH_API_ORIGIN": API,
        "VITE_SUPABASE_URL": url,
        "VITE_SUPABASE_PUBLISHABLE_KEY": key,
    }


def check(config):
    base = config["VITE_SUPABASE_URL"] + "/auth/v1"
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            response = client.get(base + "/settings", headers={
                "apikey": config["VITE_SUPABASE_PUBLISHABLE_KEY"]
            })
            if response.status_code in (401, 403):
                raise SystemExit("The publishable key was rejected. Check that it matches this project.")
            response.raise_for_status()
            data = response.json()
            if not data.get("external", {}).get("email"):
                raise SystemExit("Enable the Email provider in Supabase Authentication.")
            if data.get("disable_signup"):
                print("New signups are disabled. Existing users can still sign in.")
            jwks = client.get(base + "/.well-known/jwks.json")
            jwks.raise_for_status()
            if not any(k.get("kty") in ("EC", "RSA") and k.get("alg") in (None, "ES256", "RS256")
                       for k in jwks.json()["keys"]):
                raise SystemExit("This project needs an active ES256 or RS256 signing key.")
    except (httpx.HTTPError, ValueError, KeyError) as error:
        raise SystemExit("Could not verify Supabase. Check the project URL, status and connection.") from error


def save(config):
    temporary = CONFIG.with_suffix(".pending")
    temporary.write_text("".join(f"{k}={v}\n" for k, v in config.items()), encoding="utf8")
    temporary.replace(CONFIG)


def configure():
    print("Open the project in Supabase. Copy the browser address with Ctrl+L, Ctrl+C.")
    url = project_url(input("Paste the dashboard address or Project URL: "))
    ref = url.split("//")[1].split(".")[0]
    print("Opening API Keys. Copy the Publishable key only, never a Secret key.")
    webbrowser.open(f"https://supabase.com/dashboard/project/{ref}/settings/api-keys")
    config = settings(url, input("Publishable key (sb_publishable_...): "))
    check(config)
    save(config)
    print("Supabase email auth and signing keys verified. Settings saved locally.")
    return config


def build(env):
    if CONFIG.is_file():
        raw = dict(line.split("=", 1) for line in CONFIG.read_text(encoding="utf-8-sig").splitlines()
                   if "=" in line and not line.startswith("#"))
        config = settings(raw.get("VITE_SUPABASE_URL", ""), raw.get("VITE_SUPABASE_PUBLISHABLE_KEY", ""))
        check(config)
    else:
        config = configure()
    subprocess.run(["node", "node_modules/vite/bin/vite.js", "build", "--mode", "accounts"],
                   cwd=UI, env={**env, **config}, check=True)
    return config["VITE_SUPABASE_URL"]


if __name__ == "__main__":
    configure()
