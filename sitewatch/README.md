# SiteWatch — Chrome extension frontend

SiteWatch is a local-first Manifest V3 prototype built with React, TypeScript, Vite, and Tailwind CSS. It presents security incidents for tracked domains without claiming that a site is "Safe".

**Important:** Security results and advisory links are entirely fictional. Real domains remain **Not checked yet** because no real security source is connected. This is not a security scanner. The check-frequency and notification settings are persisted as configuration for a future integration; there are no scheduled checks or operating-system notifications yet.

## Install the ready-made build in Chrome

1. Extract this archive.
2. Open `chrome://extensions`.
3. Enable **Developer mode**.
4. Choose **Load unpacked**, navigate to the extracted `sitewatch/dist` folder, and select it.
5. Pin SiteWatch using the Extensions menu. Click it on an ordinary website to open its 380 × 560 popup.
6. Complete onboarding. Choose manual domain entry, explicitly consent to optional automatic collection, or explore the fictional demo.

The archive includes `dist/`, so Node.js is not needed to load the supplied build. Reload the extension after changing or rebuilding its files. Do not load the source folder; Chrome needs the manifest and compiled JavaScript in `dist/`.

## Develop locally

Requirements: Node.js 18+ (latest LTS recommended), npm.

```bash
cd sitewatch
npm ci
npm run dev
```

