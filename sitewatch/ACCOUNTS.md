# SiteWatch account build

Keep this folder inside ForgeHacks2026 next to shared/. The included dist/ is the local demo. Continue using the existing Windows setup and launchers for fictional data. No login is needed there.

## Connect to staging

Ask the backend owner for the HTTPS SiteWatch API origin, the matching Supabase project URL and its public publishable key. The API must accept this project's user tokens. See ../backend/README.md for production mode, migrations, JWT configuration and UI_ORIGIN for web hosting. The local demo cannot validate these accounts.

In Windows PowerShell at the repository root, use Node.js 24 with npm.

```powershell
Set-Location .\sitewatch
npm.cmd ci
Copy-Item .env.accounts.example .env.accounts.local
notepad .env.accounts.local
```

Set VITE_SITEWATCH_API_ORIGIN and VITE_SUPABASE_URL to HTTPS origins without a trailing slash or path. The client adds /v1 and /auth/v1 itself. Set VITE_SUPABASE_PUBLISHABLE_KEY to the project's sb_publishable_ key. Everything in this build is visible to users. Keep private keys, AI keys, database passwords and service credentials out of the frontend.

Save the file, then run `npm.cmd run build:accounts`. In chrome://extensions enable Developer mode, choose Load unpacked and select sitewatch/dist-accounts. Reload the extension after rebuilding. Use a separate Chrome profile for staging.

## Check on Windows

1. Confirm there are no errors on the extension card and inspect the service worker. Open the dashboard and choose Create an account.
2. If confirmation is enabled, follow the email link, then return and sign in manually. The project owner must configure the confirmation destination and email delivery.
3. Complete onboarding, add a test domain, reload and confirm it persists. Check the watchlist request succeeds. Verify again after token expiry.
4. Sign out in Settings. Sign into a different test account and check that the first account's domains and alerts are absent. Sign-out clears local monitoring state. Server subscriptions remain.
5. To restore the demo, run `npm.cmd run build` and load sitewatch/dist with the local services running.

## Reproduce the simulated login test

In a separate PowerShell session in sitewatch/ after npm ci, run the following. This overwrites dist-accounts with a test build. Close that shell and rebuild with your staging configuration before loading the extension.

```powershell
npx.cmd playwright install chromium
$env:VITE_SITEWATCH_API_ORIGIN = "https://api.example.com"
$env:VITE_SUPABASE_URL = "https://auth.example.com"
$env:VITE_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_fakeForTesting"
npm.cmd run build:accounts
node tests/accounts.cjs
```

The browser test intercepts HTTP calls. It covers confirmation prompts, failed login, bearer headers, reloads, sign-out and switching users. It does not verify real email delivery, token refresh, hosted API configuration or extension permissions. Account login alone does not enable live breach detection.
