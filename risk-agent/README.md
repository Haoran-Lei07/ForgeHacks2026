For the integrated demo, use the [team launcher and mode guide](../README.md). The standalone examples below use Chat Completions. The launcher defaults to Responses. Only an explicitly configured live worker accepts HIBP jobs.

# M7.1 · Service name disambiguation

For the bundled sample run `python3 check_live.py` after the environment setup below. This uses up to two paid requests. The local check reports fields on a hold without posting to the backend. The service name is excluded only in an exact support-request subject. All original quote checks still apply. Use breach-m7.1 as the folder name.

# ForgeHacks M7 · Agent C local integration

This folder contains M6 plus a local v1 service for the team's synthetic demo. Keep it separate from the backend and SiteWatch. The v1 directory contains copies of the two backend/handoff schemas and backend/fixtures/job.json from Haoran-Lei07/ForgeHacks2026 on feature/frontend-backend-merge. Compare with upstream before changing versions.

## Free Mac rehearsal

Use Python 3.11–3.13. Extract the folder under Desktop/ForgeHacks. Run these commands from Terminal.

```bash
cd ~/Desktop/ForgeHacks/breach-m7.1
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 rehearse.py
python3 -m unittest -q
```

The rehearsal uses temporary local ports and a disposable database. It scripts two model choices for the supplied job, runs real extraction validation, scoring and recommendations, receives the callback in a local stand-in and retries the job. Expect medium severity, unknown personal exposure and PASS. The unit tests include an intentional callback failure. Neither command needs an API key.

## Live team demo

1. On the same machine as the backend, in the activated agent environment, run `python3 service.py`. Enter the OpenAI key at the hidden prompt if needed. Only live jobs incur GPT-5.4 mini charges. Keep this terminal open.
2. In the backend teammate's environment, set `FORGE_DEMO_C_PORT=8100` before starting the backend demo. In PowerShell use `$env:FORGE_DEMO_C_PORT="8100"`. Follow the backend README for database setup. Its bundled Windows launcher is separate from the agent. The backend must listen on loopback port 8000. Stop the mock agent first.
3. Use a fresh demo database or a new incident revision. Add app.notes.example in SiteWatch. Previously completed jobs may be reused. Look for a supported job in the agent terminal and one service alert in the inbox. A second subscriber should reuse the report. A held report should produce no inbox alert. Check the backend check counts and the agent reason code if nothing appears.
4. Stop with Ctrl+C. Keep agent.sqlite, .venv and credentials out of Git. Only run one agent process. The public demo token allows local processes to trigger paid calls. Use a trusted machine, keep loopback binding and never expose the port.

## Publication rules

The adapter sends only incident ID, domain and public report IDs, titles and excerpts into the existing assessment pipeline. The model sees titles and public report data. Python checks complete reading, source offsets, affirmative statements and exact agreement with the catalog labels the UI displays. Only fully supported simple exposures with an individual severity, complete passage coverage and no unresolved flags qualify. This deliberately holds complex wording, mixed denials, extra passages, disagreements, unsupported fields, over three sources and organization-only reports. A held v1 report is unclear with no public actions or claims. Detailed M6 analysis remains separate. Verification concerns support in the supplied notice. It cannot establish source truth or personal exposure.

Individual levels 1–2 map to low, 3 to medium, 4 to high and 5 to critical. Confidence stays limited for this demo. The public report uses generic English action strings. Private answers, structured steps and questions stay outside v1. See M6-README.md for the original in-process recommendation interface.

New jobs receive 202. SQLite stores the queued job and then replaces the payload with a report and reason. A matching retry receives 202 while pending or 200 with the saved report. Changed content under the same ID receives 409. Failed callbacks depend on backend redelivery. Interrupted inference and model errors are held for review to prevent duplicate charges. Inspect the reason locally and coordinate a new job with the backend owner after resolving a failure. No production deployment, manual approval UI or live inbox test is included.