Open the URLs shown by Vite (usually http://localhost:5173):
- `/dashboard.html` — overview, sites, detail, alerts, settings.
- `/popup.html` — popup preview.
- `/onboarding.html` — initial setup.

The ordinary web preview starts with a fictional dataset and stores changes in browser localStorage. It cannot use Chrome extension permissions or collect browser visits. To reset preview data, use Settings → Delete all data, or clear the preview origin's localStorage and reload.

```bash
npm test          # Vitest service/privacy tests
npm run build    # TypeScript validation + local MV3 production bundles
npm run preview  # Preview production build
```

## Folder structure

```text
sitewatch/
├── public/
│   ├── manifest.json             # Manifest V3 and permission declarations
│   └── icons/                    # Packaged extension icons and demo favicons
├── src/
│   ├── main.tsx                  # Entry selector + React application
│   ├── types.ts                  # Site, Incident, Settings, WatchState
│   ├── background.ts             # Optional local-only domain collection
│   ├── styles.css                # Shared design tokens, Tailwind, layout
│   ├── components/
│   │   └── shared.tsx            # AppProvider, status badges, toggles, etc.
│   ├── screens/
│   │   ├── Popup.tsx
│   │   ├── Dashboard.tsx         # Overview, Sites, SiteDetail, Alerts, Settings
│   │   └── Onboarding.tsx
│   └── services/
│       ├── siteWatch.ts          # Single UI service and persistence adapter
│       ├── domain.ts             # Hostname normalization + exclusions
│       └── mockData.ts           # Fictional fixtures, defaults
├── tests/
│   └── service.test.ts
├── index.html
├── popup.html
├── dashboard.html
├── onboarding.html
├── vite.config.ts
├── tailwind.config.cjs
├── postcss.config.cjs
├── tsconfig.json
├── package.json
├── package-lock.json
├── THIRD_PARTY_NOTICES/
└── dist/                         # Ready-to-load production extension
```

## Component tree

```text
AppProvider
├── Popup
│   ├── Current site + status + check/exclude actions
│   ├── Three most urgent alerts
│   └── Tracking controls + dashboard link
├── Dashboard
│   ├── Sidebar + breadcrumbs + theme
│   ├── Overview → StatusCards, IncidentRow, status distribution
│   ├── Sites → search, sort, filters, selection, add/delete
│   ├── SiteDetail → metadata, visit history, IncidentCard, actions
│   ├── Alerts → unresolved/resolved, severity filter, IncidentCard
│   └── Settings → tracking, privacy, preferences, retention, export/delete
└── Onboarding → privacy, tracking consent, optional manual domains

Shared: Brand, StatusBadge, SeverityBadge, SiteIcon, Toggle, StatePanel,
Feedback, CheckButton, ConfirmDialog, ThemeToggle, DemoNote
```

## Service contract

All screens call the exported `siteWatch` service from `src/services/siteWatch.ts`.
The provider subscribes to changes rather than manipulating storage directly.

| Operation | Purpose |
|---|---|
| `getState()`, `getSites()`, `getIncidents()` | Read local records and preferences |
| `subscribe(listener)` | Refresh popup and dashboard across extension storage changes |
| `currentDomain()` | Normalize the current tab's URL; return only a hostname |
| `onboard(mode, domains)`, `requestAutomaticPermission()` | Consent and optional collection setup |
| `addSite(input)`, `recordVisit(input, incognito)` | Add explicit domain or capture a consented visit |
| `runCheck(domain?)`, `checkUntracked(input)` | Simulated check, for tracked or current untracked site |
| `markResolved(id, resolved)` | Resolve/reopen local alert; does not clear the site's security status |
| `setAccount(domain, hasAccount)` | User-supplied account flag |
| `deleteSites(domains)`, `exclude(domain)`, `removeExclusion(domain)` | Domain management |
| `updateSettings(patch)`, `disableAutomatic()` | Preferences, pause and permission revocation |
| `exportData()`, `deleteAll()` | JSON export and local removal |

To integrate real security sources later, replace mock evaluation in the check methods with a vetted domain-only lookup provider, validate external data against the model, and store authenticated source links and timestamps. Preserve the distinction between a local user-resolved alert and a source-confirmed issue closure. Add scheduling/notification adapters only after adding corresponding permissions and disclosure. Never report a successful check if the data source did not actually evaluate the domain.

## Data handling and permissions

The manifest lists the exact required and optional permissions and summarizes the reasons in its description. JSON manifests do not support comments.

| Permission | Required? | Reason |
|---|---|---|
| `storage` | Yes | Persist domain records, timestamps, settings, alerts and mock results in chrome.storage.local. |
| `activeTab` | Yes | Identify the currently opened domain when the user invokes the extension. |
| `tabs` | Optional | After affirmative consent, listen for current/activated tab URL changes and normalize them to hostnames for local collection. |

- No content scripts, history permission, network host permissions, remote scripts, remote fonts or fetched favicons.
- Real browser URLs may be exposed transiently by Chrome's tab APIs, but only normalized hostnames are written. Paths, queries, fragments, credentials and page content are not stored.
- Incognito is disabled by `incognito: "not_allowed"` and checked again at collection time.
- Automatic collection starts only after consent and the optional tabs permission are granted. Manual tracking is the default; paused and excluded domains aren't collected. Switching to manual revokes the optional permission.
- Exclusions match the exact domain and its subdomains. Localhost, IP literals, common local-network suffixes and non-HTTP(S) schemes are rejected; name validation is syntactic, not a guarantee a hostname is publicly resolvable.
- Retention removes stale site entries and recorded visit history on access or mutation. Each site has up to 50 recent visit timestamps; repeated visits within one minute are deduplicated.
- Demo icons are bundled monograms; unknown domains receive a generated initial. No remote favicon requests.
- `No known issues` refers only to the fictional dataset and is not a guarantee. Marking an alert resolved only indicates local acknowledgement.
- The prototype does not contact a remote data service. Clicking an illustrative source link intentionally attempts to open a reserved fictional `.example` address.

## Accessibility and UI states

Light, dark, system themes; status icons plus labels; keyboard focus outlines; semantic headings, tables, form labels, switches, native modal confirmation; reduced-motion support; loading, empty, error, offline, and paused states. The fixed-size popup allows scrolling when extra feedback banners are shown. Dashboard layout adapts to narrower windows.

## Verification

- Production TypeScript/Vite build successful.
- 10 automated service tests covering domain normalization, exclusions, consent, pause, incognito, fictional records, checking real/unknown sites, incident resolution, deletion and offline behavior.
- Headless Chromium web-preview smoke test: overview/sites navigation, search, site detail, resolve/reopen, severity filter, theme, popup dimensions, onboarding manual entry, JSON export and delete-all.
- Automated axe-core accessibility scan: zero reported violations across seven principal routes (overview, sites, site detail, alerts, settings, onboarding, popup) in both themes with WCAG 2.1 A/AA tags. Automated checks are not a complete WCAG certification; assistive-technology and the actual Chrome permission prompt should be tested on a normal Chrome installation.
