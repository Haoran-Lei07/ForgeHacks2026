# SiteWatch V4.1 · Frontend → Backend

25 December 2026 · For the backend owner and coding assistant

**Requested decision** — Confirm the public fields for richer verified reports and define how an authenticated reader can request private guidance. Please send a sanitized example response and a contract version before frontend integration.

## What the extension uses today

| Public interface | Frontend behavior |
| --- | --- |
| `GET /v1/alerts` | Reads `items` and follows `next_cursor`. Matches each alert’s `watch_id` to the reader’s subscriptions and displays only `report.status === "verified"`. Keep ownership and delivery checks on the server. |
| `PATCH /v1/alerts/{id}` | Sends `{"status":"resolved"}` or `{"status":"not_relevant"}`. This records feedback only. The incident assessment stays unchanged. |
| `report.actions` | Displays the first string prominently and keeps the rest in order. No priority is inferred. |
| `report.claims[].evidence_ids` | Matches IDs to `sources[].id`. The UI shows excerpts and uses approved source links. |
| `incident.data_classes`, `report.severity`, `report.confidence` | Displays reported classes, impact and confidence separately. Personal exposure stays unknown. |

The local demo uses fictional identities. The optional account build sends a Supabase bearer token to the configured HTTPS API. Staging still requires the API origin, matching project URL, public publishable key and working email confirmation. Keep service credentials on the server.

## Decisions needed for the next integration

1. **Versioning.** Preserve the existing string array for V4.1 clients. Please propose a versioned representation for structured actions, including stable IDs, first action ID, priority, conditions, steps, reasons, completion checks, remaining risk and citations. Confirm behavior when a plan is empty.
2. **Evidence.** Specify how each field verdict links to a source ID, one-based passage, exact quote and incident revision. Confirm how report and incident revisions relate. The client cannot derive a denial from an omitted data class.
3. **Private guidance.** Define the operation, authentication, request and response examples, clearing behavior and stale-revision errors. Bind the caller to an authorized alert and its trusted revision. Return only that reader’s plan. Keep answers out of URLs, logs, shared alerts, model input and caches. Feedback remains separate.
4. **Publication.** The current Agent C bridge holds mixed verdicts for review. The fictional Notes preview includes a password denial. Keep it out of the inbox. Coordinate any change in eligible findings with Agent C before changing the public contract.

## Acceptance checks to return

- [ ] Provide a versioned, sanitized verified alert with two ordered actions and an evidence reference that resolves against its sources.
- [ ] Show that a second user cannot access the first user’s alert or private plan, including through feedback.
- [ ] Demonstrate stale-revision handling, cleared answers and a service failure. The frontend will retain generic advice if private guidance is unavailable.
- [ ] Confirm the staging login and token refresh flow with a test account. Share configuration names and redacted results only.

## Verification and reference files

The local integration run passed 27 frontend tests and 44 backend tests. The web demo exercised Agent C with simulated model responses. Account tests used simulated authentication and API responses. Hosted sign-in remains unverified. The unpacked extension test timed out waiting for the service worker.

Compare `backend/forge/api.py` and `backend/forge/contracts.py` with `sitewatch/src/services/forgeClient.ts` and `sitewatch/src/services/backend.ts`. The separate `sitewatch/tests/report/fixture.json` represents native agent output. It is unsuitable as a public API response.
