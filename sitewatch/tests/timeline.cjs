// Run after npm run build. All requests are intercepted.
const {chromium}=require('playwright')
const {resolve}=require('node:path')
const assert=require('node:assert/strict')
const origin='http://127.0.0.1:5173'
const now=new Date().toISOString()
const row={watch_id:'w',title:'Notes Example',revision:1,state:'held',method:'exact_domain',reason:'affected_domain_listed',source:'demo_fixture',review_reason:'citation_review',engine:'demo/gpt-5.4-mini/v7',detected:now,matched:now,queued:now,finished:now}
const monitoring={engine:row.engine,scheduler:'running',risk:'connected',last_beat:now,classifier:'openai',pending:0,failed:1,held:1,decisions:[row,{...row,title:'Example Holdings',state:'failed',error:'configuration_error',review_reason:null}],advisories:[{source:'Mozilla',state:'ok',success_at:now,title:'Example notice',url:'https://www.mozilla.org/security/advisories/'}]}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.SITEWATCH_CHROMIUM_PATH})
 try{
 const context=await browser.newContext({viewport:{width:1200,height:900}})
 context.setDefaultTimeout(5000)
 const errors=[]
 context.on('page',p=>p.on('pageerror',e=>errors.push(e.message)))
 await context.route('**/*',route=>{
   const url=new URL(route.request().url())
   if(url.origin===origin)return route.fulfill({path:resolve(__dirname,'../dist')+url.pathname})
   const json={
    '/v1/watchlist':{items:[{id:'w',domain:'notes.example',created_at:now,coverage:'mapped'}],source_health:'ok',last_success_at:now,monitoring},
    '/v1/alerts':{items:[],next_cursor:null},'/v1/services/aliases':{},
    '/v1/notifications':{minimum:'off',available:false}
   }[url.pathname]
   if(json)return route.fulfill({json})
   errors.push(url.pathname)
   return route.abort()
 })
 const p=await context.newPage()
 await p.goto(origin+'/onboarding.html')
 for(const name of ['Continue','Continue','Finish setup'])await p.getByRole('button',{name,exact:true}).click()
 await p.waitForURL('**/dashboard.html')
 await p.getByRole('link',{name:'Sites',exact:true}).click()
 const held=p.locator('.notice-link[href$="timeline=review"]')
 const panel=p.locator('#monitoring-timeline')
 const filter=panel.getByLabel('Filter decisions')
 await held.click()
 await panel.locator('.monitoring-badge.review').waitFor()
 assert.equal(await filter.inputValue(),'Under review')
 assert.equal(await panel.locator('details.decision').count(),1)
 await filter.selectOption('All decisions')
 await held.click()
 await p.waitForFunction(()=>document.querySelector('.monitoring-filter')?.value==='Under review')
 await panel.locator('.decision-summary').press('Enter')
 await panel.getByText('Why this report is held').waitFor()
 if(process.env.TIMELINE_PREVIEW)await panel.screenshot({path:process.env.TIMELINE_PREVIEW})
 await panel.locator('.feed-summary summary').click()
 await panel.getByText('Example notice').waitFor()
 await panel.locator('.monitoring-evaluation:not(.feed-summary) summary').click()
 await p.getByRole('button',{name:'Switch to dark theme'}).click()
 await p.setViewportSize({width:350,height:780})
 assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
 await p.locator('.notice-link[href$="timeline=failures"]').click()
 await panel.locator('.monitoring-badge.error').waitFor()
 assert.equal(await filter.inputValue(),'Failures')
 await p.goto(origin+'/popup.html')
 const [tab]=await Promise.all([context.waitForEvent('page'),held.click()])
 await tab.locator('#monitoring-timeline .monitoring-badge.review').waitFor()
 assert.equal(await tab.getByLabel('Filter decisions').inputValue(),'Under review')
 assert.deepEqual(errors,[])
 console.log('PASS filtered links, repeat clicks, keyboard expansion, advisory, narrow layout, popup navigation')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
