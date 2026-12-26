# SiteWatch V4.1 · Frontend → Agent C

25 December 2026 · For the risk-agent owner and coding assistant

**Requested deliverable** — Send a pair of versioned fictional test cases with expected bridge outcomes. One should produce a verified public report. The other should exercise a mixed verdict and remain under review under the current rules. Include the exact source text and native guidance for both.

## What the frontend implemented

The live inbox receives reports through the backend. It displays the first supplied action prominently, preserves subsequent order and shows claim references, source excerpts, confidence and unknown personal exposure. It never calls Agent C or the model directly.

Open `sitewatch/tests/report/Notes-Preview.html` in Chrome to see the isolated M6 example. It shows Moderate potential impact, email addresses exposed in passage 1 and passwords ruled out in passage 2. The monitor action explains how to verify unexpected messages. The optional question supports Yes, No, I’m not sure, Skip and Clear. Answers stay in page memory and the general advice remains unchanged.

## Where the current bridge changes the result

| Native result | Current bridge and frontend consequence |
| --- | --- |
| Individual risk levels 1–5 | `risk-agent/bridge.py` maps them to low, low, medium, high and critical. The public client cannot distinguish Minimal from Low. |
| A ruled-out, unclear or conflicting finding | The bridge’s field check holds the report for review. The preview’s password finding therefore cannot be assumed to appear in a verified inbox report. |
| Review reasons or conditional scenarios | The bridge holds these for review. The frontend does not promote a draft or hypothetical risk to an alert. |
| Structured `guidance.actions` | The bridge sends action text in order. IDs, priorities, steps and field-level citation details are absent from the public action list. |

## Please confirm with the backend owner

1. Does the first exported action always match `first_action_id`? Send one fixture with multiple urgent actions and one with a null first action. Specify expected order and which titles should remain visible.
2. For each finding, include the field key, verdict, source ID, passage number, exact quote and revision. Include a missing citation case and the expected review outcome. Keep approved URL ownership with the backend.
3. Supply paired generic and private outputs for the same trusted Notes revision. For `{"suspicious_activity":"yes"}`, confirm whether the expected first action remains `secure_account` with trigger `user_report`. The service rating should stay Moderate, the cause unknown and password exposure unchanged.
4. Confirm how skipped, unknown, changed and cleared answers affect guidance. Keep personal answers out of shared jobs, callbacks and model messages. A second reader must receive the original general plan. Coordinate the private operation with the backend owner.

## What was tested

The preview checks cover exact quote offsets, citation mismatch, unavailable ratings, organization-only risk, conflicting findings, empty plans and escaped source titles. Browser checks covered a 320-pixel viewport, keyboard navigation, changing and clearing answers, reload and absence of network requests. The demo invoked Agent C with simulated model responses. Live model accuracy and personalized server responses remain unverified.

To reproduce from `sitewatch/` after installing Node.js 24, run in PowerShell.

```powershell
npm.cmd ci
npm.cmd test
node tests/report/build.mjs
npx.cmd playwright install chromium
node tests/report/check.cjs
```

See `tests/report/adapter.ts`, `tests/report/Preview.tsx` and `tests/report/report.test.tsx` for the current fixture mapping. Reply with the test inputs, expected native outputs, expected bridge disposition and any changes to the M6 field names. No live credentials are needed.
