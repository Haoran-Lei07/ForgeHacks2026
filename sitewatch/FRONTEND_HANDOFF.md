# SiteWatch — Frontend Handoff

See the [V4.1 report handoff](REPORT_HANDOFF.md) for inbox changes, the standalone fictional preview and pending API work.

**Project:** ForgeHacks 2026  
**Integration branch:** `feature/frontend-backend-merge`  
**Scope:** `sitewatch/` only  
**Baseline:** Tested frontend integration, December 25, 2026

## 1. Overview

The frontend is a React/TypeScript Chrome extension (Manifest V3) and web dashboard built with Vite. It allows users to add and monitor website domains, view security incidents and evidence, acknowledge alerts, and manage local privacy preferences.

The existing frontend has been connected to the backend's documented v1 API. All 62 files in the original backend archive were verified unchanged during this integration.

## 2. Completed work

- Integrated onboarding and local demo identity selection.
- Connected the watchlist to the backend, including adding and deleting subscriptions.
- Implemented canonical domain mapping using backend-provided aliases.
- Connected the alerts dashboard and popup preview to the backend inbox.
- Displayed incident severity, confidence, claims, evidence sources and recommended actions.
- Implemented resolved and not-relevant alert feedback.
- Added automatic polling: approximately five seconds while analysis is pending and 30 seconds while idle.
- Fixed a polling bug that could keep new submissions on the idle refresh interval.
- Implemented retry idempotency, paginated alerts, source-health states, connection errors and local cache isolation between demo identities.
- Preserved local-only automatic visit discovery and explicit confirmation before monitoring a domain.
- Rebuilt the compiled extension and added automated integration/browser tests.

## 3. Frontend structure

```text
sitewatch/
├── src/
│   ├── background.ts
│   ├── types.ts
│   ├── components/
│   │   └── shared.tsx
│   ├── screens/
│   │   ├── Dashboard.tsx
│   │   ├── Onboarding.tsx
│   │   └── Popup.tsx
│   └── services/
│       ├── siteWatch.ts
│       ├── backend.ts
│       ├── forgeClient.ts
│       ├── domain.ts
│       └── mockData.ts
├── public/manifest.json
├── tests/
├── dist/
├── package.json
└── README.md
```

| File | Responsibility |
|---|---|
| `src/services/siteWatch.ts` | Main UI-facing service; local persistence, identity, subscription and alert actions |
| `src/services/backend.ts` | Backend data adapter; snapshots, aliases, DTO mapping, idempotent batch submissions |
| `src/services/forgeClient.ts` | Typed HTTP client; authentication headers, request errors and 10-second timeout |
| `src/components/shared.tsx` | React provider, refresh scheduling, shared feedback and evidence display |
| `src/screens/` | Onboarding, dashboard, settings, watchlist, alerts and popup |
| `src/background.ts` | Optional local visit collection |
| `public/manifest.json` | Chrome extension permissions and entry points |
| `dist/` | Generated extension build; do not edit manually |

## 4. Frontend integration contract

**Local API:** `http://127.0.0.1:8000/v1`

**Demo authentication:** `Authorization: Bearer demo-a` or `Bearer demo-b`. These are fictional local test identities, not production authentication.

The frontend communicates with the backend through the following endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/v1/services/aliases` | Retrieve verified canonical domain mappings |
| GET | `/v1/watchlist` | Retrieve tracked websites using subscription IDs |
| POST | `/v1/watchlist/batch` | Add confirmed domains; provide origin and an idempotency key |
| GET | `/v1/checks/{id}` | Retrieve matching/analysis progress |
| GET | `/v1/alerts` | Retrieve the paginated alert inbox |
| PATCH | `/v1/alerts/{id}` | Mark resolved or not relevant |
| DELETE | `/v1/watchlist/{id}` | Remove a tracked domain using its subscription ID |

Example submission body:

```json
{
  "domains": ["notes.example"],
  "origin": "manual"
}
```

The frontend sends an `Idempotency-Key` header for this operation and preserves the key if the same submission is retried. Follow pagination via `next_cursor`. A new subscription may return HTTP 202 and a check ID; an existing subscription may return 200 and no check ID.

### Data flow

```mermaid
flowchart TD
    U[User confirms domain] --> UI[React frontend]
    UI --> S[SiteWatch service]
    S --> C[Typed API client]
    C --> API[Existing backend API]
    API --> C
    C --> S
    S --> UI
    UI -->|Poll pending checks and alerts| S
