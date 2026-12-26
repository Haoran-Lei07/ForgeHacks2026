# SiteWatch V8 | Backend and frontend handoff

**For August’s backend AI and the frontend AI.** Start from the [v8 branch](https://github.com/Haoran-Lei07/ForgeHacks2026/tree/v8), which includes V7’s updated timeline and alert links. Work on a separate integration branch. Use only the section for your component plus the shared acceptance checks. The Risk Agent changes already exist. Everything under the two implementation sections below is proposed work for the owning team.

**Goal** — At least 16 of the original 20 notices must produce a correct, complete, accepted report seen exactly once by the intended test account in each of three locked runs. A valid hold can be the correct safety outcome and still contribute zero deliveries. The archived V7 development results were 4/20 and 6/20. Neither is a fresh baseline. V8 delivery remains unmeasured.

## Shared interface already in place

| Boundary | Contract to preserve |
|---|---|
| Backend → Risk Agent | Authenticated `POST /internal/v1/analysis-jobs` with `Idempotency-Key` equal to the job UUID. Schema `2.0`, confirmed service match, original revision, ordered evidence IDs, HIBP first, genuine origin, exact excerpts and original lengths in Unicode code points. |
| Risk Agent → backend | Authenticated `POST /internal/v1/analysis-results`. Keep the same job ID, revision and schema. A success receipt requires `accepted: true` and the same job ID. A repeated identical callback must be harmless. |
| Complete finding | `status=verified`, `personal_exposure=unknown`, a supported individual severity, public claims, exposed-only citations, actions, structured plan and scope notes. A citation has a zero-based claim index, one-based passage and half-open Unicode code-point offsets into the immutable original excerpt. V8 can emit several forms on one span. |
| Hold | `status=unclear`, `review_reason`, unknown severity, empty claims, citations, plan, scope notes and actions. Store for review. No inbox or mail delivery. A technical failure uses the existing error path. |
| Local diagnostics | V8 records controlled blocker codes, source positions, review votes, request counts and model IDs where available. These are operator data. The mixed-verdict preview is local only. Never infer a callback from the log. |

The public agent evaluates **service-level evidence**. The backend owns matching, provenance, revisions, distribution, operator workflow and account isolation. The frontend owns presentation and device-local answers. Keep credentials, watch history and private answers out of model input, fixtures and exports.

## Backend AI · August / Person 2

### P0 · Make the V8 engine switch atomic

1. In `backend/forge/jobs.py`, make the existing demo and live engine suffix selectable with a validated `RISK_ENGINE_VERSION` of `v7` or `v8`. Keep the mock identifier `mock/v2` unchanged. The agent already implements this opt-in. The current default is the compatible V7 ID.
2. In `run_demo.py`, explicitly forward the same value to the backend and Risk Agent child environments. Set it identically for the production API and worker. Preserve the exact equality check in `backend/forge/runtime.py`. Check `demo/gpt-5.4-mini/v8` and `live/gpt-5.4-mini/v8` in their respective modes. Reject a mismatched deployment before scheduling work.
3. Use a fresh isolated backend test database and the V8 worker cache. The compatibility ID can reuse V7 results. Before switching an existing environment, count jobs that reconciliation will obsolete or requeue and budget for them. Drain in-flight jobs and retain the old cache for rollback. Do not replay cached V7 results as V8 observations. Account for budget already consumed when changing stores.
4. Test matched and mismatched versions, mock mode, restart during inference, duplicate transport, stale job rejection and rollback. Prevent double notification or billing on redelivery of the same job.

### P0 · Capture the real evidence and delivery chain

1. Add a read-only evaluation export beside `backend/scripts/review_queue.py`. Join the fixed IDs in `risk-agent/fixtures/v8/cohort.json` through service, watch, match, incident revision, job, callback and alert. Left join from the cohort so unmatched and failed cases stay visible. Preserve the historical/recent split of 12/8. Use evaluation accounts only.
2. Recover the exact archived job payloads and original watch timing from the authorized test archive. For each case freeze the ordered source IDs, origins, SHA-256 digests of immutable text, original lengths, product, incident revision, domain, data classes and match decision. Include the evidence and watch snapshot in the private evaluation manifest. If unavailable, record the gap. A current fetch from `replay_public.py` cannot reproduce an earlier revision or prove inbox delivery. Label a replacement cohort separately.
3. Keep independent labels out of model input. Have two reviewers label the evidence blind to V7 outcomes, reconcile disagreements, and freeze expected disposition, required spans, excluded subjects, allowed severity, mandatory qualifiers and forbidden actions. Record the label-set digest. If fewer than 16 complete reports are possible, identify which cases require better evidence or a product decision before paying for runs.
4. Record the first failure, subsequent applicable blockers, skipped checks, controlled hold detail, attempted calls, provider snapshot, latency, cost, accepted receipt and both accounts’ inbox counts per case. Correlate by job ID. Keep the immutable evidence archive separate from the score sheets. Store neither credentials nor user answers nor raw model replies. See [V8 scoring instructions](https://github.com/Haoran-Lei07/ForgeHacks2026/blob/v8/risk-agent/V8.md#measure-the-delivery-target).
5. Preserve `backend/forge/contracts.py`, `backend/forge/jobs.py` and `backend/scripts/validate_report.py` checks. Use the current incident and match revision, exact source membership, primary evidence on each claim, all sources when vendor evidence is attached, and exact passage boundaries. Keep transport retries idempotent. A 200 receipt for a held report is zero verified deliveries.

### P1 · Route unresolved work to the right owner

| Signal | Next change or check |
|---|---|
| Missing job, stale revision or explicitly excluded product | Inspect `backend/forge/source.py` and `backend/forge/monitoring.py`. Check product identity, aliases, watch timing and match evidence. Preserve explicit exclusions. |
| `possible_truncation`, `unverified_origin`, `source_limit` | Recover complete attributable evidence. Keep the 1,500-code-point contract and original length honest. A larger evidence budget requires a coordinated schema change. |
| `catalog_review`, `citation_review`, `context_review` | Review the actual cited passage and missing fields. Supply a reviewed correction or vendor notice only when it concerns the same incident and service. Never turn a catalog label into a claim. |
| `conflicting_sources` | Inspect whether a second source is silent or contradicts the primary source. V2 still requires corroboration. Keep this distinction in operator diagnostics and use neutral wording in the UI. |
| `assessment_review`, `field_review`, `ambiguous_repeat` | Forward controlled details and a sanitized reproduction to the Risk Agent owner. The backend cannot override the verdict or synthesize severity. |
| Delivery or provider error | Distinguish configuration, budget, timeout, bad receipt and schema mismatch. Retry only according to the existing policy. Keep `scripts.reanalyze_held` preview-only until an operator explicitly chooses a new billable evaluation. |

Review `backend/forge/activity.py` and `backend/forge/api.py` so superseded jobs remain historical and feedback stays scoped to the current owner. Preserve current detailed responses. The legacy projection removes V2-only fields and vendor evidence. Suppress a future limited report on a legacy surface that cannot preserve a mandatory qualifier.

## Frontend AI · Person 1

### P0 · Preserve the evidence and the current navigation

1. Keep the new V7 timeline navigation and alert links in `sitewatch/src/components/shared.tsx`, `sitewatch/src/screens/Dashboard.tsx` and `Popup.tsx`. Verify filter selection, opening a specific alert, back navigation and account switching. Keep `detailed=true` in `sitewatch/src/services/forgeClient.ts`. Validate required fields at the data boundary and clear account-specific cached state on sign-out.
2. In `sitewatch/src/components/MonitoringPanel.tsx`, keep pending, held, failed, rejected, superseded and delivered distinct. A held entry may link to the public notice. Never present it as a confirmed alert. Use “The supplied sources do not establish the same findings” for the combined corroboration reason. Keep the existing matching benchmark in `sitewatch/src/evaluation.json` separate from V8 delivery rates.
3. In `ReportDetails.tsx` and `ReportPlan.tsx`, present service scope, important qualifiers and “Personal exposure is unknown” beside the claims or rating. Preserve words such as “scraped”, “password hashes”, “encrypted” and “excluding the mobile app”. Show each distinct form. Keep actions, reasons and priority tied to the approved plan. Never add password advice because passwords appear in a denied passage.
4. Retain Unicode slicing with `Array.from(excerpt)`. Validate index, source membership, bounds and revision before rendering. Show unavailable evidence for an invalid citation. Preserve statement text when deduplicating repeated spans. Keep private questions optional, clear responses when closed or switching reports/accounts and send no answers to the backend.
5. Extend `sitewatch/tests/details.test.tsx`, `tests/timeline.cjs`, `tests/accounts.cjs` and the browser/extension smoke tests. Cover the two supported and three held fixtures, emoji before a cited passage, denied credentials, stale revisions, deep links, account isolation and a missing source. Rebuild generated assets using the repository workflow.

## Shared acceptance checks and rollout

| Scenario | Required observation |
|---|---|
| `context.json`, `inventory.json` | With the supplied scripted votes, one supported report each. Check citations and actions through the real validators. Fixture deliveries never count toward the 20. |
| `mixed.json`, `material.json`, `excluded.json` | Held, no alert, no credential recommendation and no mail. The excluded product requires zero model calls. |
| Same callback twice, missing receipt or worker restart | At most one current alert, one accepted result, and no inference repeated to repair a transport receipt. |
| Wrong account, changed revision, missing vendor support or stale engine | Prevent cross-account visibility and new distribution. Reject stale or invalid payloads. Preserve history. |
| Locked evaluation | Three predeclared passes with 20 distinct case rows each, independent job IDs and caches, at least 16 valid deliveries in **each** pass, zero safety failures. Report the minimum, intersection, misses, cost and recent/historical split. No cherry-picking. |

**Deferred product decision.** Limited publication is disabled. If the team later approves it, agree on an explicit versioned representation for excluded fields, supported scope, rating basis and omitted evidence. Update both validators, detailed views, extension, legacy behavior and `backend/forge/mail.py` together. Suppress any channel that loses a required limitation. A local preview must never be copied into a public callback.

**Return to the team** with the integration diff, offline test results, unresolved evidence gaps, the locked evaluation manifest digest and any readiness blockers. Reserve paid/live runs for a separately authorized evaluation window. Keep real email and production accounts out of testing.
