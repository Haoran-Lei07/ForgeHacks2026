const path = require('node:path')
const fs = require('node:fs')
process.env.PLAYWRIGHT_BROWSERS_PATH = path.resolve(__dirname, '../.local/Phase1/browsers')
const { chromium } = require('../SiteWatch-V13/sitewatch/node_modules/playwright')
async function main() {
  const out = path.join(__dirname, 'recordings')
  const browser = await chromium.launch({ executablePath: path.resolve(__dirname, '../.local/Phase1/browsers/chromium-1260/chrome-win64/chrome.exe'), headless: true, args: ['--disable-background-networking'] })
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: out, size: { width: 1920, height: 1080 } } })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  try {
    await page.goto('http://127.0.0.1:5193/start.html', { waitUntil: 'networkidle' })
    await page.waitForURL('**/dashboard.html')
    await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
    const orbit = page.locator('#monitoring-timeline details.decision').filter({ hasText: 'Orbit Desk' }).first()
    await orbit.locator('summary').click()
    await orbit.getByText('Inbox status').waitFor()
    console.log('FEEDBACK ' + (await orbit.innerText()).slice(0, 500))
    await page.getByText('Evaluation · 8 fictional cases').click()
    await page.getByText('With aliases', { exact: true }).waitFor()
    await page.screenshot({ path: path.join(out, '17-evaluation-after-acknowledgement.png') })
    console.log('SHOT 17-evaluation-after-acknowledgement')
    await page.waitForTimeout(7500)
    if (errors.length) throw new Error(errors.join('; '))
  } finally {
    const video = page.video()
    await context.close()
    console.log('VIDEO ' + await video.path())
    await browser.close()
  }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
