# Prompt for the next video editor or AI

Create a new, polished SiteWatch project video from the materials on this branch. The current MP4s are references and raw-material indexes, **not the desired final structure**. First review the assets, then make a fresh edit of about 3 minutes. Do not return only a plan: deliver the final video, cover image, subtitles and editable source.

## Where the assets are

Repository: https://github.com/Haoran-Lei07/ForgeHacks2026

Branch: `video-creation`

Asset directory: https://github.com/Haoran-Lei07/ForgeHacks2026/tree/video-creation/video-creation

Clone with `git clone --branch video-creation --single-branch https://github.com/Haoran-Lei07/ForgeHacks2026.git`, then open the `video-creation/` directory. The files are regular Git files, not Git LFS pointers. Read `README.md`, `script-draft-v2.md`, `recordings/web-shot-map.json`, `recordings/extension-shot-map.json` and `recordings/shot-map.csv` first.

## Story and timing

1. **0:00–0:30 — Why SiteWatch:** Open with an attractive title/cover frame, then recent verified cyber-security context and the ordinary user's questions: What happened to a service I use? Am I affected? What do I do first? The post-quantum advisories are context for preparation, not a claim that SiteWatch provides encryption or that every encryption method has been broken. Verify any news claim against the official sources below.
2. **0:30–1:30 — Technology and approach:** Explain local domain suggestions/manual addition, explicit confirmation, public-notice ingestion, exact-domain/verified-alias matching, the Monitoring Agent's ambiguity review, the Risk Agent's two AI passes, code-based citation checks, and delivery to dashboard and extension. Show email alerts and follow-up reminders as **future possibilities**, clearly distinguished from features demonstrated today. Use animated diagrams and purposeful motion graphics, rather than an uninterrupted screen recording.
3. **1:30–3:00 — One continuous product demo:** Add Orbit Desk from a full URL, show that only the domain is monitored, inspect the monitoring match, open the alert, read its evidence and actions, acknowledge it, and show the acknowledged state in the installed extension. Follow one case in chronological order. Do not interrupt this flow with benchmark cards or unrelated tests.

Do not add spoken or editorial on-screen labels about internal version numbers, replay methods, recording methods, or whether the example is fictional. The submitter will explain production context separately. Do not describe Orbit Desk as a real-world breach, and do not claim a live model call occurred in the recorded walkthrough. If a source UI area contains production-mode wording, choose a faithful shot or tight crop focused on the actual user action; do not fabricate UI or evidence.

## Complete English voiceover script

### 0:00–0:30

> In December, US and UK cyber agencies urged organizations to prepare for risks to some cryptographic systems. SiteWatch does not replace encryption. It tackles a problem people face today: when a service we use appears in an incident notice, what does the evidence say, are we affected, and what should we do first? We built it to turn uncertainty into an evidence-backed next step.

### 0:30–1:30

> SiteWatch starts with a watchlist you control. The extension can suggest domains locally, or you can add one. Only confirmed domains are monitored. Our backend collects public incident notices and matches exact domains or verified aliases. The Monitoring Agent reviews ambiguous mentions before they become alerts.
>
> Once a service incident is confirmed, the Risk Agent makes two AI passes: identify possible claims, then verify them against cited passages. Code checks citations and applies reporting rules before assigning severity and actions. The job contains service evidence, not personal browsing history or account data. If a notice cannot establish personal exposure, the report says “unknown.”
>
> Today, the report reaches the dashboard and extension. Next, email alerts and follow-up reminders could bring the same findings to users away from the app. Let's follow one incident from sign-up to action.

### 1:30–3:00

> I use Orbit Desk for class work, so I add it to my watchlist. I paste a full link, but SiteWatch extracts just orbitdesk.example. That is the domain I approve for monitoring.
>
> For this walkthrough, the monitoring timeline shows a notice matched to that domain. A service report appears in my inbox. I open the alert. It rates the service incident High, with limited confidence. The cited passage says a customer directory exposed email addresses and recovery phone numbers.
>
> That tells me what the notice supports. It does not prove that my own account was in the directory, and SiteWatch says my personal exposure is unknown. The first recommendation is specific: review recovery options in the official app. It also suggests an authenticator and warns me to ignore unexpected requests for verification codes.
>
> I've checked the evidence and the next step, so I acknowledge the alert. It moves out of my unresolved list, and the installed extension shows the same acknowledged state. The service finding stays available. SiteWatch helps me move from a headline to an informed action, wherever I am.

## Raw video map

The useful raw recordings are in `video-creation/recordings/`. Their names are Playwright-generated IDs. Timecodes below refer to the **raw file**, not the old final MP4.

