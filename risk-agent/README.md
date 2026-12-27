# SiteWatch V12 · Verified findings

V12 is the default for the worker, backend and launcher. Run them from the same checkout, including `shared/notice_guard.py`. Remove older `RISK_POLICY` overrides or set `RISK_POLICY=v12` on both services. The new `claims-v12` receipt cache isolates older assessments. Starting a live worker can requeue eligible jobs and incur provider costs. Older explicit policies retain their historical behavior.

Detected malicious or deceptive instructions reject the whole notice. Every model stage must independently return a safe decision. Screening can miss novel language or flag innocent text. A reviewable incident with at least one directly supported risk can publish regardless of the number of unresolved findings. Mixed and organization-only notices use the detailed inbox (`GET /v1/alerts?detailed=true`). Uncited passages are blanked in partial responses while retaining Unicode offsets. Source sentences can contain contextual qualifications. Personal exposure remains unknown.

Run `python -m unittest discover -q` from this directory for offline tests. Use `python benchmark_v8.py --v12 --template` for new observations. Scripted responses check publication logic and do not measure live accuracy.

# SiteWatch V10 · AI verification of individual risks

See [V10 policy, offline replay, scoring and rollout](V10.md). The V10 worker uses a new receipt cache. Review billing and rollout notes before switching a live installation.

# SiteWatch V8 · Risk Agent

See [V8 verification and offline checks](V8.md) and [the backend and frontend integration plan](V8-Integration-Plan.md). The archived 20-case delivery target requires independent evaluation. Mixed verdicts remain held.

# SiteWatch V6 · Risk Agent

See [V6.md](V6.md) for the offline checks, [fictional fixtures](fixtures/v6), hold diagnostics and the 20-case retest checklist. The v1 job, callback and severity policy are unchanged.

# SiteWatch V5 · Public notice verification

See [V5.md](V5.md) for installation, additional model usage, tests and rollback.

For the integrated demo, use the [team launcher and mode guide](../README.md). The standalone examples below use Chat Completions. The launcher defaults to Responses. Only an explicitly configured live worker accepts HIBP jobs.

# M7.1 · Service name disambiguation

For the bundled sample run `python3 check_live.py` after the environment setup below. This uses up to two paid requests. The local check reports fields on a hold without posting to the backend. The service name is excluded only in an exact support-request subject. All original quote checks still apply.

# ForgeHacks M7 · Agent C local integration

This folder contains M6 plus a local v1 service for the team's synthetic demo. Keep it separate from the backend and SiteWatch. The v1 directory contains copies of the two backend/handoff schemas and backend/fixtures/job.json from Haoran-Lei07/ForgeHacks2026 on feature/frontend-backend-merge. Compare with upstream before changing versions.

## Free Mac rehearsal

Use Python 3.11–3.13. Run these commands from your repository root.

```bash
cd risk-agent
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 rehearse.py
python3 -m unittest -q
```

The rehearsal uses temporary local ports and a disposable database. It scripts two model choices for the supplied job, runs real extraction validation, scoring and recommendations, receives the callback in a local stand-in and retries the job. Expect medium severity, unknown personal exposure and PASS. The unit tests include an intentional callback failure. Neither command needs an API key.

## Live team demo

1. On the same machine as the backend, in the activated agent environment, run `python3 service.py`. Enter the OpenAI key at the hidden prompt if needed. The AI demo uses paid model calls even with fictional data. Keep this terminal open.
2. In the backend teammate's environment, set `FORGE_DEMO_C_PORT=8100` before starting the backend demo. In PowerShell use `$env:FORGE_DEMO_C_PORT="8100"`. Follow the backend README for database setup. Its bundled Windows launcher is separate from the agent. The backend must listen on loopback port 8000. Stop the mock agent first.
3. Use a fresh demo database or a new incident revision. Add app.notes.example in SiteWatch. Previously completed jobs may be reused. Look for a supported job in the agent terminal and one service alert in the inbox. A second subscriber should reuse the report. A held report should produce no inbox alert. Check the backend check counts and the agent reason code if nothing appears.
4. Stop with Ctrl+C. Keep *.sqlite, .venv and credentials out of Git. Only run one agent process. The public demo token allows local processes to trigger paid calls. Use a trusted machine, keep loopback binding and never expose the port.

## Publication rules

V5 checks source spans and catalog agreement before delivery. Simple claims allow limited background context. Eligible public notices can receive a separate model review of every cited claim and the full context. See V5.md for cost and limitations. An unclear report contains no public claims or actions.

Individual levels 1–2 map to low, 3 to medium, 4 to high and 5 to critical. Confidence stays limited for this demo. The public report uses generic English action strings. Private answers, structured steps and questions stay outside v1. See M6-README.md for the original in-process recommendation interface.

New jobs receive 202. SQLite stores the queued job and then replaces the payload with a report and reason. A matching retry receives 202 while pending or 200 with the saved report. Changed content under the same ID receives 409. Failed callbacks depend on backend redelivery. Interrupted inference and provider errors use the technical failure path. Inspect the reason locally and coordinate a new job with the backend owner after resolving a failure. No production deployment, manual approval UI or live inbox test is included.