```

- The backend remains authoritative for watchlist subscriptions and alerts.
- Local storage contains UI preferences, local visit information and cached connected state.
- The frontend does not call the risk assessment agent or database directly.
- A refresh retrieves existing state; it does not initiate a new internet scan.
- The UI distinguishes pending, held, failed, stale and unavailable data; unknown severity is valid.
- Acknowledging an alert does not mean a security incident has been remediated. The backend currently has no alert-reopen endpoint.
- Refer to `backend/openapi.json`, `backend/HANDOFF.md`, and `sitewatch/README.md` before changing the client contract.

## 5. Privacy and security decisions

- Automatic tracking is optional and requires user consent and browser permission.
- Automatically discovered domains stay local until the user confirms monitoring.
- Only the normalized confirmed hostname, origin and necessary API metadata are transmitted. Full URLs, path/query data, visit timestamps, passwords, account flags and browsing history remain local.
- Switching identities and signing out clear the local connected cache; sign-out does not delete server subscriptions.
- Source health and evidence are displayed without implying that a user was personally breached or that a site is safe.
- The local host permission is limited to loopback; the client uses port 8000. The separate [account build](ACCOUNTS.md) targets an HTTPS API with Supabase login.

## 6. How to run

**Prerequisites:** Python 3.13 and Node.js 24 with npm are the reference versions in the backend setup documentation.

### Start the existing backend (PowerShell)

From the repository root:

```powershell
cd backend
& ".\Setup Demo.cmd"
# Setup is needed once.
$env:UI_ORIGIN = "http://localhost:5173"
& ".\Start Demo.cmd"
```

Keep this terminal running. Verify the backend at `http://127.0.0.1:8000/docs`.

### Run the frontend web preview

In a separate terminal from the repository root:

```powershell
cd sitewatch
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
```

Open `http://localhost:5173/dashboard.html`. Select `demo-a` in onboarding or in **Settings → Backend connection**. Set the backend's UI_ORIGIN to the exact web preview origin.

### Load the Chrome extension

1. Open `chrome://extensions/`.
2. Enable Developer mode and click Load unpacked.
3. Select `sitewatch/dist/`, not the parent folder.
4. Start the existing backend and connect using the demo identity.

The installed extension does not need a Vite server. Following source changes, run `npm.cmd run build` and reload the extension.

## 7. Test results

| Verification | Status |
|---|---|
| Service, mocked API and live backend integration tests | 19/19 passed |
| TypeScript and production build | Passed |
| Browser web workflow with running backend and fresh PostgreSQL demo database | Passed |
| Browser delayed-report regression | Passed; alert retrieved in approximately 5.4 seconds |
| Browser JavaScript errors in tested web workflows | None observed |
| Backend file integrity | All 62 original files unchanged |

The browser tests covered onboarding, domain submission and alias mapping, report/evidence display, automatic refresh, persistent feedback, account isolation, deletion, and the popup web preview.

**Limitations:** The installed extension's real Chrome permissions, active-tab discovery, service worker and chrome.storage behavior still require an actual Chrome smoke test. The local backend demo uses fictional incident fixtures and a simulated report producer; the separate real AI agent has not been verified end-to-end by these frontend tests.

### Repeat tests

From `sitewatch/`:

```powershell
npm.cmd test
npm.cmd run build
```

The default suite skips the live backend test. For live or browser verification, use a **fresh disposable local demo database**: these tests create and remove notes.example and switch identities. Do not run them against a teammate's existing data or production.

```powershell
$env:SITEWATCH_LIVE_TEST = "1"
npm.cmd test

# With backend and production preview on port 5173 running:
npx playwright install chromium
npm.cmd run test:browser
$env:SITEWATCH_DELAY_TEST = "1"
npm.cmd run test:browser
Remove-Item Env:SITEWATCH_DELAY_TEST
Remove-Item Env:SITEWATCH_LIVE_TEST
```

See the frontend README for exact browser-test configuration.

## 8. Remaining frontend work

| Priority | Task |
|---|---|
| P0 | Complete manual installed-extension test, including tabs permission, active-tab detection, local candidates and popup-to-dashboard navigation. |
| P0 | Rehearse the full demo with the team's current backend/agent integration; report API mismatches. |
| P1 | Validate account login, refresh and isolation against staging. See [ACCOUNTS.md](ACCOUNTS.md). |
| P2 | Implement notifications, configurable scheduling or CSV import UI only after corresponding requirements and interfaces are agreed. |

## 9. Instructions for developers and AI coding assistants

- Work within `sitewatch/`. Do not modify `backend/`, database migrations, or another teammate's agent implementation without explicit approval.
- Read the current frontend README, service layer, backend OpenAPI specification and API handoff before coding. Treat current source as authoritative.
- Use the existing client and shared service layer; do not duplicate APIs or introduce new endpoint names without agreement.
- Report API mismatches with the exact expected and actual response (redact secrets and private data). Coordinate interface changes instead of changing another component silently.
- Keep automatic discovery local and require confirmation. Never expose service secrets to the extension.
- Do not make tests pass by substituting fake success responses for real integration behavior. Preserve a clearly labeled separate offline fictional demo.
- Rebuild the generated extension after changes, run relevant tests and report any skipped or failed checks accurately.
- Stage only relevant frontend files. Verify the current Git branch and staged diff before committing. Do not overwrite another teammate's uncommitted changes.

```bash
git status
git branch --show-current
git add -A sitewatch/
git diff --cached --stat
git commit -m "Update SiteWatch frontend integration"
```

This document records the tested frontend baseline. Teammates should review the current checkout for later changes before modifying or merging.
