# Public browser demo
The shareable demo is a **fictional browser-only fixture replay** of SiteWatch's actual frontend. It does not contact a backend, Supabase, HIBP, or an AI model, does not track Chrome visits, and never claims that a real user was exposed. Data and choices stay in the visitor's browser. The UI explicitly marks the risk agent and matching as simulated.

The prebuilt public demo is included at `sitewatch/dist-public-demo`. Run root `Start Shareable Demo.cmd` and open http://127.0.0.1:5182/. No API keys, login or database required. The web demo includes a popup preview, not a Chrome extension install.

To rebuild:
```powershell
cd sitewatch
npm.cmd ci
npm.cmd run build:public-demo
```

Serve only the generated static directory on HTTPS when hosting online. For public web hosting, remove the extension's manifest.json and background.js if emitted. Do not publish the project root, .env files, real local databases, or credentials. In the public demo, enter fictional .example domains only; the included notes.example fixture supports a simulated check. Reset demo restores the sample.

For actual local backend and risk agent integration use the existing Start SiteWatch.cmd, Start AI Demo.cmd, Start Public Monitoring.cmd, or Start SiteWatch Accounts.cmd as described in README.md; those paths are unchanged. Real public deployment would require separately secured hosting, authentication, limits and protected API credentials.
