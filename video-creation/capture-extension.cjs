const path = require('node:path')
const fs = require('node:fs')
const assert = require('node:assert/strict')
process.env.PLAYWRIGHT_BROWSERS_PATH = path.resolve(__dirname, '../.local/Phase1/browsers')
const { chromium } = require('../SiteWatch-V13/sitewatch/node_modules/playwright')

async function main() {
  const out = path.join(__dirname, 'recordings')
  const profile = path.join(__dirname, 'extension-profile')
  fs.mkdirSync(out, { recursive: true })
  const extension = path.resolve(__dirname, '../.local/sitewatch-v13/film')
  const context = await chromium.launchPersistentContext(profile, {
    executablePath: path.resolve(__dirname, '../.local/Phase1/browsers/chromium-1260/chrome-win64/chrome.exe'),
    headless: true,
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: out, size: { width: 1920, height: 1080 } },
    args: ['--disable-background-networking', '--disable-extensions-except=' + extension, '--load-extension=' + extension],
  })
  const sw = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker', { timeout: 20000 })
  const origin = 'chrome-extension://' + new URL(sw.url()).hostname
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  const started = Date.now()
  const events = []
  async function mark(name, hold = 5000) {
    events.push({ name, seconds: +(Date.now() - started).toFixed(0) / 1000 })
    await page.screenshot({ path: path.join(out, name + '.png') })
    console.log('SHOT ' + name)
    await page.waitForTimeout(hold)
  }
  try {
    await page.goto(origin + '/start.html', { waitUntil: 'networkidle' })
    await page.waitForURL('**/dashboard.html')
    await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
    await mark('14-installed-extension', 8000)
    await page.getByRole('link', { name: 'Sites', exact: true }).click()
    await page.getByText('orbitdesk.example', { exact: true }).first().waitFor()
    await mark('15-extension-sites', 6500)
    await page.getByRole('link', { name: /^Alerts/ }).click()
    await page.getByRole('button', { name: /^Acknowledged/ }).click()
    const card = page.locator('article.incident-card').filter({ hasText: 'orbitdesk.example' }).first()
    await card.getByText('Acknowledged', { exact: true }).waitFor()
    await mark('16-extension-acknowledged', 8000)
    assert.deepEqual(errors, [])
    console.log('PASS installed V13 extension, shared Orbit Desk state, no page errors')
  } finally {
    const video = page.video()
    await context.close()
    fs.writeFileSync(path.join(out, 'extension-shot-map.json'), JSON.stringify({ events, errors }, null, 2))
    console.log('VIDEO ' + await video.path())
  }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
