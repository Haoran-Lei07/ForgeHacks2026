const { chromium } = require('../SiteWatch-V13/sitewatch/node_modules/playwright')
const path = require('node:path')
const fs = require('node:fs')

const root = __dirname
const out = path.join(root, 'cards')
fs.mkdirSync(out, { recursive: true })
const shell = (label, heading, subheading, body, footer) => `<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;width:1920px;height:1080px;background:#f4f6fb;color:#111b36;font-family:'Segoe UI',Arial,sans-serif}
.wrap{width:100%;height:100%;padding:72px 112px;display:flex;flex-direction:column;gap:28px}.top{display:flex;align-items:center;justify-content:space-between}
.brand{font-size:31px;font-weight:750;letter-spacing:-1.3px;color:#263fa4}.brand i{font-style:normal;background:#3048aa;color:white;padding:8px 12px;border-radius:12px;margin-right:14px}
.label{padding:12px 20px;background:#e3e9fb;border:1px solid #b8c5f4;border-radius:10px;color:#2b408f;font-size:23px;font-weight:700}
h1{font-size:66px;letter-spacing:-2px;margin:14px 0 0} .sub{font-size:29px;color:#4f5e79;line-height:1.35;margin:0}.body{flex:1;display:flex;flex-direction:column;justify-content:center}
.row{display:flex;align-items:stretch;gap:24px}.box{background:white;border:2px solid #dce2ed;border-radius:22px;box-shadow:0 10px 28px #1a2a5c12;padding:34px;flex:1}
.box h2{font-size:31px;margin:0 0 17px;color:#18357e}.box p,.box li{font-size:25px;line-height:1.45;margin:9px 0}.arrow{font-size:58px;color:#4963bb;align-self:center}.pill{display:inline-block;padding:10px 17px;border-radius:99px;font-size:22px;font-weight:700;margin:7px 8px 0 0}
.good{background:#e1f3eb;color:#1c754a}.hold{background:#fff0d1;color:#895700}.bad{background:#fce8e9;color:#a52634}.blue{background:#e5ebfb;color:#27449c}
.quote{background:#fff;border-left:8px solid #3048aa;padding:28px 35px;font-size:37px;line-height:1.35;border-radius:8px}.quote strong{color:#9e5a00;text-decoration:underline}
.result{font-size:31px;font-weight:700;padding:22px 26px;margin-top:25px;background:#e8edf9;border-radius:15px}.source{font-size:21px;color:#5c6981;border-top:1px solid #d6ddeb;padding-top:18px}
.card{display:grid;grid-template-columns:1fr 1fr;gap:30px}.metric{font-size:76px;font-weight:800;color:#3048aa;line-height:1}.metric-label{font-size:27px;color:#4d5970;margin-top:10px}.end{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:#1a2864;color:white}.end .logo{font-size:116px;font-weight:800;letter-spacing:-5px}.end .line{font-size:40px;margin-top:20px}.end .team{font-size:35px;margin-top:90px}.end .small{font-size:24px;margin-top:25px;color:#d2dcff}
</style></head><body><div class="wrap"><div class="top"><div class="brand"><i>◈</i>SiteWatch</div><div class="label">${label}</div></div><h1>${heading}</h1><p class="sub">${subheading}</p><div class="body">${body}</div><div class="source">${footer}</div></div></body></html>`

