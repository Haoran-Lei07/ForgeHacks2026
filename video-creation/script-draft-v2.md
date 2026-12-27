# SiteWatch video script · discussion draft

Target: strictly under 3:00, preferably 2:50–2:55. English voiceover; timings are provisional. The final section follows one continuous product walkthrough.

## 0:00–0:30 · Why we built it

**Visuals:** Recent official cyber-advisory headlines, then a simple question on screen: “A service I use is in the news. Am I affected? What should I do?” Introduce SiteWatch. Do not imply that SiteWatch implements post-quantum cryptography or that all encryption has been broken.

**Voiceover:**

> In December, US and UK cyber agencies urged organizations to prepare for risks to some cryptographic systems. SiteWatch does not replace encryption. It tackles a problem people face today: when a service we use appears in an incident notice, what does the evidence say, are we affected, and what should we do first? We built it to turn uncertainty into an evidence-backed next step.

## 0:30–1:30 · Technology and approach

**Visuals:** One animated workflow: local site suggestion or manual add → user confirms domain → public incident catalog → exact-domain or verified-alias match → Monitoring Agent reviews ambiguity → Risk Agent verifies source claims → practical report → dashboard and extension. End the diagram with a clearly labeled future channel: email alerts and follow-up reminders.

**Voiceover:**

> SiteWatch starts with a watchlist you control. The extension can suggest domains locally, or you can add one. Only confirmed domains are monitored. Our backend collects public incident notices and matches exact domains or verified aliases. The Monitoring Agent reviews ambiguous mentions before they become alerts.
>
> Once a service incident is confirmed, the Risk Agent makes two AI passes: identify possible claims, then verify them against cited passages. Code checks citations and applies reporting rules before assigning severity and actions. The job contains service evidence, not personal browsing history or account data. If a notice cannot establish personal exposure, the report says “unknown.”
>
> Today, the report reaches the dashboard and extension. Next, email alerts and follow-up reminders could bring the same findings to users away from the app. Let's follow one incident from sign-up to action.

## 1:30–2:55 · One complete demo

**Visuals:** Use the existing product recordings in chronological order: Sites → paste the full Orbit Desk URL → saved domain → monitoring timeline and exact match → Alerts → expand recommendations and evidence → acknowledge in dashboard → show acknowledged state in installed extension. Use focused crops only where text needs help.

Provisional shot timing: 1:30–1:47 add site; 1:47–2:03 timeline and match; 2:03–2:34 alert, evidence and actions; 2:34–2:47 acknowledgement; 2:47–2:55 extension state and closing line.

**Voiceover:**

> I use Orbit Desk for class work, so I add it to my watchlist. I paste a full link, but SiteWatch extracts just orbitdesk.example. That is the domain I approve for monitoring.
>
> For this walkthrough, the monitoring timeline shows a notice matched to that domain. A service report appears in my inbox. I open the alert. It rates the service incident High, with limited confidence. The cited passage says a customer directory exposed email addresses and recovery phone numbers.
>
> That tells me what the notice supports. It does not prove that my own account was in the directory, and SiteWatch says my personal exposure is unknown. The first recommendation is specific: review recovery options in the official app. It also suggests an authenticator and warns me to ignore unexpected requests for verification codes.
>
> I've checked the evidence and the next step, so I acknowledge the alert. It moves out of my unresolved list, and the installed extension shows the same acknowledged state. The service finding stays available. SiteWatch helps me move from a headline to an informed action, wherever I am.

## Fact and production notes

- The 2 December 2026 NSA advisory says recent discoveries affect **some** cryptographic systems and addresses National Security Systems owners, operators, and vendors. The UK NCSC urges organizations to prepare; neither source says that every encryption method has been broken.
- The post-quantum advisory is opening context for broader cyber preparedness. It does not describe the Orbit Desk example, and SiteWatch is not a post-quantum encryption product.
- Email alerts and follow-up reminders are proposed future features. The current walkthrough shows the dashboard and browser extension.
- Sources: https://www.nsa.gov/Press-Room/News-Highlights/Article/Article/4662430/nsa-advises-immediate-transition-to-post-quantum-cryptography-to-protect-nation/ ; https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography
