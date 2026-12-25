# Frontend handoff · Forge Hacks 2026

Hi A,

I reviewed the SiteWatch React extension on `feature/frontend`. Can we start with one confirmed manual addition in the Vite dashboard? I suggest wiring the backend through `sitewatch/src/services/siteWatch.ts` and keeping the existing fictional demo available separately. The backend lives in `backend/` on `feature/backend`.

## What you can use today

- [TypeScript client](../extension/client.ts) covers all seven user endpoints. It uses fetch and takes a token callback. You can copy that file into your app without installing a framework. The [API guide](../HANDOFF.md) and [OpenAPI](../openapi.json) describe the same interface for other stacks.
- [Discovery](../extension/discovery.ts) ranks suggested services locally. The [sample page](../extension/page.ts) shows confirmation, a watchlist, the inbox and feedback. The extension can request optional history access. A regular web page can use the sample or manual entry.
- The backend handles domain normalization, aliases, duplicate requests, recent matches, queues, report validation and user isolation. The demo uses two local identities, fictional incidents and a simulated risk report. Hosted sign-in and the final UI still need integration.

## First handoff

From `backend/`, follow the [clean install](../README.md#install-on-a-clean-machine) once. Before launching the demo on your machine, set your exact Vite origin in the same PowerShell window. Change the port or hostname to match the address bar. Each teammate runs their own localhost.

```powershell
$env:UI_ORIGIN = "http://localhost:5173"
.\.venv\Scripts\python.exe demo.py
```

Try this on a fresh demo database. Call **add** only after explicit confirmation. Keep the same key if you retry that submission.

```ts
import { createForgeClient } from "./client"

const api = createForgeClient("http://127.0.0.1:8000", () => "demo-a")
const key = crypto.randomUUID()
const batch = await api.add(["notes.example"], "manual", key)
if (batch.check_id) {
  const check = await api.check(batch.check_id)
  // Poll with a short delay and a timeout while analysis is pending.
}
const inbox = await api.alerts()
```

A new addition returns 202. A repeat may return 200 with no check ID. A completed check can still have pending reports. Refresh the inbox when the report is ready. You should see one Notes Example notice with a citation and unknown personal exposure. Mark it resolved, switch to demo-b and confirm that user cannot see demo-a’s alert. If the two accounts already have alerts, compare their feedback states.

## Mapping to SiteWatch

| Current frontend | First integration |
| --- | --- |
| addSite and deleteSites | Submit only confirmed domains. Keep the returned watch ID for deletion. Keep recordVisit and visitHistory on the device. |
| runCheck | Refresh the watchlist and inbox. A new batch can trigger a backfill. Refreshing an existing domain does not force a new source scan. |
| getIncidents | Map alert.id, service.domain, incident.occurred_on and incident.published_at. Read citations from sources by evidence ID. Allow unknown severity. |
| markResolved | Send resolved or not_relevant. The current API has no reopen action. Keep acknowledgement distinct from incident closure. |

The current MV3 manifest has no network host permission. Start in the Vite preview. For the extension, agree on the exact API host and consent flow before adding permissions. Keep the automatic tabs collection local.

## What I need you to finish

1. Wire sign-in, watchlist, add/remove confirmation, polling, inbox, citation display and feedback into your app. In staging, pass a fresh Supabase access token to the client. Keep server keys out of the browser.
2. Show pending, held, empty, unavailable and stale states separately. Render report text as text. Display evidence from the supplied sources and credit Have I Been Pwned when using live data. Never imply a specific person was breached.
3. If you support CSV, extract only confirmed domains locally. For an extension, keep permission prompts, ignored suggestions and sign-out cleanup on the device. Never submit raw history, passwords, CSV rows or account IDs.

## Please reply with your current approach

- Is siteWatch.ts still your service layer? What has changed since the frontend branch, and how are you handling manual versus automatic tracking?
- What exact local origin and authentication flow do you use? How would you like to handle unknown severity and reopening an alert?
- Could you share one sanitized example of your existing API shape, any mismatches with v1, and the first time you can try the flow together?

I’ll handle backend changes we agree on. Please send the HTTP status and a redacted response for any blocker. Leave tokens and personal data out.

Thanks,
August · Backend
