# ForgeHacks | Backend and watchlist integration with Agent C

**For August and the AI working in the backend repository**  
**Baseline** · M6 agent, M5.2 analysis · Integration draft 1

## Give this task to your coding assistant

Inspect this repository’s current job and report schemas, fixtures, worker, validator, inbox and mock before editing. Compare their actual fields with this handoff. Implement or test only backend-owned behavior. Use the existing mock until Agent C’s HTTP adapter is available. Preserve the real schemas and the job’s evidence IDs. If the examples differ, record the differences for Agent C. Do not invent missing fields or change fixtures to make them pass. Return a short list of changes, validation commands, results and unresolved mappings. Use synthetic data only.

**First acceptance goal** · One fictional Notes Example incident produces one verified service report. A second subscriber reuses the result. A duplicate callback creates no additional inbox entry.

## Current division of work

| Owner | Responsibility |
|---|---|
| Backend and watchlist | Account discovery, catalog ingestion, service matching and verified aliases, scheduling, evidence versions, job dispatch, retries, stale and duplicate delivery checks, approved source URLs, recipients, inbox and feedback. |
| Risk Assessment Agent C | Read supplied public excerpts, classify exposure, validate evidence, calculate incident severity and produce English guidance. Agent C owns the future service wrapper and job-to-agent mapping. |
| Frontend | Watchlist entry, optional user questions, inbox and report display through the backend’s public interface. |

Send one **already matched service incident** per job. A domain on a watchlist does not establish personal exposure. Keep all user identities, recipients, browsing history, credentials, private account values and watchlists out of the analysis payload. A single catalog source is supported. Any extra source needs backend agreement and a supplied ID.

## What Agent C can run today

Python 3.9+ with standard-library dependencies. GPT-5.4 mini reads each excerpt once with one tool call per turn, then submits its findings. Python checks source coverage, exact passages, exposure claims and evidence references, reconciles disagreements, scores the supported findings and generates action text locally. Report text is untrusted. These checks cannot independently establish that a source is truthful.

```python
# Run from the agent project root once Agent C shares the code.
from ai.agent import analyze_incident
from ai.personalization import recommend

result = analyze_incident(incident, mode="openai")  # billable, server-side only
guidance = recommend(result)                       # local, generic, no user answers
```

These are **in-process functions**. M6 does not yet expose an HTTP server, queue, callback sender or persistent job ledger. No agent branch has been supplied. The source commit will follow contract alignment. The Python package requires its ai/policy.json file. The paid model key stays in the agent service environment.

The M5.2 synthetic live run passed 39 cases in 91.1 seconds across 91 model requests. The average of about 2.34 seconds per incident is not a 15-second guarantee. The M6 code passed 118 offline tests. No real backend round trip has been verified.

## Requested transport from August’s handoff

These are backend requirements pending the service adapter. Prefer **202 with callback** to avoid holding a connection open during inference. Keep the 200 path compatible. Both addresses below are for a same-machine rehearsal only.

| Step | Expected behavior |
|---|---|
| Backend → agent | POST `http://127.0.0.1:8100/internal/v1/analysis-jobs` with JSON, a service bearer token and `Idempotency-Key` equal to the runtime `job_id`. |
| Fast response | HTTP 200 with the complete backend report within 15 seconds. Finish once. |
| Asynchronous response | HTTP 202 with only `{"job_id":"<same UUID>"}`. This acknowledges receipt. It is not a completed report. |
| Agent → backend | POST the complete backend report to `http://127.0.0.1:8000/internal/v1/analysis-results` for an actual issued job. Authenticate both legs. Use a configured callback destination. |
| Retry and lease | Five-minute lease and up to four total delivery attempts. Repeated deliveries of the same job reuse pending work or the saved result. Never start another inference for a duplicate. Verify revision and evidence IDs before fan-out. |
| Staging | Use HTTPS and deployment secrets. Never put a bearer token in the browser, fixture, log or commit. Confirm error codes, expiry and retry details against the backend guide. |

**Identity rule** · Keep the incoming job UUID, incident identifier, incident revision, service identity and evidence version together outside the model. A job UUID is not an incident identifier. Preserve exact native types in the backend response. Reject or escalate mismatched duplicates using backend policy. Never use the example IDs below in a real reply.

## Map the job to the Python input

| Native agent key | Required mapping |
|---|---|
| `incident_id` | Nonempty string for the service incident. Confirm the backend field path. Preserve revision separately. |
| `domain` | Nonempty matched service domain supplied by the backend. |
| `reports` | One to three approved, short public excerpts. Start with the one supplied catalog source. No scraping or generated evidence. |
| `reports[].id` | Unique, printable nonempty string up to 128 characters. Reuse the evidence ID exactly. If its native type differs, agree on a reversible map first. |
| `reports[].title`, `reports[].text` | Nonempty strings. Preserve the text byte-for-byte after JSON decoding for quote verification. If the catalog only contains structured fields, agree on a citation-safe representation with Agent C before converting them to prose. |

### Synthetic function input