| File | Length | What it contains / how to use it |
| --- | ---: | --- |
| `page@d15719e82a0e0cfda5dcfb33acab449d.webm` | 1:41.64 | **Primary web journey.** 0–8s overview; 8–24s Sites and full-URL entry; 29–44s monitoring timeline and exact-domain decision; 45–54s evaluation panel (not needed for new story); 54–63s alert; 63–71s recommendations; 71–82s evidence; 82–88s acknowledgement click; 88–94s moves out of unresolved; 94–101s acknowledged view. Use `web-shot-map.json` for precise event marks. |
| `page@74a878c8c0ba98da5c6c841cb230d1ec.webm` | 0:23.56 | **Installed extension's dashboard page**, not a small popup: 1–9s overview; 9–16s Sites; 16–23s Orbit Desk under Acknowledged. Use near the end to show shared state. See `extension-shot-map.json`. |
| `page@aeadcf0bf35e37c17673032c41827d18.webm` | 0:07.84 | Short **post-acknowledgement evaluation** capture. The new narrative does not need it. Avoid placing it before the acknowledgement, where its state would break continuity. |
| `page@0193c59f1b6cbd1c8fdf7d8ff9260cc7.webm` | 1:50.00 | Alternate long web take. Sampled frames show Sites and Alerts. It has no verified event map, so review it before using it as a replacement. |
| `page@13156478a7431153f5e0e5ab5858d069.webm` | 0:31.56 | Alternate Overview/monitoring view. Sampled frames show the timeline; use only after checking the exact action and state. |
| `page@1b6477f55d84b46e2f746032d23e11de.webm` | 0:30.32 | Alternate Overview take with an expanded monitoring decision in sampled frames. Review before use. |
| `page@d7196a2cb25871227aaec33abeb4f27a.webm` | 0:23.44 | Sampled frames are blank; do not use unless a full inspection finds usable content. |

The 17 numbered PNGs in `recordings/` are frame references for the same steps: `01-overview`, `02-sites`, `03-confirm-domain`, `04-orbit-added`, `05-monitoring`, `06-match-decision`, `07-evaluation`, `08-orbit-alert`, `09-recommendations`, `10-evidence`, `11-acknowledge-ready`, `12-orbit-removed-from-unresolved`, `13-acknowledged`, `14-installed-extension`, `15-extension-sites`, `16-extension-acknowledged`, `17-evaluation-after-acknowledgement`. They are reference stills, not a substitute for motion footage.

`SiteWatch-Demo.mp4` and `SiteWatch-Demo-v1.mp4` are previous edits. Use them only to locate an idea or compare pacing. The new story should be rebuilt from the raw WebMs. `cards/` contains old static system, Risk Agent, policy-test and end graphics; these are references, not the new visual design. `audio/` contains old narration WAVs, including takes that require replacement; generate or record a clean new continuous narration from the script above. `render.py`, `render-cards.cjs`, `timeline.json` and `source-to-claim.md` document the old edit and source boundaries. The portable FFmpeg binary and browser profile are not in Git.

## Visual direction and cover

- **Make a beautiful cover**, delivered as a separate 1920×1080 PNG and used as the opening frame. Suggested concept: deep navy background, one luminous signal connecting a monitored domain to a clear alert/action card, subtle browser and email shapes, SiteWatch logo/title and a short line such as “From alert to action.” Keep text sparse, legible as a thumbnail, and avoid generic stock-hacker imagery.
- Do not make the whole film screen recordings or screenshots. Use licensed/public stock when it actually supports the idea (for example, a person receiving a notification), original animated diagrams, kinetic type, clean data-flow transitions and restrained camera movement. Keep an asset/source/license list. Never imply unrelated stock depicts the Orbit Desk event.
- Give the opening a cinematic rhythm; animate the workflow in the middle; use 2–3 short, meaningful transitions in the demo (domain → match, match → alert, evidence → action). Avoid random wipes, long frozen UI frames and repeated scrolling. Use close crops to make evidence and first-step text readable; preserve chronological UI state.
- Use a consistent navy/blue visual system, high contrast, readable type and safe margins. The future email visual must say “Coming next” or equivalent, not appear to be a working feature.

## Voice, music and QA

- Narration should sound natural and engaged, around **145–155 English words per minute** where phrasing permits. Keep ordinary sentence gaps around 0.2–0.4 seconds; no unexplained multi-second silence. It may finish slightly early within a scene while purposeful visuals continue.
- **No cough, throat-clear, stray mouth noise, sudden breath or unexplained sound.** Listen to the entire final audio with headphones, especially around old-cut 2:08. If a take has an artifact, replace that take and close the timing gap. Do not assume waveform checks alone prove the sound is clean.
- Use subtle original or properly licensed music and transitions if they help; speech must remain intelligible. No recognizable copyrighted track or unlicensed stock. Mix to a consistent level, avoid clipping, and ensure any subtitles follow the actual spoken words and timing.
- Inspect the finished film from start to end, including title, every transition, the exact-domain step, evidence quote, acknowledgement, extension state, cover and end frame. Correct claims that are out of sync with the picture. Check that email remains future-facing.

## Deliverables

Provide: final MP4 (1920×1080, H.264/AAC, about 3:00), separate English SRT, separate cover PNG, editable project/source and a short source/license list. Include a concise note of what was verified by viewing and listening. Send the files or working links; do not stop at a storyboard.

Official sources for opening facts: https://www.nsa.gov/Press-Room/News-Highlights/Article/Article/4662430/nsa-advises-immediate-transition-to-post-quantum-cryptography-to-protect-nation/ and https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography .
