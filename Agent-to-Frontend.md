# ForgeHacks | Frontend, user input and report handoff from Agent C

**For the frontend teammate and the AI working in the frontend repository**  
**Baseline** · M6 agent, M5.2 analysis · Integration draft 1

## Give this task to your coding assistant

Inspect the app’s actual inbox, report view, forms, accessibility conventions, API client and test setup. Work only on frontend-owned code. Build an adapter and tests using the fictional fixture at the end of this file. Compare the real public backend response with this fixture before wiring it in. List missing fields and proposed mappings for the team. Reuse the app’s language, framework and design system. Keep mocks out of production. Do not create a second scoring engine, call OpenAI, expose internal service credentials or invent live API routes.

**First acceptance goal** · Render a single fictional Notes Example report, distinguish the service incident from personal exposure, show one clear next step and let the reader skip every optional question.

## Who owns the data

| Component | Responsibility |
|---|---|
| Frontend | Watchlist entry, answer controls, accessible presentation, loading and error states, report details and feedback controls. |
| Backend and watchlist | Resolve domains, match incidents, own subscriber access, evidence URLs, verification state, inbox delivery, revisions and feedback. It provides the public API contract. |
| Agent C | Analyze approved public evidence, score potential harm and return an ordered action plan. Private answer changes reuse the trusted assessment without another model call. |

**Connection boundary** · Use only the backend’s documented user-facing API. The internal analysis-job and callback endpoints belong to services. There is no browser-to-agent API. The public inbox, feedback and personalization route names and payloads are pending confirmation. Use an isolated fixture until they are available. Never store a private service token or model key in client code.

## What the reader should understand in ten seconds

Show the service name, what the report establishes, what remains unknown and what to do first. A watchlist match does not prove the reader had an account or that their records were exposed. Keep personal exposure unknown. Avoid claims such as “your password leaked” or “you are safe.”

### Example for an isolated preview

> **Notes Example · Moderate potential impact**  
> The notice says email addresses were exposed and passwords were not. We don’t know whether your own records were involved.  
> **Verify unexpected messages independently**  
> If a message asks you to act, open the official app yourself to check the request.  
> **Source** · Notes Example incident notice, passage 1 for email and passage 2 for passwords.

This is preview copy for a fictional service. The fixture is a draft. Render it only in a clearly labelled test state. A real inbox alert requires the backend’s verified publication state. Do not create a password-change warning from this example.

## Reading the fixture

The paths below are **native agent paths inside a local test wrapper**. They are mapping targets for your adapter. Ask August which fields survive the public projection.

| Path | Display behavior |
|---|---|
| `analysis.domain` | Show the service identity provided by the backend. Treat domains and source text as untrusted plain text. |
| `analysis.assessment.categories[group].types[field]` | Use each field’s label, verdict and evidence. Iterate by key. Omit empty groups and avoid broad claims based on group verdicts. |
| `analysis.assessment.by_verdict` | Summarize exposed, ruled out, unclear and conflicting findings separately. Missing types are unmentioned. A denial about one type says nothing about others. |
| `analysis.risk.current.individual.band` | Main incident rating for potential harm to people. Pair the label with text. This is not a personal probability or a confidence score. |
| `analysis.risk.original.individual`, `analysis.risk.updates` | If the original rating differs, explain what changed. Only updates with `applied=true` changed the assessment. Earlier harm may remain unresolved. |
| `analysis.risk.current.organization` | Separate organizational impact. It must never replace the rating for people. |
| `analysis.risk.scenarios` | Place conditional outcomes under “What could change”. Preserve the assumption and affected fields. Never turn a hypothetical into the main rating. |
| `analysis.risk.review_reasons`, `guidance.review_required` | Signal unresolved details. Use plain language rather than internal codes. These are separate from backend publication status. |
| `guidance.summary`, `guidance.scope` | Keep uncertainty and conditions visible before actions. Avoid repeating the same sentence twice. |
| `guidance.first_action_id` | Match a stable action ID. Expand that action first, retain all other urgent titles and preserve supplied order. When null, use the summary without inventing a task. |
| `guidance.actions[]` | Show title and priority, then action and reason. Expand steps, done_when, remaining_risk and evidence. Preserve all “if” conditions. A completion criterion describes a check, never a completed state. |
| `guidance.questions[]`, `guidance.privacy_note` | Render relevant optional questions after the initial guidance. Readers get useful guidance even when they skip all of them. |

Ignore the top-level `analysis.status`, `analysis.evidence` and `analysis.password_exposure` for overall report decisions. These describe only the legacy password check. The native result has no final publication state or confidence field. Never use `draft` or `review_required=false` to authorize an alert.

