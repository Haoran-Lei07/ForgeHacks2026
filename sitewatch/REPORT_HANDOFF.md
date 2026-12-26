# SiteWatch report update · V4.1

The archive contains the complete sitewatch/ folder for the V3 repository, including the V4 account work and rebuilt local dist/. Keep the sibling shared/ directory. Review local changes before merging. For a fresh demo, run Setup SiteWatch.cmd and Start SiteWatch.cmd from the repository root and load sitewatch/dist in chrome://extensions. Reload an existing extension after a rebuild. The optional staging build is documented in ACCOUNTS.md.

## What to try

1. In a fresh local demo, add notes.example and open Alerts. Check the first step, reported findings, evidence and personal exposure message. Expand extra recommendations when present. Acknowledgement and feedback use the existing API.
2. Open tests/report/Notes-Preview.html directly in Chrome. This separate fictional report shows Moderate potential impact, email addresses exposed and passwords ruled out. Expand or collapse the action with Enter. Try the optional answers, Skip and Clear. Reload to discard choices.
3. For staging, repeat the extension checks in Windows Chrome. The automated service worker test timed out. Confirm account switching and token refresh against a configured staging project.

## API boundary for the next developer

Only the existing public client is used. GET /v1/alerts supplies the inbox. PATCH /v1/alerts/{id} handles feedback. No new endpoints or direct model calls were added.

| Current field | Frontend behavior | Still needed for richer reports |
| --- | --- | --- |
| report.status, watch_id | Include verified reports for matched subscriptions | Preserve server-side publication and authorization checks |
| report.severity, confidence, personal_exposure | Keep severity and confidence distinct. Personal exposure stays unknown | Confirm whether public severity represents the individual band |
| incident.data_classes, report.claims[].evidence_ids, sources[] | Show reported classes, claim references and source excerpts | Per-field verdicts, source ID, passage and quote for the same revision |
| report.actions[] | Show first text item and preserve remaining order in a disclosure | Stable IDs, first_action_id, priority, conditions, steps and citations |
| report.revision | Reset expanded steps on revision change | Confirm revision identifier and private guidance contract |

**Backend teammate** — Confirm the public projection and private answer operation, including how replies identify the authorized user and revision. Do not use feedback for private answers.

**Agent C teammate** — Supply a versioned sample with multiple urgent actions, conflicting findings and a changed rating. Confirm evidence references and conditional action fields.

**Frontend teammate** — Keep tests/report/ isolated. The adapter reads the native M6 fixture only. No draft enters app storage or the inbox. The sample contains no personalized result. Selections stay in component memory, and the reader, report and revision key resets that state. Keep the generic plan when personalization is unavailable. After a contract is agreed, ignore stale replies and test two readers. Risk history and conditional scenarios remain future work.

## Repeat checks

From sitewatch/ in PowerShell with Node.js 24 installed, run the following.

```powershell
npm.cmd ci
npm.cmd run build
npm.cmd test
node tests/report/build.mjs
npx.cmd playwright install chromium
node tests/report/check.cjs
```

The standard unit run skips the live API test unless the isolated demo integration environment is enabled. The preview test checks keyboard controls, a 320-pixel viewport, answer changes, reload, storage and network isolation. The demo integration run used simulated model responses. See ACCOUNTS.md for separate login checks.
