# ForgeHacks · Breach agent M5.2

M5 estimates potential harm from the information reported exposed in a single incident. The primary rating describes what remains supported after qualifying updates in the supplied reports. It is neither a personal exposure determination nor a prediction of how likely misuse is.

## M5.2 changes

A standalone action such as “some affected session tokens were revoked” is retained for timeline review. Python removes exposure choices for recognized action-only passages before generating the model's tool schema. A standalone update cannot establish a denial or create a disclosure. A sentence with an independent disclosure or denial still receives exposure analysis.

In case 33 the supported token disclosure stays visible. Both the original and current severity are High. The update is cited, with applied=false and a request to verify mitigation. Full revocation still requires explicit scope and chronology. This rule uses a narrow English grammar for individual revocable credential types. Compound statements still depend on model interpretation. The scoring policy, cases and graders are unchanged.

## M5.1 changes

When a source explicitly states that a complete list of recognized fields belongs to each person or to separate groups, Python binds the relationship to the exact passage and marked fields. GPT-5.4 mini still has to assess every field. Missing or contrary exposure decisions block the analysis. Those complete passages have no free-form claim slot. Population nouns alone cannot support a customer ID finding.

For qualified language, some passages still allow model proposals. Validation checks the quote, scope and local member IDs. Citations identify the method as `explicit_scope` or `verified_proposal`. A plain list stays unknown. Incompatible joint and disjoint claims preserve both citations and require review. Linked identity records still require independent evidence for a Critical increase. The M5 scoring policy and original 39 live case definitions and graders are unchanged.

This is narrow English pattern matching. Unrecognized wording can still require review. The local tests use simulated answers and do not verify live extraction accuracy.

## Run on a Mac

Extract the folder under ~/Desktop/ForgeHacks. Python 3.9+ and the standard library are sufficient.

```bash
cd ~/Desktop/ForgeHacks/breach-m5.2
python3 -m unittest -q
python3 run.py --summary
python3 check_breach.py --retest --list
```

These run offline. The demonstration is a replay. The test suite simulates model answers. The paid command below runs case 33 first. Only if it passes does it run the other eleven M5 cases. The original 27 run only if all 12 M5 cases pass. No incident is repeated within this run.

```bash
python3 check_breach.py --retest
```

| Command | Synthetic cases | Maximum paid requests |
|---|---|---:|
| python3 check_breach.py --retest | Case 33, then eleven, then 27 | 3, 30 or 91 cumulative |
| python3 check_breach.py --case 33 | Partial revocation only | 3 |
| python3 check_breach.py --suite m5 | 28–39 only | 30 |
| python3 check_breach.py --release | 28–39, then 1–27 on success | 30 if stopped early, 91 total |
| python3 check_breach.py | Original 27 | 61 |
| python3 check_breach.py --case 28 32 | Two specific cases | 5 |

Live runs request GPT-5.4 mini and check the returned model ID. Use OPENAI_API_KEY or enter the key privately at the Terminal prompt. No token tracking, automatic retries, or automatic fallback. Each incident uses one request per report and one final request. Relationship evidence adds text to that existing exchange. Adding --list previews a selection offline. Test expectations are never sent to the model.

The original cases and M4 evidence grader remain unchanged. New checks compare both severity views and organizational impact. See cases_m5.py for the additional checks, including time order, relationship conflicts and conditional ratings.

## Agent boundary

- Person 2 supplies an already matched incident with incident_id, domain and one to three approved reports. Each report has id, title and text. Person 2 retains matching, source URLs, persistence and backend integration.
- This package reads only those excerpts and returns an in-memory Python dictionary. Only report IDs, titles, the passages and generated decision instructions go into the model exchange. Never provide private account records, credential values or watchlists.
- Person 1 owns presentation. The existing terminal summary is for developer testing. There are no web routes, user profiles, database writes, notifications, recommendations or publishing in this package.

## Input and output

```python
from ai.agent import analyze_incident

result = analyze_incident(incident, mode="openai")
risk = result["risk"]
if risk["status"] != "unavailable":
    remaining = risk["current"]["individual"]
    original = risk["original"]["individual"]
    organization = risk["current"]["organization"]
```

For sample inputs see example-m5-update.json and example-m5-linked.json. Their .expected.json files are simulated references. For example, run a single paid example with `python3 run.py openai --file example-m5-update.json --summary`. Without --summary the command prints full JSON.

The M4 envelope keeps schema_version 4.0, its assessment, and its password-only legacy fields. M5 adds risk with its own policy_version. The original example-m4.expected.json is an M4-only regression fixture.

