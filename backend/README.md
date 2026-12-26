# SiteWatch backend · ForgeHacks 2026

Run all commands from `backend/` in the team repository. The bundled page and extension are local integration tools. The SiteWatch product UI lives in `sitewatch/` on the frontend branch.

**Team handoff** · [Frontend letter](handoff/Frontend.md) · [Risk Assessment Agent letter](handoff/AI-Agent.md) · [API examples](HANDOFF.md) · [Test results](TESTS.md)

Monitor the services you use. Add a domain, check recent incident reports, and see which services need your attention. The app never asks for passwords or a copy of your browsing history.

**Local demo** · Two test users, sample history, simulated incidents and a mock risk report. The database, matching, job queue, API and inbox run locally. No real email is sent.

## Run the demo on this Windows workstation

Double-click **Start Demo.cmd** in the project folder. Keep the window open and visit [My services](http://127.0.0.1:8000/). If you prefer PowerShell, run this from the project root.

```powershell
$env:FORGE_ENGINE = "mock"
.\.venv\Scripts\python.exe demo.py
```

1. Select **demo-a**. The initial watchlist includes mail.example.
2. Click **Use sample history**. Local rules give notes.example 65 points for account settings, activity on three days and a recent visit. To see news.example at 25 points, select **Show low scores on the next scan** and run it again.
3. Click **Add recommended sites (1)**. The request in DevTools → Network → batch → Payload contains only the confirmed domains and the input method.
4. Wait a few seconds for the inbox. A direct service notice qualifies. A separate mention of the parent company stays under review. The report leaves personal exposure unknown.
5. Switch to **demo-b**, enter notes.example and click **Add domain**. The second user gets an independent inbox entry backed by the same report. Try **Mark resolved** or **Not relevant**, then **Refresh**.
6. **Stop monitoring** removes the selected user's subscription and associated alerts. Use this to repeat the demo without resetting the database.

The web demo uses sample data only. To try the extension, open `chrome://extensions` or `edge://extensions`, enable **Developer mode**, select **Load unpacked** and choose the **extension** folder. Click the extension icon. **Scan this browser** requests optional history access. Use **Use sample history** to demonstrate discovery without granting access.

For API testing open [Swagger UI](http://127.0.0.1:8000/docs), choose **Authorize** and enter `demo-a` or `demo-b`. The first call to try is GET /v1/watchlist. The page at /docs is for developers.

Press Ctrl+C to stop the demo API and its scheduler. To stop the portable database, run `.\.venv\Scripts\python.exe local_pg.py stop`. It listens only on 127.0.0.1 port 55439. The API uses port 8000. If the site is unreachable, check that the demo window is open and reports that Uvicorn is running. Avoid launching a second server on the same port.

## How the team divides the work

| Owner | Responsibility |
| --- | --- |
| A · Frontend | Product UI, sign-in, optional browser permissions and user confirmation |
| B · Backend | Watchlist, evidence, scheduling, shared jobs, inbox and **one AI Monitoring Agent** in [forge/monitoring.py](forge/monitoring.py) |
| C · Risk Assessment Agent | Verify claims, assess severity and propose actions. The local demo substitutes a fixed response |

**Account Discovery** uses deterministic rules on the device. It has no model dependency. The **AI Monitoring Agent** checks public service evidence. Only an explicit domain or verified alias can confirm a match. An optional classifier can review ambiguous public candidates. The demo runs in `rules_only` mode. No live model is bundled or enabled.

The [OpenAPI contract](openapi.json) describes the demo API. The browser client lives in [extension/client.ts](extension/client.ts). [forge/api.py](forge/api.py) accepts requests, [forge/source.py](forge/source.py) ingests incidents and [forge/jobs.py](forge/jobs.py) handles delivery, callbacks and per-user alerts. [forge/worker.py](forge/worker.py) runs scheduled work.

## Install on a clean machine

Tested on Windows x64 with Python 3.13, Node 24 and PostgreSQL 17. Install Python and Node with npm first. For a new checkout, run **Setup Demo.cmd** once, then **Start Demo.cmd**. Setup downloads dependencies, creates a virtual environment and builds the browser bundle. No model key is required. The equivalent manual commands follow.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci --ignore-scripts
npm.cmd install --prefix .tools --ignore-scripts --no-audit --no-fund @embedded-postgres/windows-x64@17.12.0-beta.19
npm.cmd run build
$env:FORGE_ENGINE = "mock"
.\.venv\Scripts\python.exe demo.py
```

Rebuild after editing TypeScript. On this workstation you can substitute `node .tools/package/bin/npm-cli.js run build` and `node .tools/package/bin/npm-cli.js test` if npm is unavailable on PATH. The generated page.js is intentionally ignored. Never share .local or .tools. The random database password and private test profiles stay in .local.

To use an existing local PostgreSQL installation, create dedicated empty databases named forge_demo and forge_test on 127.0.0.1. Set FORGE_LOCAL_DSN to the matching connection string, with permission to create schemas. Use forge_test for tests. Never use a shared database for these scripts.

## Run the components separately

Use this option instead of demo.py. Start the database, initialize the schema once, then run the API and worker in separate terminals.

```powershell
.\.venv\Scripts\python.exe local_pg.py start
.\.venv\Scripts\python.exe -m forge.worker init
.\.venv\Scripts\python.exe -m uvicorn forge.api:app --host 127.0.0.1 --no-access-log --no-proxy-headers
# Second terminal
.\.venv\Scripts\python.exe -m forge.worker run
```

On a fresh local database, init applies migrations/demo.sql, 001.sql, seed.sql, 002.sql, 003.sql, 004.sql and 005.sql in that order. Repeating init applies the review migration and preserves subscriptions. The standalone worker syncs hourly, polls jobs about every two seconds and reconciles missing work every 30 seconds. For an external scheduler, run sync hourly and jobs once per minute instead. Use status to inspect source health and model mode. Run only one scheduler.

Use these commands in a separate demo terminal to simulate an empty source response and then restore the fixture. Refresh the page after each command. A failed or stale feed can never establish that a service is safe.

```powershell
.\.venv\Scripts\python.exe -c "from forge.db import LOCAL; from forge.source import sync; LOCAL and sync(lambda: [])"
.\.venv\Scripts\python.exe -m forge.worker sync
```

To reset the demo, stop the API and worker, leave PostgreSQL running, confirm you are in demo mode and run `.\.venv\Scripts\python.exe -m forge.worker reset-demo --confirm`. This drops and recreates the forge schema and its dependencies in forge_demo. Restart demo.py. Use **Clear ignored sites** separately in the browser. Production mode blocks local initialization and reset.

## Connecting live services

- Supply process environment variables as shown in [.env.example](.env.example). The application does not load .env automatically. Keep the demo on loopback. Never forward its ports or use demo identities for real users.
- With the virtual environment active, `python -m forge.worker preview-hibp` reads the [Have I Been Pwned](https://haveibeenpwned.com/) public breach catalogue and prints a count without saving it. The request uses a fixed address and project User-Agent, with no subscriber information. [HIBP API v3](https://haveibeenpwned.com/API/v3) data is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We filter records, normalize domains, strip markup and shorten excerpts. Credit and link Have I Been Pwned anywhere you display its data.
- For team integration, start with a dedicated staging project with Supabase auth.users. Have the database owner review and apply **migrations/001.sql, migrations/002.sql, migrations/003.sql, migrations/004.sql and migrations/005.sql** in a transaction. Skip demo.sql and seed.sql. For an existing v1 installation apply 002.sql, 003.sql, 004.sql and 005.sql. For an existing V2 install apply 004.sql and 005.sql. Keep forge outside exposed Data API schemas. Grant the backend role schema USAGE and required table operations only. Keep database credentials and service tokens out of clients.
- FORGE_MODE=production requires DATABASE_URL with sslmode=verify-full and a trusted CA. Configure SUPABASE_URL and asymmetric [Supabase JWTs](https://supabase.com/docs/guides/auth/jwts). The API checks the signature, issuer, authenticated audience, expiry and UUID subject. Require HTTPS, trust only known reverse proxies, restrict UI_ORIGIN and avoid logging request bodies or credentials.
- Run `python -m forge.worker run --source hibp` in that environment. Populate verified services and aliases with supporting evidence and verification dates. Unknown domains use exact matches only. Material revisions invalidate obsolete jobs and alerts. One missing or empty response cannot erase earlier evidence.
- Configure C_URL and a private C_TOKEN of at least 32 characters for C. Without an HTTPS C_URL, production jobs wait. The real C service remains unverified.
- After contract changes regenerate the demo contract, JSON schemas and sample report with `python -m scripts.export`.

## OpenAI setup for monitoring

The default demo makes no paid requests. **How monitoring works** displays the two fictional decisions. With a configured key and the demo running, the optional command below reviews at most one pending fictional ParentDemo mention. It can incur a charge. Select **Refresh** to see the stored result. A validated model response cannot establish a confirmed match. Repeating the command skips completed reviews.

```powershell
.\.venv\Scripts\python.exe -m forge.worker review-demo --confirm
```

On Windows, run **Configure OpenAI.cmd**. Paste a project key with Responses access into the masked field. **Save and test once** saves it under `ForgeHacks2026/OpenAI/Monitoring` in Windows Credential Manager and sends one billable synthetic request to GPT-6.1 Terra. Saving happens before the test. Use the same launcher to replace a key. To remove it, open Credential Manager → Windows Credentials → Generic Credentials and remove that entry. Revoke compromised keys on the API platform too.

Run `.\.venv\Scripts\python.exe -m forge.worker check-openai` for a local presence check. Add `--confirm` only to make another billable test request. Neither command needs a database. OPENAI_API_KEY takes precedence over the Windows credential. Never commit a key or send it to the browser.

For live analysis, set FORGE_MONITOR_PROVIDER=openai in the production worker environment. On a server, inject OPENAI_API_KEY through its secret manager. The worker leases up to five candidates per successful catalog sync, one request per candidate. It sends a public excerpt and a mapped service, then checks the returned quote. A failed review remains pending with a 15-minute delay and a maximum of three attempts per candidate revision. Without a key the worker uses rules. If the provider is unset, MATCH_URL and MATCH_TOKEN remain available for a custom classifier. The regular demo and automated tests do not use paid inference.