### Labels and states

- Severity levels 1–5 correspond to Minimal, Low, Moderate, High and Critical. A null rating means the evidence does not support a rating. When the reason is `earlier_harm_unresolved`, explain that earlier activity still needs checking. Never display a zero or a green all-clear.
- Map priorities `now`, `soon` and `monitor` to “Do now”, “Do soon” and “Keep an eye on this”. Use words alongside any icon or color. Preserve urgency order. Keep keyboard focus stable and announce changes accessibly.
- If a field is `unclear` or `conflicting`, keep it visibly separate from supported facts. A `limited_denial` applies only to named types. For password hashes, avoid saying readable passwords were exposed.
- During loading, show a pending state. Missing results, an unavailable analysis or a failed request must not look like a clean result. When `risk.status` is `unavailable`, current and original can both be null. Check status before dereferencing.
- Only show delivered verified alerts to subscribers. Pending, unclear and rejected jobs do not become alerts. Where the public API permits showing a status, explain the state without inventing an incident. An empty inbox means no verified alerts are available.

## Optional user input

Watchlist entries go through the existing backend flow. Never send browsing history or the full watchlist to the risk agent. The following are the only M6 answer keys. Use the returned question text and choices. Do not ask for all four unconditionally.

| Key | Meaning of “Yes” |
|---|---|
| `suspicious_activity` | The reader recently noticed unfamiliar account activity. This does not prove the breach caused it. |
| `password_changed` | After this incident the reader changed the service password to a unique one. |
| `password_reused` | Another account still uses the old password. This can be true even after changing it here. |
| `mfa_enabled` | The reader already uses a second sign-in check for the account. |

Use strings `"yes"`, `"no"` and `"unknown"`. Missing means unknown. Offer “I’m not sure” and a skip option. Never default missing answers to “no”. Do not collect passwords, codes, account numbers or free text. Never put answers in a URL, analytics, persistent browser storage or a shared report. Avoid saving the personalized output to a shared cache.

Example local answer object for the fixture’s only question

```json
{"suspicious_activity": "yes"}
```

This is the answer object accepted by M6 inside the trusted process. The public request envelope remains open. The expected first action changes to `secure_account` with trigger `user_report`. The incident remains Moderate. Explain that the cause is unknown. Never infer password exposure from this answer.

Use the latest returned plan. Keep prior selections in memory for this reader and report only, since answered questions can disappear from the next response. Allow changes and clearing. Clear on sign-out, account switch or revision change. Discard stale responses. If personalization is unavailable, retain the generic plan and do not simulate a successful update.

**Shared report and private answers have different lifetimes.** Call `recommend(result)` without personal answers for the shared service result. If personalization is enabled later, use the exact trusted result for that revision and call `recommend(result, answers)` separately for the authorized reader. Keep answers and personalized output out of the job, shared cache, callbacks, subscriber fan-out, telemetry and model messages. A second subscriber must never inherit the first subscriber’s answers or actions. No account-history lookup is active.

## Evidence display

1. Match `guidance.actions[].evidence[]` to a finding by field, source ID and passage in the same incident revision. Use the field’s evidence to find its actual quote. An empty citation list is legitimate for an action based on a reader’s observation.
2. Passage numbers start at 1. `basis_indices` are zero-based positions in the exact risk result. They are never evidence IDs. If highlighting original text, Python uses Unicode code points with an exclusive end. The JavaScript equivalent is `Array.from(text).slice(start,end).join("")`. If the excerpt or revision differs, omit the highlight.
3. Use only the backend’s approved URL mapping for the cited ID. If absent, show a plain source label. Do not turn a domain, quoted text or model output into a clickable URL. Render plain text and never insert raw HTML. The source supports the reported finding. The action is guidance from the agent.

## Acceptance checks and reply to Agent C

- With the fixture below, show Moderate, email exposed, passwords ruled out, one monitor action, one optional question and unknown personal impact. Check both quotes against the original text below.
- Test loading, unavailable, null rating, organization-only, conflicting findings, an empty action list and a missing source URL. Confirm that no preview or draft creates a real alert.
- Test the optional answer above, skip, change and clear. Confirm that two readers have isolated guidance and the same service severity.
- Confirm keyboard navigation, narrow-screen readability and that a malicious source title renders as text.
- Return the actual public API fields used, unresolved mappings, any missing states and the tests run. Ask August about the public inbox schema and private guidance operation. Ask Agent C about missing evidence or action fields.

## Synthetic local fixture

Source ID `ev-demo-1` · Title “Notes Example incident notice” · Original text for the two passage offsets

```text
Email addresses were exposed. Passwords were not exposed.
```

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
