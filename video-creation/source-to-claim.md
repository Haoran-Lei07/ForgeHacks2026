# Source to claim notes

| Film claim | V13 source and observed evidence | Scope |
|---|---|---|
| Orbit Desk directory exposed email addresses and recovery phone numbers | `SiteWatch-V13/recording/scenes.json`; `recordings/10-evidence.png` and the raw web capture | Fictional demo fixture only. |
| High severity, limited confidence, personal exposure unknown | `recordings/08-orbit-alert.png` and `recordings/10-evidence.png` | Simulated V13 risk report for a service incident; no claim about a particular person. |
| Review recovery options, use an authenticator, ignore unexpected code requests | `SiteWatch-V13/recording/scenes.json`; `recordings/09-recommendations.png` | Practical guidance visible in the mock report. |
| Approved domain matched by exact domain; report reaches inbox | `recordings/06-match-decision.png`; `SiteWatch-V13/recording/studio.py` | V13 local fictional catalog, backend and simulated Risk Agent. |
| Dashboard and installed extension share acknowledgement | `recordings/13-acknowledged.png`, `recordings/16-extension-acknowledged.png` | Same local demo identity. Acknowledgement does not change the service finding. The film shows this after the answer recap. |
| Extension suggestions stay local until confirmation | `SiteWatch-V13/sitewatch/src/services/suggestions.ts`, extension and watchlist implementation | Implementation explanation; suggestion interaction is not reenacted in the film. |
| Backend matches exact domains or verified aliases; ambiguity goes to review | `SiteWatch-V13/backend/forge/` matching implementation and monitoring UI; `SiteWatch-V13/sitewatch/src/evaluation.json` | Architecture explanation, separate from the mock replay. |
| Risk Agent inventory, verification and code citation checks | `SiteWatch-V13/risk-agent/ai/claim_review.py`, `ai/claim_policy.py`, `bridge.py` | Implementation explanation. No model call occurs in the film's browser replay. |
| Mixed email/password claim produces partial, Medium report with only email retained | `SiteWatch-V13/risk-agent/test_v12.py` `mixed_case(2)`; local offline rerun returned `partial`, `medium`, `email_addresses`, personal exposure `unknown` | Scripted model replies test policy behavior, not model accuracy. |
| Embedded approval instruction rejects whole report | `SiteWatch-V13/risk-agent/test_v12.py` `test_harm_veto_even_with_confirmed_risk`; local offline rerun returned rejected with zero claims and actions | One tested synthetic case; no universal protection claim. |
| Verified aliases find one additional relevant notice, zero false matches | `SiteWatch-V13/sitewatch/src/evaluation.json`; V13 UI evaluation capture | Eight fictional cases measured December 25, 2026. This is matching-rule evidence, not production accuracy. |
| Team names | The supplied SiteWatch production prompt | Credits only; no unconfirmed individual role labels. |
