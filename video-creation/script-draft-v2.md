# SiteWatch video script · discussion draft

Target: about 3:00. English voiceover; timings are provisional. The last 90 seconds should follow one continuous fictional V13 case, with no policy-test or benchmark cutaways.

## 0:00–0:30 · Why we built it

**Visuals:** Recent official cyber-advisory headlines, then a simple question on screen: “A service I use is in the news. Am I affected? What should I do?” Introduce SiteWatch. Do not imply that SiteWatch implements post-quantum cryptography or that all encryption has been broken.

**Voiceover:**

> In December, US and UK cyber agencies urged organizations to prepare for risks to some cryptographic systems. SiteWatch does not replace encryption. It tackles a problem people face today: when a service we use appears in an incident notice, what does the evidence say, are we affected, and what should we do first? We built it to turn uncertainty into an evidence-backed next step.

## 0:30–1:30 · Technology and approach

**Visuals:** One animated workflow: local site suggestion or manual add → user confirms domain → public incident catalog → exact-domain or verified-alias match → Monitoring Agent reviews ambiguity → Risk Agent verifies source claims → practical report → web and extension inbox. Label the Risk Agent's model passes and the code-based checks separately.

**Voiceover:**

> SiteWatch starts with a watchlist you control. The extension can suggest domains locally, or you can add one yourself. Nothing enters monitoring until you confirm it. The backend collects public incident notices and matches them to exact domains or verified aliases. When a mention is ambiguous, our Monitoring Agent reviews it before it can become an alert.
>
> For a confirmed service incident, the Risk Agent uses AI in two passes: first to identify possible claims, then to check them against cited source passages. Code checks the citations and applies the reporting rules before severity and recommended actions appear. The job is about the service, not a person's browsing history or account. If the source cannot establish personal exposure, the report says “unknown.”
>
> Now let's follow one fictional incident through the working V13 product.

## 1:30–3:00 · One complete V13 demo

**Visuals:** Use the existing V13 recordings in chronological order: Sites → paste the full Orbit Desk URL → saved domain → monitoring timeline and exact match → Alerts → expand recommendations and evidence → acknowledge in dashboard → show acknowledged state in installed extension. Keep the fictional/simulated disclosure visible. Use focused crops only where text needs help.

Provisional shot timing: 1:30–1:47 add site; 1:47–2:03 timeline and match; 2:03–2:34 alert, evidence and actions; 2:34–2:48 acknowledgement; 2:48–3:00 extension state and closing line.

**Voiceover:**

> I use Orbit Desk for class work, so I add it to my watchlist. I paste a full link, but SiteWatch extracts just orbitdesk.example. That is the domain I approve for monitoring.
>
> In this fictional V13 replay, the monitoring timeline finds a notice for that exact domain. The backend completes a simulated service report and delivers it to my inbox. I open the alert. It marks the service incident High, with limited confidence. The cited passage says a customer directory exposed email addresses and recovery phone numbers.
>
> That tells me what the notice supports. It does not prove that my own account was in the directory, and SiteWatch says my personal exposure is unknown. The first recommendation is specific: review recovery options in the official app. It also suggests an authenticator and warns me to ignore unexpected requests for verification codes.
>
> I've checked the evidence and the next step, so I acknowledge the alert. It moves out of my unresolved list, and the installed extension shows the same acknowledged state. The service finding stays available. SiteWatch helps me move from a headline to an informed action.

## Fact and production notes

- The 2 December 2026 NSA advisory says recent discoveries affect **some** cryptographic systems and addresses National Security Systems owners, operators, and vendors. The UK NCSC urges organizations to prepare; neither source says that every encryption method has been broken.
- The post-quantum advisory is opening context for broader cyber preparedness. It is not the cause of the fictional Orbit Desk incident, and SiteWatch is not a post-quantum encryption product.
- The V13 offline browser replay uses a fictional notice and simulated Risk Agent report. The architecture section describes the V13 implementation; it must not be edited to imply a live model call occurred in the replay.
- Sources: https://www.nsa.gov/Press-Room/News-Highlights/Article/Article/4662430/nsa-advises-immediate-transition-to-post-quantum-cryptography-to-protect-nation/ ; https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography
