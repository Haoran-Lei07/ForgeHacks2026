const {chromium}=require('playwright');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
const path=resolve(__dirname,'../dist');
const channel='chromium';
if(process.env.SITEWATCH_LIVE_TEST!=='1')throw Error('Requires an isolated demo database and SITEWATCH_LIVE_TEST=1');
(async()=>{
 const api='http://127.0.0.1:8000/v1/watchlist'
 const headers={Authorization:'Bearer demo-a'}
 const list=async()=> (await (await fetch(api,{headers})).json()).items
 if((await list()).some(w=>w.domain==='notes.example'))throw Error('Use a fresh test instance')
 const ctx=await chromium.launchPersistentContext('',{channel,executablePath:process.env.SITEWATCH_CHROMIUM_PATH,headless:true,viewport:{width:1440,height:960},args:['--disable-background-networking','--disable-extensions-except='+path,'--load-extension='+path]});
 try{
 const sw=ctx.serviceWorkers().find(w=>w.url().startsWith('chrome-extension:'))??await ctx.waitForEvent('serviceworker',{predicate:w=>w.url().startsWith('chrome-extension:'),timeout:8000});
 const origin='chrome-extension://'+new URL(sw.url()).hostname;
 const page=await ctx.newPage();
 const errors=[],posts=[];
 page.on('pageerror',e=>errors.push(e.name));
 page.on('request',r=>{if(r.url().endsWith('/watchlist/batch'))posts.push(r.postDataJSON())});
 page.setDefaultTimeout(12000);
 await page.goto(origin+'/onboarding.html');
 const manifest=await page.evaluate(()=>chrome.runtime.getManifest());
 assert.equal(manifest.name,'SiteWatch');
 assert.equal(manifest.manifest_version,3);
 console.log('PASS',channel,'MV3 service worker and onboarding');
 const button=name=>page.getByRole('button',{name,exact:true});
 await button('Continue').click();
 await button('Continue').click();
 await button('Finish setup').click();
 await page.waitForURL('**/dashboard.html');
 await page.getByText('Local backend demo · demo-a').waitFor();
 await page.getByRole('link',{name:'Sites',exact:true}).click();
 await page.getByText('mail.example',{exact:true}).waitFor();
 if(!await page.getByText('notes.example',{exact:true}).count()){
   await button('Add site').click();
   await page.getByRole('textbox',{name:'Domain',exact:true}).fill('https://app.notes.example/private?token=never-send');
   await page.locator('form').getByRole('button',{name:'Add site',exact:true}).click();
   await page.getByText('notes.example',{exact:true}).waitFor();
   assert.deepEqual(posts,[{domains:['notes.example'],origin:'manual'}]);
   console.log('PASS confirmed domain only');
 }
 await page.getByRole('link',{name:/^Alerts/}).click();
 const card=page.locator('article.incident-card').filter({hasText:'notes.example'});
 const outcome=await Promise.race([
   card.getByText('Personal exposure: unknown.',{exact:false}).waitFor({timeout:90000}).then(()=>'verified'),
   page.getByText('held for review.',{exact:false}).waitFor({timeout:90000}).then(()=>'held')
 ]);
 if(outcome!=='verified') throw Error('Report held for review');
 await card.getByText('Evidence 1 ·',{exact:false}).waitFor();
 await card.getByText('Recommended actions',{exact:true}).waitFor();
 await page.getByRole('link',{name:'Overview',exact:true}).click()
 await page.getByText(/Fictional catalog only/).waitFor()
 await page.getByLabel('Filter decisions').selectOption({label:'Under review'})
 const review=page.locator('details.decision').filter({hasText:'Example Holdings'})
 await review.locator('summary').click()
 await review.getByText(/Candidate reviewed by gpt-6.1-terra/).waitFor()
 await page.getByLabel('Filter decisions').selectOption({label:'All decisions'})
 await page.getByText('Verified',{exact:true}).first().waitFor()
 console.log('PASS monitoring and risk decisions')
 const cached=await page.evaluate(async()=>{const s=(await chrome.storage.local.get('sitewatch-v1'))['sitewatch-v1'];return {user:s.backend.user,alerts:s.incidents.length,status:s.incidents[0].report.status,severity:s.incidents[0].report.severity}});
 assert.deepEqual(cached,{user:'demo-a',alerts:1,status:'verified',severity:'medium'});
 console.log('PASS storage and alert',cached);
 await page.goto(origin+'/popup.html');
 await page.getByText('Local backend demo · demo-a').waitFor();
 const opened=ctx.waitForEvent('page',{timeout:8000});
 await button('Open dashboard').click();
 const dashboard=await opened;
 await dashboard.waitForURL('**/dashboard.html',{timeout:8000});
 await dashboard.getByText('Local backend demo · demo-a').waitFor({timeout:8000});
 assert.deepEqual(errors,[]);
 console.log('PASS popup to dashboard, no page errors');
 }finally{
   await ctx.close()
   const added=(await list()).find(w=>w.domain==='notes.example')
   if(added)assert.equal((await fetch(api+'/'+added.id,{headers,method:'DELETE'})).status,204)
 }
})().catch(e=>{console.error(e.message.slice(0,450));process.exitCode=1});
