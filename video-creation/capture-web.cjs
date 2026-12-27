const path = require('node:path')
const fs = require('node:fs')
const assert = require('node:assert/strict')
process.env.PLAYWRIGHT_BROWSERS_PATH = path.resolve(__dirname, '../.local/Phase1/browsers')
const { chromium } = require('../SiteWatch-V13/sitewatch/node_modules/playwright')

async function main() {
  const out = path.join(__dirname, 'recordings')
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({
    executablePath: path.resolve(__dirname, '../.local/Phase1/browsers/chromium-1260/chrome-win64/chrome.exe'),
    headless: true, args: ['--disable-background-networking'],
  })
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: out, size: { width: 1920, height: 1080 } },
  })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.setDefaultTimeout(20000)
  const events = []
  const began = Date.now()
  async function mark(name, hold = 5000) {
    events.push({ name, seconds: +(Date.now() - began).toFixed(0) / 1000 })
    await page.screenshot({ path: path.join(out, name + '.png') })
    console.log('SHOT ' + name)
    await page.waitForTimeout(hold)
  }
  try {
    const response = await page.goto('http://127.0.0.1:5193/start.html', { waitUntil: 'networkidle' })
    assert.equal(response.status(), 200)
    await page.waitForURL('**/dashboard.html')
    await page.getByText('Simulated risk reports', { exact: false }).first().waitFor()
    await mark('01-overview', 7000)

    await page.getByRole('link', { name: 'Sites', exact: true }).click()
    await page.getByText('northstar-shop.example', { exact: true }).first().waitFor()
    await mark('02-sites', 8000)
    await page.getByRole('button', { name: 'Add site', exact: true }).first().click()
    await page.getByRole('textbox', { name: 'Domain', exact: true }).fill('https://orbitdesk.example/inbox?view=preview')
    await mark('03-confirm-domain', 5000)
    await page.locator('form').getByRole('button', { name: 'Add site', exact: true }).click()
    await page.getByText('orbitdesk.example', { exact: true }).first().waitFor()
    await mark('04-orbit-added', 8000)

    await page.getByRole('link', { name: 'Overview', exact: true }).click()
    await page.locator('#monitoring-timeline').waitFor()
    await mark('05-monitoring', 7000)
    const orbitRow = page.locator('#monitoring-timeline details.decision').filter({ hasText: 'Orbit Desk' }).first()
    await orbitRow.locator('summary').click()
    await orbitRow.getByText('Match method').waitFor()
    await mark('06-match-decision', 8500)
    await page.getByText('Evaluation · 8 fictional cases').click()
    await mark('07-evaluation', 8500)

    await page.getByRole('link', { name: /^Alerts/ }).click()
    const card = page.locator('article.incident-card').filter({ hasText: 'orbitdesk.example' }).first()
    await card.getByText('Personal exposure: unknown.', { exact: false }).waitFor({ timeout: 30000 })
    await mark('08-orbit-alert', 8500)
    await card.getByText('2 more recommendations').click()
    await mark('09-recommendations', 8500)
    await card.getByText('Evidence 1', { exact: false }).first().scrollIntoViewIfNeeded()
    await mark('10-evidence', 10500)
    await card.getByRole('button', { name: 'Mark resolved' }).scrollIntoViewIfNeeded()
    await mark('11-acknowledge-ready', 5000)
    await card.getByRole('button', { name: 'Mark resolved' }).click()
    await card.waitFor({ state: 'detached' })
    await mark('12-orbit-removed-from-unresolved', 6000)
    await page.getByRole('button', { name: /^Acknowledged/ }).click()
    await card.getByText('Acknowledged', { exact: true }).waitFor()
    await mark('13-acknowledged', 7000)
    assert.deepEqual(errors, [])
    console.log('PASS V13 web journey, no page errors')
  } finally {
    const video = page.video()
    await context.close()
    fs.writeFileSync(path.join(out, 'web-shot-map.json'), JSON.stringify({ events, errors }, null, 2))
    console.log('VIDEO ' + await video.path())
    await browser.close()
  }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
