# SiteWatch — Frontend / backend integration

See the [V4.1 report handoff](REPORT_HANDOFF.md) for inbox changes, the standalone fictional preview and pending API work.

For the optional Supabase account build, see [ACCOUNTS.md](ACCOUNTS.md). The instructions below cover the default local demo.

This directory contains the React/TypeScript MV3 extension and its compiled
`dist/` build. See the [integrated quick start](../README.md) for both agent modes. The frontend
uses its documented v1 API at `http://127.0.0.1:8000`.

The local backend demo uses fictional incident records and public test identities
`demo-a` and `demo-b`. It is not a production security scanner or real sign-in
system. Do not expose its ports or use real users with demo identities.

## Run both components (Windows)

Use two PowerShell terminals in the repository root.

### Terminal 1 — start the existing backend

If this is your first run, follow `backend/README.md` (Setup Demo.cmd).
Use the existing backend launcher or the following commands:

```powershell
cd backend
$env:FORGE_ENGINE = "mock"
$env:UI_ORIGIN = "http://localhost:5173"
.\.venv\Scripts\python.exe demo.py
```

Leave it running. The API should be listening on port 8000.
The origin must exactly match the Vite preview address; if you use a different
port or 127.0.0.1 instead of localhost, set UI_ORIGIN accordingly.

### Terminal 2 — start the frontend

```powershell
cd sitewatch
npm ci
npm run dev -- --port 5173 --strictPort
```

Open http://localhost:5173/dashboard.html and finish onboarding.
Choose **Local backend — demo-a**, or on an existing dashboard use **Settings →
Backend connection → Connect**. The separate fictional offline demo makes no
API requests.

### Test the integration

1. In Sites, add `app.notes.example` (it maps to `notes.example`).
2. The backend creates or returns the existing subscription and may queue a
   check. Watch the pending status and wait for the inbox to refresh.
3. Open Alerts. The Notes Example notice includes evidence excerpts, links,
   severity, confidence, and backend-recommended actions. Personal exposure
   remains unknown.
4. Mark the alert resolved or not relevant. The backend persists feedback.
   It does not offer an alert reopening endpoint.
5. Switch to demo-b in Settings; demo-a's private alert/cache is not carried
   over. Switch back to see the saved feedback.
6. Delete the site from Sites. The backend removes that subscription and its
   alerts. A refresh is not a request to scan the internet again.

## Load the extension

The included `dist/` is rebuilt from the integrated source. With the backend
running on 127.0.0.1:8000, open chrome://extensions, enable Developer mode,
select **Load unpacked** and choose `sitewatch/dist`. Complete onboarding or
connect from Settings. Reload the extension after rebuilding.

The manifest grants the loopback host pattern `http://127.0.0.1/*` (Chrome
host patterns cannot constrain a port). The service client itself fixes the
origin and port to `http://127.0.0.1:8000`. No external host access is added.
Optional tabs permission is only for local domain/visit collection; no content
scripts, raw browser history, or page content are sent.

## How frontend and backend interact

All React screens use `src/services/siteWatch.ts`, which owns state and
coordinates local storage with the backend. `src/services/backend.ts` adapts
the API payloads and statuses to UI types. `src/services/forgeClient.ts` is
copied from the backend's framework-independent TypeScript client, with a
10-second request timeout.

| Action | Backend request |
| --- | --- |
| Connect or refresh | GET /v1/services/aliases, GET /v1/watchlist, GET /v1/alerts (paginated) |
| Confirm add (manual or discovered) | POST /v1/watchlist/batch (domain list, origin, idempotency key) |
| New check queued | GET /v1/checks/{id} during refresh |
| Mark resolved or not relevant | PATCH /v1/alerts/{id} |
| Delete, exclude or clear connected records | DELETE /v1/watchlist/{id} |
| Record automatic visit, set account flag, theme, retention | Local only |

The backend worker ingests sources, matches incidents, and produces reports.
The UI polls while it is open (roughly every 5 seconds while a check/report is
pending, otherwise every 30 seconds). The backend has no push, forced scan, or
untracked-site lookup endpoint. Refresh only retrieves watchlist/check/inbox
state. A new confirmed subscription can trigger a backfill.

The UI uses watch IDs for deletion and alert IDs for feedback, preserves
idempotency keys for a retry of the same submission, renders API report text
as text, and allows unknown severity. Pending, held, failed, stale and
unavailable states are displayed separately. "Monitoring" means subscribed,
not verified safe; acknowledging an alert does not change its security status.

## Privacy and local behavior

- Send only confirmed normalized domains and origin to the local API. Visit
  timestamps, full URLs, credentials, account flags and exclusions stay local.
- Automatic visits produce local candidates until a user clicks Confirm
  monitoring. They do not trigger network requests.
- Visiting an already watched domain records its visit locally.
- Identity switching and sign-out clear the device cache and local visits.
  Server subscriptions are kept on sign-out; Delete all data removes the
  current identity's subscriptions too.
- Local retention does not delete server subscriptions or reports.
- Existing offline mock data is kept out of the backend unless domains are
  explicitly added after connecting.
- The local demo uses test identities. Scheduled source scans are backend-controlled; OS
  notifications and frontend frequency settings are not implemented.

## Verification

```bash
npm test
npm run build
```

Tests cover the existing local frontend behavior and the v1 integration,
including domain-only transmission, alias mapping, pagination, pending reports,
idempotent retries, authentication isolation, feedback, deletion, and stale
or unreachable source states.

Optional live integration test (only with a **fresh disposable local demo
database**; it adds and removes notes.example):
```powershell
$env:SITEWATCH_LIVE_TEST = "1"
npm test
Remove-Item Env:SITEWATCH_LIVE_TEST
```

The build and all 19 tests (including the live test) passed against the
unchanged backend and an isolated PostgreSQL 17 demo database.

### Browser workflow test

This optional Playwright test uses the actual built web frontend and running
local demo backend. Use a **fresh disposable demo database** (it creates and
removes notes.example, and uses both demo identities). Do not run against a
database containing a subscription for that domain.

Start the backend as above, run `npm run build` and serve the production preview
with `npm run preview -- --port 5173 --strictPort`. The backend must permit the
exact preview origin. In a third PowerShell terminal, from sitewatch:

```powershell
npx playwright install chromium
$env:SITEWATCH_LIVE_TEST = "1"
npm run test:browser
# Regression test: simulate a report that remains pending for three seconds.
$env:SITEWATCH_DELAY_TEST = "1"
npm run test:browser
Remove-Item Env:SITEWATCH_DELAY_TEST
Remove-Item Env:SITEWATCH_LIVE_TEST
```

Use SITEWATCH_UI_ORIGIN to override the default http://localhost:5173. The
browser test covers onboarding, canonical-domain submission without URL paths,
inbox polling, evidence/recommendations, persistent feedback, demo identity
isolation, subscription deletion, and popup web preview. A delayed-report
regression test verifies that adding a new site changes the refresh interval
from idle to pending immediately.

The installed Chrome extension runtime (browser permissions, real current-tab
discovery, background service worker and chrome.storage) still requires a
manual test on a Chrome installation; the web preview test does not exercise
these APIs.
