# Earlier backend verification record

For the integrated suite and current commands see the [project README](../README.md).

The backend passed **28 Python tests** and **10 TypeScript tests**. Ruff, the TypeScript build and both browser flows passed on Windows x64 with Python 3.13, PostgreSQL 17.12, Node 24.24 and fresh headless Edge profiles. Starlette emitted a deprecation warning about TestClient with httpx. The pinned environment still passes.

The browser tests used a dedicated forge_test database. They checked the English page language, the absence of a model toggle, **Use sample history**, the 65-point suggestion, explicit confirmation, the two monitoring decisions, a simulated report and a second user's inbox. The web page disabled real browser scanning and received a synchronous 200 report. The MV3 test used a copy with the loopback port changed to 8002 and received a 202 followed by an HTTP callback. Both paths used a separate local mock C process.

## Evaluation

The [eight labelled cases](scripts/evaluate.py) cover one fictional service. Three are relevant, including a missing-domain notice deliberately held for review. Both variants had zero false positives in this tiny set. Exact matching found one of three relevant cases. Adding a verified alias found two of three. The latter SQL matching step took 4.21 ms on one run with zero model calls and zero model fallbacks. This measures the rule change only. Four ambiguous cases stayed under review.

The [synthetic discovery test](extension/evaluation.test.ts) uses six fictional inputs. Among five suggestions, three of four judged suggestions were labelled confirmed and one was unjudged. No user study or production accuracy estimate follows from these examples.

## Acceptance checklist

| # | Result | Scope |
| --- | --- | --- |
| 01 Permission | Pass, simulated | Denial prevents search. Revocation clears results. Manual entry was exercised separately in the browser |
| 02 Privacy | Pass, synthetic inputs | Query strings, titles and callbacks stay out of signals. No POST before confirmation. Only confirmed domains and origin appear in the batch. Invalid fields are rejected and checked against responses, request snapshots and captured logs |
| 03 Scoring | Pass | Settings, three active days and recency give 65. Public reading alone scores at most 25 and is hidden by default |
| 04 Deduplication | Pass | Verified aliases, existing watches, per-user ignore and undo, and distinct github.io tenants |
| 05 Local rules | Pass | Discovery returns rules and never accesses an available browser model. This replaces the earlier optional local-model requirement |
| 06 Batch creation | Pass | Six concurrent identical requests produced one check. Four dispatchers claimed one job. A conflicting key returned 409 |
| 07 Evidence | Pass | Parent company mentions stay under review. Unrelated domains create no job. Explicit domains and aliases qualify. Spam records are excluded |
| 08 Both directions | Pass | A new notice after subscription and a new subscriber after a notice each received an alert while sharing one analysis job |
| 09 Outage | Pass, simulated | Timeouts and empty catalogues preserve snapshots. Failure, staleness after two hours and Retry-After were exercised |
| 10 Replay | Pass | Repeated syncs, duplicate callbacks, stale revisions, conflicting reports, missing references, fake evidence and unclear reports |
| 11 Authorization | Pass, local identities | Cross-user reads, deletion and feedback return 404. Local ES256 tokens test signature, issuer, audience, expiry and subject validation |
| 12 Cancellation | Pass | Cancelling during processing prevents a new alert. Orphaned custom services and related snapshots are removed |
| 13 Untrusted input | Pass, adapter replay | Commands remain data. Invalid IDs, fabricated text, extra URLs and attempted self-confirmation fail validation. Five-candidate limit and missing-model behaviour tested |
| 14 No match | Pass | A valid unknown domain is stored with exact_only coverage, zero matches and zero analysis jobs |

## Reproduce

Install the dependencies described in [README](README.md). Leave ports 8001, 8002 and 8100 free. Tests reset the dedicated forge_test schema. Run each suite sequentially.

```powershell
.\.venv\Scripts\python.exe local_pg.py start
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check forge tests scripts demo.py local_pg.py
npm.cmd run build
npm.cmd test
```

Browser tests need Edge and Playwright Core. The harness starts a temporary API and worker, then loads the extension or web page in a temporary browser profile. Each run requires a fresh test watchlist.

```powershell
npm.cmd install --prefix .tools --ignore-scripts --no-fund --no-audit playwright-core@1.66.1 @embedded-postgres/windows-x64@17.12.0-beta.19
$env:FORGE_MODE='test'
.\.venv\Scripts\python.exe -c "from forge.db import migrate; migrate(reset=True)"
node scripts/browser.mjs --web
.\.venv\Scripts\python.exe -c "from forge.db import migrate; migrate(reset=True)"
node scripts/browser.mjs --mv3
.\.venv\Scripts\python.exe -m scripts.evaluate
# Optional public catalogue test with no subscriber data or inference
# .\.venv\Scripts\python.exe -m scripts.evaluate --live-hibp
Remove-Item Env:FORGE_MODE
# Stop the database only when no demo is running.
# .\.venv\Scripts\python.exe local_pg.py stop
```

## Limits of verification

- A read-only [Have I Been Pwned](https://haveibeenpwned.com/) check parsed 1,023 records before eligibility filtering. Five eligible domains sampled from that catalog matched five incidents in temporary PostgreSQL tables. This exercises ingestion and matching against known domains. No user watchlist was sent. The tables were dropped on commit. Sustained ingestion and production storage remain unverified.
- Real MV3 loading was tested with sample history. The team has not exercised a person's history or a real Chrome permission prompt. Strong path rules cover notes.example and github.com only. Account Discovery has no model integration by design.
- A live GPT-6.1 Terra credential check passed on fictional evidence. A separate opt-in demo review made one paid request, validated the quoted evidence and kept the parent notice under review. Edge displayed the stored model decision and the confirmed rule match at port 8000. Normal demo startup and tests do not invoke a paid model. The actual C service, hosted Supabase login, production HTTPS deployment and final frontend remain untested. There is no real mail transport.
- Report validation catches some common personal exposure claims. C must verify meaning and factual support. No claims about model robustness or real-world precision follow from these fixtures.
- Multiple sources, an operator review UI and a production extension sign-in bridge remain outside the demo. No labelled user study or model comparison has been run.