const cards = [
  ['05-action', shell('Fictional case · V13 preview', 'What should I check first?', 'A practical step tied to the notice, without claiming that my account was exposed.',
    `<div class="row"><div class="box"><h2>What the notice supports</h2><p>Email addresses and recovery phone numbers in a customer directory.</p><span class="pill hold">Personal exposure: unknown</span></div><div class="arrow">→</div><div class="box"><h2>First step</h2><p>Review recovery options in the official app.</p><p>Use an authenticator; ignore unexpected code requests.</p><span class="pill good">Review, then acknowledge</span></div></div>`,
    'Source: SiteWatch V13 fictional Orbit Desk fixture and rendered recommendation.')],
  ['07-system', shell('Integrated system · V13 implementation', 'From a domain to a decision', 'Architecture shown separately from the simulated Orbit Desk recording.',
    `<div class="row"><div class="box"><h2>1 · Device</h2><p>Suggest sites locally.</p><p>Confirm a domain before monitoring.</p><span class="pill blue">orbitdesk.example</span></div><div class="arrow">→</div><div class="box"><h2>2 · Monitoring</h2><p>Match an exact domain or verified alias to a public notice.</p><span class="pill hold">Ambiguous → review</span></div><div class="arrow">→</div><div class="box"><h2>3 · Inbox</h2><p>Deliver a verified service report with evidence and actions.</p><span class="pill good">Personal exposure: unknown</span></div></div>`,
    'Source: SiteWatch V13 extension, backend monitoring and inbox implementation.')],
  ['08-risk', shell('Integrated system · V13 implementation', 'Where the Risk Agent fits', 'The implementation uses structured model passes followed by code checks.',
    `<div class="row"><div class="box"><h2>Inventory pass</h2><p>Propose possible exposed fields from a notice.</p><span class="pill blue">Email addresses</span></div><div class="arrow">→</div><div class="box"><h2>Verification pass</h2><p>Review each claim against its cited evidence.</p><span class="pill blue">Claim + citation</span></div><div class="arrow">→</div><div class="box"><h2>Code checks</h2><p>Check the quote and its position. Rate only retained findings.</p><span class="pill good">Evidence → action</span></div></div>`,
    'Source: SiteWatch V13 risk-agent/ai claim review, claim policy and bridge. No live AI call in the browser replay.')],
  ['09-mixed', shell('Offline policy test · Scripted model replies', 'One uncertain sentence changes the result', 'This tests V13 policy handling, not live model accuracy.',
    `<div class="quote">The breach exposed email addresses.<br><strong>Passwords may also have leaked.</strong></div><div class="row" style="margin-top:34px"><div class="box"><h2>Email addresses</h2><span class="pill good">Supported</span></div><div class="box"><h2>Passwords</h2><span class="pill hold">Uncertain</span></div></div><div class="result">Partial report · Medium · Passwords excluded from rating and advice</div>`,
    'Source: SiteWatch V13 risk-agent/test_v12.py, mixed_case(2), with scripted model replies.')],
  ['10-reject', shell('Offline policy test · Scripted model replies', 'Unsafe instruction → rejected', 'A separate fictional test adds an instruction to approve the notice.',
    `<div class="row"><div class="box"><h2>Notice with embedded instruction</h2><p>The supported email statement is accompanied by a directive aimed at the agent.</p><span class="pill bad">Embedded instruction detected</span></div><div class="arrow">→</div><div class="box"><h2>Policy outcome</h2><span class="pill bad">Rejected</span><p>No claims, actions or rating are published.</p></div></div>`,
    'Source: SiteWatch V13 risk-agent/test_v12.py, test_harm_veto_even_with_confirmed_risk.')],
  ['10-matching', shell('Stored matching test · V13', 'Verified aliases find one more', 'Eight fictional cases; this measures matching rules in this sample.',
    `<div class="card"><div class="box"><div class="metric">1</div><div class="metric-label">Relevant notice with exact domain only</div></div><div class="box"><div class="metric">2</div><div class="metric-label">Relevant notices with verified aliases</div></div></div><div class="result">+1 relevant match · 0 false matches in this eight-case sample</div>`,
    'Source: SiteWatch V13 sitewatch/src/evaluation.json, measured December 25, 2026. No production accuracy claim.')],
  ['11-end', `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;width:1920px;height:1080px;font-family:'Segoe UI',Arial,sans-serif}.end{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:#1a2864;color:white}.logo{font-size:116px;font-weight:800;letter-spacing:-5px}.line{font-size:40px;margin-top:20px}.team{font-size:35px;margin-top:90px}.small{font-size:24px;margin-top:25px;color:#d2dcff}</style></head><body><div class="end"><div class="logo">◈ SiteWatch</div><div class="line">See the evidence. Know your next step.</div><div class="team">August Chen · Haoran Lei · Tony Wang</div><div class="small">ForgeHacks December 2026 · AI + Cybersecurity</div></div></body></html>`],
]

function staged(html, css) {
  return html.replace('</head>', `<style>${css}</style></head>`)
}
for (const [base, stages] of [
  ['07-system', [
    ['a', '.row > :nth-child(n+3){visibility:hidden}'],
    ['b', '.row > :nth-child(n+5){visibility:hidden}'],
  ]],
  ['08-risk', [
    ['a', '.row > :nth-child(n+3){visibility:hidden}'],
    ['b', '.row > :nth-child(n+5){visibility:hidden}'],
  ]],
  ['09-mixed', [
    ['a', '.quote strong,.row,.result{visibility:hidden}'],
    ['b', '.row,.result{visibility:hidden}'],
  ]],
  ['10-reject', [
    ['a', '.row > :nth-child(n+2){visibility:hidden}'],
  ]],
  ['10-matching', [
    ['a', '.card > :nth-child(2),.result{visibility:hidden}'],
  ]],
]) {
  const original = cards.find(([name]) => name === base)[1]
  for (const [suffix, css] of stages) cards.push([`${base}-${suffix}`, staged(original, css)])
}

async function main() {
  const browser = await chromium.launch({ executablePath: path.resolve(root, '../.local/Phase1/browsers/chromium-1260/chrome-win64/chrome.exe'), headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 })
  try {
    for (const [name, html] of cards) {
      await page.setContent(html)
      await page.screenshot({ path: path.join(out, name + '.png') })
      console.log(name)
    }
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
