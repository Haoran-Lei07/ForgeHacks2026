# ForgeHacks · API handoff v1

Read your [frontend letter](handoff/Frontend.md) or [risk agent letter](handoff/AI-Agent.md) first. The [TypeScript client](extension/client.ts), [job schema](handoff/job.schema.json) and [report schema](handoff/report.schema.json) are ready for independent integration.

Use [OpenAPI](openapi.json) and the example [batch request](fixtures/batch.json), [batch result](fixtures/batch-response.json), [analysis job](fixtures/job.json) and [report](fixtures/report.json) to develop independently. Example UUIDs are illustrative. The database generates fresh identifiers at runtime.

## Frontend to backend

Send `Authorization: Bearer <access_token>` on every request. Local users are demo-a and demo-b. In PowerShell, use a fresh idempotency key for a new batch and reuse it for retries.

```powershell
$headers = @{Authorization='Bearer demo-a'; 'Idempotency-Key'=[guid]::NewGuid().ToString()}
$base = 'http://127.0.0.1:8000/v1'
$result = Invoke-RestMethod "$base/watchlist/batch" -Method Post -Headers $headers -ContentType application/json -InFile fixtures/batch.json
if ($result.check_id) { Invoke-RestMethod "$base/checks/$($result.check_id)" -Headers $headers }
Invoke-RestMethod "$base/alerts" -Headers $headers
```

| Endpoint | Contract |
| --- | --- |
| GET /v1/services/aliases | Verified host to canonical domain map. Custom watchlists stay private |
| GET /v1/watchlist | items, source_health and last_success_at. Coverage is mapped or exact_only |
| POST /v1/watchlist/batch | 1–100 domains and origin manual, csv or discovery. Keep the first normalized occurrence. rejected.index is zero-based |
| DELETE /v1/watchlist/{id} | 204. Confirm removal of related alerts first. Invalidates related response snapshots |
| GET /v1/checks/{id} | status, matched_count, pending_reports, held_reports and source health. Counts cover active subscriptions and reports published within 90 days before the addition. Matching can finish before analysis |
| GET /v1/alerts | Default limit 20, range 1–100. Pass next_cursor as cursor to continue. sources contains evidence snapshots |
| PATCH /v1/alerts/{id} | Send {"status":"resolved"} or {"status":"not_relevant"}. Returns id and status |

New subscriptions return 202. An all-existing batch returns 200 with a null check_id. A missing identity yields 401. Missing and other users' resources both yield 404. Reusing a key with different content yields 409. Malformed or wholly invalid batches yield 422. Invalid domains return an index and error code only. After 30 new batches per user in a minute expect 429. Recorded responses expire after 24 hours and are cleared by maintenance. Render data as plain text. Never submit raw CSV, history, passwords, recommendation reasons, model prompts or a user ID.

### Account Discovery runs on the device

Import [extension/discovery.ts](extension/discovery.ts). Ask for [optional permission](https://developer.chrome.com/docs/extensions/reference/api/permissions) on a user click. Query [Chrome History](https://developer.chrome.com/docs/extensions/reference/api/history) only when authorized.

```ts
const ok = await chrome.permissions.request({permissions: ["history"]})
if (!ok) return
const {signals, coverage} = await collectSignals(aliases)
const result = await discover(signals, watched, await ignoreStore(localUserKey).read(), aliases, {coverage})
```

Discovery always returns mode rules. It uses local dates, verified aliases and service-specific path rules. No model is called. Keep incomplete results labelled partial. complete_for_query only covers the query window. Keep manual entry available for permission_denied. On revocation, sign-out or user switch, discard temporary results. Keep ignore lists separate by local user. A owns production authentication, confirmation UI and additional reviewed path rules. The demo uses loopback and local identities only.

## AI Monitoring Agent in B

[forge/monitoring.py](forge/monitoring.py) handles service relevance. An explicit affected domain or verified alias can confirm a match. A mention alone stays under review. The optional MATCH_URL endpoint receives one public evidence object and up to five public candidate IDs and names. It receives no user identity or browsing history.

Return exactly id, decision, reason, evidence_id and quote as strings. Allowed pairs are review/product_mentioned and unrelated/explicit_exclusion. The agent checks the candidate, evidence ID, verbatim quote and product name. A missing model, invalid output or timeout leaves the candidate under review. Administrators can inspect forge.matches. Only verified structured matches can reach C.

## Risk Assessment Agent in C

B sends POST /internal/v1/analysis-jobs to the configured C_URL with a service bearer token and job_id as Idempotency-Key. Accept with 202 and a JSON object containing the same job_id, then call back asynchronously. Alternatively return 200 with the full report. A five-minute lease allows delayed responses. Retries use the original job ID, up to three retries after the initial attempt. Exhausted jobs stay failed for manual review.

C sends POST /internal/v1/analysis-results with the service token. Use schema_version 1.0, personal_exposure unknown and the current revision. Produce English claims, actions and title. Each claim must reference evidence IDs from the job. B checks structure and references. C verifies that the sources support the claims. Do not include new URLs, HTML, recipients or claims that an individual account was compromised.

Only verified reports with citations create alerts. Store unclear and rejected reports without sending. Identical callbacks return 200. Stale or conflicting reports return 409, unknown jobs 404 and invalid content or references 422.

The local endpoint below returns a fixed 200 response. It does not enqueue the sample job. Use runtime IDs for actual callbacks. The demo worker invokes the same simulator directly by default. Set FORGE_DEMO_C_PORT=8100 before launching demo.py to route new jobs to a separate service on 127.0.0.1. The [risk agent letter](handoff/AI-Agent.md) includes both delivery modes and the offline validator.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/internal/v1/analysis-jobs -Method Post -Headers @{Authorization='Bearer demo-c'} -ContentType application/json -InFile fixtures/job.json
```
