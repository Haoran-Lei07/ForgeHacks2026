# SiteWatch · ForgeHacks 2026

SiteWatch connects a Chrome extension, the monitoring backend and the risk assessment service. Local rules suggest services. Only confirmed domains go to the backend. A service notice never establishes personal exposure.

## Shareable browser demo

For judging without setup, login, or API charges, see [Public demo](sitewatch/PUBLIC_DEMO.md). This mode is an interactive fictional fixture replay, not a live AI scan. The other modes remain available for live and local integrated demonstrations.

## V11 · Local deployment with Supabase Auth

See [Account setup](sitewatch/ACCOUNTS.md) for registration and sign-in on Windows.
Run **Start SiteWatch Accounts.cmd** after setup. Load **sitewatch/dist-accounts** for
the account extension. The website and extension use separate sessions and share
the same user's local watchlist through the API. Supabase hosts authentication.
The API, PostgreSQL data and analysis services run on the local computer.
The bundled **sitewatch/dist** and the other demo launchers retain demo identities.

## Partial verification

The backend and worker share the engine suffix `partial-v1`. Deploy them together. Use an isolated database for testing. Changing the engine can requeue existing subscriptions and incur model costs.

The detailed v2 inbox can contain `partial` reports. These cover individually supported findings in a single HIBP notice. Missing catalog fields, unrelated denials and a disputed citation need not suppress independent findings. The reviewer must accept the event context and every citation for each retained field. Product exclusions, corrections, conflicting sources and ambiguous attribution can still hold the entire notice. The rating and actions are recalculated for published fields. Omitted fields establish neither exposure nor safety.

Partial reports appear in the app only. The legacy inbox and email omit them. Count complete, partial and held cases separately. Historical V8 fixtures use the original strict replay mode by default. Run `python -m unittest test_limited` in the risk-agent folder to test the current policy offline.

See [V7 release and verification](V7.md) for the earlier public workflow, contract changes, measured results and limitations.

## Windows quick start

Use Python 3.13 and Node 24 with npm. Run **Setup SiteWatch.cmd** once. It installs both Python services, the local PostgreSQL package and the TypeScript builds. A built extension is included in [sitewatch/dist](sitewatch/dist).

| Launcher | Evidence | Risk analysis |
| --- | --- | --- |
| **Start Public Monitoring.cmd** | Live HIBP and advisory metadata, local accounts | Billable models |
| **Start SiteWatch.cmd** | Fictional | Explicit mock, no model charges |
| **Start AI Demo.cmd** | Fictional | Two independently configured OpenAI services, billable |

For either billable mode, **backend/Configure OpenAI.cmd** saves the monitoring key and runs one paid check. **Configure Risk Agent.cmd** saves the risk key without a model call. Alternatively inject `MONITORING_API_KEY` and `RISK_AGENT_API_KEY` into the launcher environment. Each child receives only its own project key. Never commit secrets. The launcher defaults to Responses. Use `--risk-api chat` only with a Chat Completions key.

