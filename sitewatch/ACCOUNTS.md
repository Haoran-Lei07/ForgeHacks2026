# SiteWatch account build

Keep this folder inside ForgeHacks2026 next to shared/. The included dist/ is the local demo. Continue using the existing Windows setup and launchers for fictional data. No login is needed there.

## V12 local accounts on Windows

1. Use a dedicated Supabase project with email and password sign-in, email confirmation and an active ES256 or RS256 signing key. In Authentication > URL Configuration set Site URL to `http://127.0.0.1:5181/dashboard.html`. Save changes. This setting is for a local development project only.
2. Run **Setup SiteWatch.cmd** at the repository root. Configure both AI credentials as described in the main README. Live analysis can incur charges.
3. Run **Start SiteWatch Accounts.cmd**. On first launch paste the Supabase dashboard address. The helper opens Project Settings > API Keys. Copy only the **Publishable key** starting with `sb_publishable_`. The helper checks the email provider and public signing keys, saves public values to the ignored `sitewatch/.env.accounts.local` and builds `dist-accounts`. To update the key, run `backend\.venv\Scripts\python.exe configure_accounts.py` from the root before restarting.
4. Open the dashboard on port 5181. Select **Create an account**, enter your email and a new password, follow the email confirmation link and return to sign in. Confirmation redirects never log you in automatically. Do not reuse your database password.
5. In `chrome://extensions`, enable Developer mode, choose **Load unpacked**, select `sitewatch/dist-accounts` and sign in separately with the same account. Reload the extension after rebuilding. Use Settings > Sign out in each client. Keep the local server running. Ctrl+C stops the web and API services. To stop the separate PostgreSQL process, run `.venv\Scripts\python.exe local_pg.py stop` in backend after stopping all services that use this cluster.

The web app uses loopback port 5181, the API uses 8011 and Risk uses 8111. The account API accepts signed Supabase user tokens for this project. It rejects demo identities and anonymous sessions. Only verified user UUIDs are mirrored to the local auth table. The dedicated forge_accounts database is bound to the first issuer. Use a fresh cluster to switch projects. Do not run accounts.sql on Supabase. The web and extension builds contain only public client settings. Never use service-role credentials here.

Registration and email verification use Supabase. Watchlists and alerts stay on this computer. Other computers running their own backend have separate data. Account deletion in Supabase does not purge local records, and signed access tokens can remain valid until expiry. Local incident notification email is disabled. The launcher does not publish a hosted API or a Chrome Web Store listing.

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

In a separate PowerShell session in sitewatch/ after npm ci, run the following. This builds into a separate directory. Close this shell after testing to discard the temporary environment variables.

```powershell
npx.cmd playwright install chromium
$env:VITE_SITEWATCH_API_ORIGIN = "https://api.example.com"
$env:VITE_SUPABASE_URL = "https://auth.example.com"
$env:VITE_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_fakeForTesting"
npm.cmd run build:accounts -- --outDir dist-accounts-test
$env:SITEWATCH_TEST_DIST = "../dist-accounts-test"
node tests/accounts.cjs
node tests/accounts.cjs --extension
```

The browser test intercepts HTTP calls. It covers confirmation prompts, failed login, bearer headers, reloads, sign-out and switching users. It does not verify real email delivery, token refresh, hosted API configuration or extension permissions. Account login alone does not enable live breach detection.

### Frontend authentication update
The account screen now has a dedicated confirmation view, resend and change-email actions, and explicit sign-in error feedback. A fresh login must return a session before the account gate opens; signup alone does not open it. Existing saved sessions remain supported and the backend connection must succeed. Demo mode remains intentionally login-free. If confirmation links fail, check the Supabase Site URL above and keep the local account launcher running; email delivery and redirect settings remain project-owner responsibilities.

### Account UI refresh
- Sign-in, signup, confirmation, and connection states share a responsive account layout with padded cards, labelled inputs, and a password visibility control. The Chrome popup uses a compact layout and can scroll when messages or long email addresses increase its height.
- The confirmation screen shows the destination email and provides edit, resend, and return-to-sign-in actions. Returned confirmation links display neutral sign-in guidance; expired/error links display recovery instructions. No tokens or session codes from a redirect are imported.
- For an expired link, enter the account email on the sign-in screen and select **Resend verification email**. This requests another link from Supabase; it does not change provider email delivery or redirect configuration.
- The updated frontend regression test intercepts requests and checks URL cleanup, confirmation, password visibility, resizing, email editing, resend, rejected login, successful login, and account isolation. It uses fixture credentials only and does not contact Supabase or an AI provider.
- Restart **Start SiteWatch Accounts.cmd** to rebuild the account frontend. Reload the extension from chrome://extensions afterward. The included login-free demo build remains unchanged.
