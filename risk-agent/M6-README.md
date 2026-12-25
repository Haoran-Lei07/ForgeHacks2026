# ForgeHacks · M6 contextual recommendations

This release adds local action selection to the verified M5.2 agent. The original M5 modules, live test cases and scoring policy are unchanged. Use Python 3.9+ with no extra packages.

## Free offline demonstration

```bash
cd ~/Desktop/ForgeHacks/breach-m6
python3 demo_m6.py
python3 -m unittest -q
```

The demonstration replays five synthetic situations. It uses offline test fixtures. The old run.py and check_breach.py commands still cover M5 only. Live OpenAI runs incur separate charges. See M5-README.md for those instructions.

## Communicating with someone who just received an alert

Start with summary and scope. A report about a service cannot establish that a particular reader was affected. If the reader reports unusual activity, acknowledge it without attributing it to the breach. Never imply that an empty list of recommendations means there is no risk.

Use first_action_id to find the suggested starting point. Keep other urgent actions visible by title. Each action has a short title, reason, two or three steps, done_when and remaining_risk. The evidence list has source IDs, passage numbers and field labels. Source IDs refer to the supplied reports. They support the exposure finding. The advice itself comes from local rules. Never treat completion criteria as proof of completion. Preserve the review flag and show the privacy note before voluntary questions.

No interface or persistence is bundled. The demo expands the first action only. All action details are available from the same function without another model request.

## Agent interface for B

Call the recommendation step in the same trusted process with the unmodified M5 result. It accepts an optional mapping of four short answers. Each value is yes, no or unknown. Missing keys mean unknown. Reject other keys and values. Do not pass real credentials or identifiers.

```python
from ai.personalization import recommend

# result already came from analyze_incident. Reuse it for every answer change.
initial = recommend(result)
updated = recommend(result, {
    "password_changed": "yes",
    "password_reused": "yes",
    "mfa_enabled": "yes"
})
```

| Optional key | Meaning of yes |
|---|---|
| suspicious_activity | The user noticed unfamiliar account activity. This does not identify its cause. |
| password_changed | The user replaced this service's password with a unique one after the incident. |
| password_reused | Another account still uses the **old** password. |
| mfa_enabled | The user already enabled multi-factor authentication on this service. |

The incident rating stays unchanged. If the password was replaced here, the old password can still need attention elsewhere. User-reported suspicious activity takes priority even when incident evidence is inconclusive. An unresolved, disputed or hypothetical exposure alone does not trigger a confirmed-exposure action. Review flags still require human attention. A fully revoked session can still warrant review of earlier activity.

The response supplies an ordered actions list, relevant optional questions and a review flag. Actions carry stable IDs, reason text, an urgency label and indices into the supplied result's risk.basis. User-report actions can have no incident evidence. Keep the scope statement with the actions. Use only exact corresponding M5 results when resolving indices. Preserve M5 review details and separate supported outcomes from hypothetical scenarios.

This function has no network or storage operations. The existing GPT-5.4 mini extraction only receives approved incident material. Personal answers never enter its prompt. M6 uses reviewed local wording and source references from the GPT-assisted assessment. The output can reveal private circumstances indirectly, so treat it like the answers. Person 1 owns presentation. Person 2 owns routing, permissions and persistence. This package provides no account management, profile reads or writes, notification delivery or action execution.

## Future extension for C

The existing boundary is ai.personalization.plan(result, context). Context is a frozen value containing only the four validated answers. B builds it with Context.from_answers. A later trusted adapter could build the same value from consented account signals and call the same planner. No raw history, account ID or database object belongs in this interface.

A proposed adapter would resolve identity and access rights outside the agent, check freshness and account and incident scope, and discard revoked or ambiguous signals. A password change timestamp alone cannot establish that the replacement was unique. A previous incident alone cannot establish password reuse. Use unknown unless the precise question is supported. Prefer current explicit answers and preserve an explicit skip. Never silently fill skipped fields from history. Review consent, retention and conflict handling before enabling any lookup. Version the context separately if future recommendations require new signals. None of those lookups is active in this preview.

## Limits and references

The initial priorities and wording are project decisions. This release covers common account, payment and contact actions. When a specialized rule is missing, it directs the user to verify the affected records through official channels. It does not establish individual exposure. The tests check software behavior, not real-world effectiveness.

- [Canadian Centre for Cyber Security — passwords and reuse](https://www.cyber.gc.ca/en/guidance/loss-control-social-media-channels)
- [FTC — account recovery and session review](https://consumer.ftc.gov/articles/how-recover-your-hacked-email-or-social-media-account)
- [Financial Consumer Agency of Canada — financial information after a breach](https://www.canada.ca/en/financial-consumer-agency/services/protect-financial-information-data-breach.html)
- [Office of the Privacy Commissioner of Canada — breach notifications](https://www.priv.gc.ca/en/privacy-topics/information-and-advice-for-individuals/gd_bn_201909/)
- [Get Cyber Safe — verifying suspicious messages](https://www.getcybersafe.gc.ca/en/resources/what-do-about-suspicious-looking-message)