Keep the terminal open. In [onboarding](http://127.0.0.1:5173/onboarding.html) choose manual tracking and **demo-a**, then add **notes.example** for a fictional demo or a service domain for public monitoring. The public inbox covers notices published up to 90 days before subscription and newer notices. These public test identities are local only. Keep ports 5173, 8000 and 8100 on loopback. Ctrl+C stops the web services. Use `backend\.venv\Scripts\python.exe backend\local_pg.py stop` to stop the database.

- **Overview** shows worker health, analysis mode, review queue, older revisions and a fixed evaluation sample. Expand an event for its timeline.
- **Check now** is limited to one request per account per 30 seconds. The source refresh may reuse the last minute of data and respects upstream backoff.
- **Alerts** shows current verified reports. The parent-company example remains under review. After correcting a configuration error, restart the services and choose **Retry up to 3 failed analyses**. Repeated deliveries reuse cached reports. Model retries use fresh IDs and may incur charges.
- Load `sitewatch/dist` as an unpacked Chrome extension. Automatic mode requires consent. Domain activity and daily counts of allowlisted account signals remain local. Full URLs are never stored.

## Development and tests

Use one Python environment for both requirements files. On other platforms supply a dedicated loopback PostgreSQL connection via `FORGE_LOCAL_DSN` with database name `forge_demo`. Run `npm ci` and `npm run build` in backend and sitewatch. Start with `python run_demo.py --mode mock` or `python run_demo.py --mode demo`. Add `--no-browser` for scripted checks.

| Directory | Verification |
| --- | --- |
| backend | `python -m pytest -q` against disposable `forge_test` only, then `npm test` |
| risk-agent | `python -m unittest discover` |
| sitewatch | `npm test` and `npm run build` |

Backend tests reset the forge schema in the test database. The opt-in frontend integration and browser smoke tests require an isolated demo with no existing notes.example subscription. Set SITEWATCH_LIVE_TEST=1 and SITEWATCH_UI_ORIGIN=http://127.0.0.1:5173 and install Playwright Chromium before running `npm test` and `npm run test:browser`. Set SITEWATCH_DELAY_TEST=1 to exercise delayed delivery.

From backend with FORGE_MODE=test, run `python -m scripts.evaluate` for the local benchmark or add `--publish-benchmark` for four paid reviews of fictional notices and a new dashboard snapshot. Rebuild SiteWatch afterwards. Domain and alias matching determine recall. The model results measure candidate review separately. Eight cases cannot estimate production accuracy.

## V3 verification

Use the AI demo with a fresh disposable database and build the extension before running `node tests/extension-smoke.cjs` in sitewatch. Use the same opt-in environment as the browser test. This additionally checks the installed extension, storage, both decision paths and the popup. The cached report may be reused after the first test.

For a real public source, run `python replay_public.py Adobe` from the root. Add `--analyze` for one billable Risk Agent analysis using Responses. This direct diagnostic uses a public catalog ID, creates a service-only job for that domain and checks the model response. It bypasses the worker budget, matching queue, subscription window and delivery. No user account is queried. No database or inbox is updated.

Open **Overview → Monitoring timeline → Under review** for the hold reason and HIBP reference. A confirmed domain match can still be excluded by the source. Evidence requires verified passages and context. Engine IDs include the policy version. Review [V7.md](V7.md) before migrating.

## Live service boundary

The browser starter uses fictional local identities. Production sign-in and hosted infrastructure are separate deployment work.

1. Follow [backend setup](backend/README.md) for private Postgres and Supabase JWTs. Apply 001, 002, 003, 004 and 005 in order inside a transaction. Skip demo and seed SQL in production. Apply any missing migrations in sequence. V2 installs need 004 and 005. Legacy jobs lack provenance and are superseded on reconciliation. Review potential paid reanalysis before switching modes.
2. Configure production with verified TLS, C_URL ending in `/internal/v1/analysis-jobs` and a private C_TOKEN of at least 32 characters. Configure the risk process separately with the same service token, RISK_MODE=live, RISK_API=responses, RISK_AGENT_API_KEY and an HTTPS C_CALLBACK ending in `/internal/v1/analysis-results`. Use one risk worker behind private TLS ingress. RISK_DAILY_JOBS limits attempts per UTC day per SQLite store (default 25). Provider spending limits apply separately.
3. Run the authenticated API and `python -m forge.worker run --source hibp` with the same backend configuration. Exact domains and verified aliases qualify. Ambiguous notices need a mapped service and an opted-in monitoring provider. Contradictory, truncated or unsupported evidence stays under review. A catalog omission alone never withdraws a notice. Data from [Have I Been Pwned](https://haveibeenpwned.com/).
4. Email is disabled by default. Configure SMTP_HOST, SMTP_FROM, SMTP_USER and SMTP_PASSWORD for implicit TLS on port 465 in the production worker and API environment. Use `GET /v1/notifications` and `POST /v1/notifications?minimum=high` with a verified account. Allowed values are off, medium, high and critical. Only new verified alerts qualify. Uncertain sends require operator review to avoid duplicates.

See [OpenAPI](backend/openapi.json) for request formats. The local demo sends no email.
