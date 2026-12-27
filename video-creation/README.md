# SiteWatch video creation assets

This branch preserves the existing V13 video materials and a discussion draft for a new video shorter than three minutes. The two MP4 files are earlier edits; neither implements `script-draft-v2.md` yet.

## Start here

- `script-draft-v2.md`: proposed 0:00–0:30 motivation, 0:30–1:30 technology, 1:30–2:55 continuous product demo; final video must be under 3:00.
- `preview/contact.png`: contact sheet from the current edit.
- `SiteWatch-Demo.mp4`: current 2:40 cut; `SiteWatch-Demo-v1.mp4`: first 2:54 cut. Both have matching English SRT files.
- `recordings/`: original V13 browser and extension WebM takes, screenshots and shot maps.
- `audio/`: original and edited WAV narration takes. The `.dat` generation state files are intentionally omitted.
- `cards/`, `render-cards.cjs`, `render.py`, `timeline.json`, `narration.json`: graphics and editable source from the 2:40 cut.
- `source-to-claim.md`: technical claim boundaries for that cut.

The capture and render scripts refer to the original local workspace layout and require local dependencies, including Playwright and FFmpeg. The portable FFmpeg binary, browser profile, temporary render parts, and project secrets are intentionally omitted. Raw footage and final exports are included for a new edit.

The filmed Orbit Desk incident is fictional. The V13 offline browser replay uses a simulated Risk Agent report; the system and policy diagrams describe the implementation and separate offline tests.