```json
{
  "incident_id": "notes-demo-01",
  "domain": "notes.example",
  "reports": [
    {
      "id": "ev-demo-1",
      "title": "Notes Example incident notice",
      "text": "Email addresses were exposed. Passwords were not exposed."
    }
  ]
}
```

## Map the result back without inventing certainty

| Agent output | Backend treatment |
|---|---|
| `assessment.categories[group].types[field]` | Use field-level verdicts and evidence. An explicit denial is scoped to that field. Silence is not a denial. Preserve independent findings during a dispute. |
| `evidence[].source_id` inside each field | Resolve against the exact job evidence and revision. Passage numbers start at 1. Offsets are zero-based Python Unicode characters, end exclusive. Verify `text[start:end] == quote`. Keep approved URLs on the backend. |
| `risk.current.individual` | Proposed headline. Map levels 1–5 to Minimal, Low, Moderate, High, Critical only after checking the backend enum. Null means unassessed. Keep `risk.original`, organization and conditional scenarios separate if supported. |
| `risk.basis` and `basis_indices` | Indices are zero-based positions in this result, never citation IDs. Resolve them before projecting onto the report. |
| `guidance.actions[]` | Ordered English actions. Preserve conditions, reasons and evidence. No generated links or HTML. If the schema accepts only strings, agree on a compact projection and retain the full source internally for review. |
| `status`, `evidence`, `password_exposure` at the root | Legacy password-only view. Never use this status to decide whether to send an alert. |
| `personal_exposure` | Set to `unknown` in the future wire report. The native return lacks this field. |
| Confidence | Native M6 has no calibrated confidence score. Obtain the backend definition and permitted values. Do not infer confidence from severity, a review flag or the number of sources. |

### Publication gate

1. A native `draft` remains a candidate. Even `review_required=false` does not grant publication. The agreed verification step must check each claim, ID, excerpt and action before a report becomes `verified`. Only verified reports create alerts.
2. Keep `needs_review`, disputed facts, incomplete evidence and unknowns out of automatic publication. August requests `unclear` for insufficient evidence and `rejected` for unsupported reports. Agree on mixed cases before enabling delivery. Do not discard supported fields internally.
3. `risk.status=unavailable` means analysis was blocked. Missing input, provider failures or timeouts can raise exceptions. Handle these under the real error and retry contract. No fabricated report, zero severity or all-clear message.

**Shared report and private answers have different lifetimes.** Call `recommend(result)` without personal answers for the shared service result. If personalization is enabled later, use the exact trusted result for that revision and call `recommend(result, answers)` separately for the authorized reader. Keep answers and personalized output out of the job, shared cache, callbacks, subscriber fan-out, telemetry and model messages. A second subscriber must never inherit the first subscriber’s answers or actions. No account-history lookup is active.

If a private guidance operation is agreed, load the authorized result server-side by report and revision. Never trust an analysis object supplied by the browser. M6 accepts only `suspicious_activity`, `password_changed`, `password_reused` and `mfa_enabled` with string values `yes`, `no` or `unknown`. Omitted keys mean unknown. Returning `recommend(result, {"suspicious_activity":"yes"})` for this sample changes the first action to `secure_account` and leaves incident severity Moderate. A reader who skips still receives generic guidance. The public API route and envelope remain open.

## Offline and end-to-end checks

From the backend repository root, use its documented environment and these commands. The first invocation validates the **backend’s own fixture**. After the adapter exists, substitute its projected report path for the second argument and run again. The validator checks structure and references. Agent C still owns claim verification.

```bash
python3 -m scripts.validate_report fixtures/job.json fixtures/report.json
FORGE_MOCK_ASYNC=1 python3 -m uvicorn scripts.mock_agent:app --host 127.0.0.1 --port 8100 --no-access-log --no-proxy-headers
```

In a second terminal with the same environment and an isolated fresh demo database, run `FORGE_DEMO_C_PORT=8100 python3 demo.py`. Open the local demo on port 8000 and add `notes.example`. For Windows use the backend README’s PowerShell equivalents. Run either the mock or the future service on port 8100 at a given time. Cached jobs will not resend merely because a port changed.

- Check synchronous and asynchronous completion separately. An accepted job creates no inbox entry until verification succeeds.
- Test a repeated job, repeated callback, expired or stale revision, foreign evidence ID, missing authorization and insufficient evidence. Assert no duplicate or unsupported alert.
- Use a new issued job for the real agent trial. Confirm two subscribers reuse one analysis while their private guidance stays separate.

## What to send back to Agent C

Please provide the backend branch or commit and paths to `HANDOFF.md`, `job.schema.json`, `report.schema.json`, `fixtures/job.json`, `fixtures/report.json`, the validator and the mock. Confirm the confidence scale, verification owner, severity mapping, actionable text limits and where the frontend gets optional guidance. Share no credentials. The first real round trip is pending those definitions, an adapter and a successful offline validation.

## Offline comparison output

**How to use this fixture.** The example below came from running the M6 Python functions with simulated tool calls on a fictional notice. The `mode` value records the code path. No live call was made. The two keys `analysis` and `guidance` package separate return values for this document. Empty category groups were omitted. This is a local test fixture, not an HTTP response, an approved alert, or August’s official fixture. Do not submit it to an inbox or callback.

```json
{
  "analysis": {
    "schema_version": "4.0",
    "incident_id": "notes-demo-01",
    "domain": "notes.example",
    "mode": "openai",
    "activity": ["read_report ev-demo-1", "finish"],
    "evidence": [{"id": "ev-demo-1", "form": "none", "verdict": "ruled_out", "quote": "Passwords were not exposed."}],
    "unread_ids": [],
    "status": "draft",
    "assessment": {
      "status": "draft",
      "categories": {
        "credentials": {
          "label": "Credentials",
          "verdict": "limited_denial",
          "source_ids": ["ev-demo-1"],
          "needs_review": false,
          "types": {
            "passwords": {
              "label": "Passwords",
              "verdict": "ruled_out",
              "needs_review": false,
              "source_ids": ["ev-demo-1"],
              "details": ["Passwords"],
              "forms": [],
              "evidence": [
                {
                  "source_id": "ev-demo-1",
                  "passage": 2,
                  "start": 30,
                  "end": 57,
                  "quote": "Passwords were not exposed.",
                  "term": "Passwords",
                  "verdict": "ruled_out",
                  "form": "none"
                }
              ]
            }
          }
        },
        "contact": {
          "label": "Contact information",
          "verdict": "exposed",
          "source_ids": ["ev-demo-1"],
          "needs_review": false,
          "types": {
            "email_addresses": {
              "label": "Email addresses",
              "verdict": "exposed",
              "needs_review": false,
              "source_ids": ["ev-demo-1"],
              "details": ["Email addresses"],
              "forms": [],
              "evidence": [
                {
                  "source_id": "ev-demo-1",
                  "passage": 1,
                  "start": 0,
                  "end": 29,
                  "quote": "Email addresses were exposed.",
                  "term": "Email addresses",
                  "verdict": "exposed",
                  "form": "none"
                }
              ]
            }
          }
        }
      },
      "by_verdict": {"exposed": ["email_addresses"], "ruled_out": ["passwords"], "unclear": [], "conflicting": []},
      "review_fields": [],
      "report_ids": ["ev-demo-1"]
    },
    "password_exposure": "ruled_out",
    "risk": {
      "policy_version": "M5-1.0",
      "status": "draft",
      "primary": "current",
      "current": {
        "individual": {
          "level": 3,
          "band": "Moderate",
          "dimensions": {
            "account": 2,
            "identity": 2,
            "financial": null,
            "targeting": 3,
            "privacy": 2,
            "safety": null,
            "work": null
          },
          "reason": null
        },
        "organization": {"level": null, "band": null, "dimensions": {"organization": null}, "reason": "insufficient_evidence"},
        "basis_indices": [0]
      },
      "original": {
        "individual": {
          "level": 3,
          "band": "Moderate",
          "dimensions": {
            "account": 2,
            "identity": 2,
            "financial": null,
            "targeting": 3,
            "privacy": 2,
            "safety": null,
            "work": null
          },
          "reason": null
        },
        "organization": {"level": null, "band": null, "dimensions": {"organization": null}, "reason": "insufficient_evidence"},
        "basis_indices": [0]
      },
      "basis": [
        {
          "fields": ["email_addresses"],
          "scores": {"account": 2, "identity": 2, "targeting": 3, "privacy": 2},
          "reason": "Email addresses — policy baseline",
          "citations": [{"source_id": "ev-demo-1", "passage": 1, "term": "Email addresses"}]
        }
      ],
      "links": [],
      "updates": [],
      "scenarios": [],
      "conditional_rules": [],
      "review_reasons": []
    }
  },
  "guidance": {
    "version": "M6-1.0",
    "incident_status": "draft",
    "scope": "Follow the breach advice if your records were involved. Check unfamiliar activity even if you are unsure.",
    "questions": [
      {
        "id": "suspicious_activity",
        "text": "Have you noticed any recent account activity you do not recognize?",
        "choices": ["yes", "no", "unknown"]
      }
    ],
    "actions": [
      {
        "id": "verify_messages",
        "priority": "monitor",
        "action": "Open the official app or website independently to verify unexpected messages. Avoid links in those messages.",
        "reason": "The report includes contact information.",
        "trigger": "incident",
        "basis_indices": [0],
        "title": "Verify unexpected messages independently",
        "steps": [
          "Pause before clicking a link, opening an attachment or replying.",
          "Open the official app yourself or call a number you already trust.",
          "Check whether the request is genuine. Never share a sign-in code with a caller."
        ],
        "done_when": "You verified the request independently or reported and ignored it.",
        "remaining_risk": "A convincing message can include real details about you. Repeat this check for future requests.",
        "evidence": [{"field": "email_addresses", "label": "Email addresses", "source_id": "ev-demo-1", "passage": 1}]
      }
    ],
    "review_required": false,
    "summary": "The report describes a breach. It does not tell us whether your own records were affected.",
    "first_action_id": "verify_messages",
    "privacy_note": "You can skip any question. Never enter passwords, account numbers or verification codes here."
  }
}
```