| Output | Meaning |
|---|---|
| risk.status | draft, needs_review, or unavailable for a blocked extraction. Input and transport errors raise separately. |
| risk.current | Primary severity after accepted mitigation. The latest supplied evidence may be incomplete. |
| risk.original | All supported exposure before mitigation. |
| individual.dimensions | Account, identity, financial, targeting, privacy, safety and work or academic harm. |
| organization | Separate rating. Never included in the individual maximum. |
| risk.basis | Source-backed field and combination contributions. Each snapshot’s basis_indices selects its applicable rows using zero-based indices. Resolve field citations through assessment.categories, field ID, source_id and one-based passage. |
| risk.links | Explicit joint, disjoint, unknown or conflicting relationships relevant to supported combinations. |
| risk.updates | Applied and withheld changes, dates when accepted, original quotes and offsets. |
| risk.scenarios | Conditional outcomes, separate from supported scores. Each changes a single exposure or linkage assumption. |
| risk.conditional_rules | Candidate rules missing a required reviewed fact. These contribute no score. |
| risk.review_reasons | Unresolved evidence, possible earlier harm and items requiring human interpretation. |

An empty rating has level and band set to null. Insufficient evidence, unknown earlier harm and failed analysis are distinct. Never interpret these as safety. Always consult review reasons and source excerpts before publication. No score is a legal conclusion.

## Scoring procedure

1. GPT-5.4 mini reads each report once and calls finish. It classifies marked mentions, proposes other explicit claims, and provides scoped links when the tool offers them. M4 validates citations, handles form-specific denials and reconciles contradictions by field. Unsupported links cannot create an increase. Invalid exposure submissions block scoring.
2. Python checks relationship IDs, positive mentions, cited passage and exact quote. Only a limited set of explicit English formulations can establish automated links. A list, matching titles, adjacent statements and separate pairwise claims do not prove joint linkage. Cross-report inference and complex wording require review. A recognized explicit separation vetoes a combination. Disputed or uncertain linkage can yield a conditional increase.
3. ai/policy.json contains 297 field mappings, 22 properties, 13 combination rules and 60 eligible field tuples. Values are experimental project judgments informed by the M5 design, without empirical calibration. A property alone cannot trigger a score. Every rule needs distinct allowed fields and supported joint exposure. Review broad or unknown types, ambiguous ownership, and containers of unknown contents. Standard technical assets assume organizational ownership. Confirm scope before relying on the result.
4. Take the highest applicable field value or severity floor for each dimension. The individual headline uses the maximum of its seven dimensions. Levels 1 through 5 are Minimal, Low, Moderate, High and Critical. Missing values do not enter the maximum. Duplicate evidence adds no weight. Affirmative plaintext exposure qualifies for Critical. Hashes alone and tokens of unknown validity default to High.
5. A trusted human reviewer can supply optional reviewed_facts as a separate Python keyword argument. Each entry must include fact, fields, source_id, passage and quote. Use the exact extra_required_fact and field set from the policy and a complete cited passage containing the relevant terms. Only pass these after checking that the cited statement establishes the required consequence for those records. Python checks structure and source binding. Semantic judgment remains with the reviewer. Neither the incident object nor the model can supply attestations.
6. Recompute the current snapshot from remaining contributors. Earlier harm stays flagged. Preserve both views and all ties for inspection.

## What can change current severity

The automatic rule is intentionally narrow. For a listed revocable credential, every exposure passage must begin with an ISO date, optionally preceded by “On”. A strictly later, nonfuture passage must explicitly confirm that all affected credentials of that type were revoked, invalidated or deactivated. See ai/timeline.py for the vocabulary and credential list. The code reads dates in report text only. It does not infer sequence from source order or titles.

For example, “On 2025-01-01, session tokens were exposed.” followed by “On 2025-01-02, all affected session tokens were revoked.” removes the direct session-token contribution from the current view. Email exposure remains. With no other evidence, current severity is unassessed and earlier harm remains unresolved. This cannot establish that no credentials were used before the change.

Partial, unclear, planned, earlier or conflicting actions do not justify automatic reductions. A password reset does not erase the original disclosure. English pattern matching can miss qualifications or corrections. There is no independent verification of the report’s authenticity, ongoing monitoring or general-purpose interpretation of mitigation. Review the cited evidence.

## Research context

The design draws on [NIST SP 800-122](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-122.pdf), [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) and the [Canadian Privacy Commissioner’s sensitivity guidance](https://www.priv.gc.ca/en/opc-news/news-and-announcements/2022/an_220516/). The five-level policy and combination thresholds are specific to this project.
