// Build with fixture origins only. All network traffic is intercepted.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const {resolve}=require('node:path')
const dist=resolve(__dirname,process.env.SITEWATCH_TEST_DIST||'../dist-accounts')
;(async()=>{
 const extension=process.argv.includes('--extension')
 const opts={executablePath:process.env.SITEWATCH_CHROMIUM_PATH}
 const browser=extension?await chromium.launchPersistentContext('',{...opts,channel:'chromium',headless:true,
   args:['--disable-background-networking','--disable-extensions-except='+dist,'--load-extension='+dist]
 }):await chromium.launch(opts)
 const page=await browser.newPage()
 const errors=[], calls=[]
 page.setDefaultTimeout(6000)
 page.on('pageerror',e=>errors.push(e.message))
 let id='alpha'
 try{
 await page.route('**/*',async route=>{
   const req=route.request(), url=new URL(req.url()), path=url.pathname
   if(extension && url.protocol==='chrome-extension:')return route.continue()
   if(url.origin==='https://app.example.com')return route.fulfill({path:dist+path})
   if(url.origin==='https://auth.example.com'){
     assert.equal(req.headers().apikey,'sb_publishable_fakeForTesting')
     if(path.endsWith('/signup'))return route.fulfill({json:{id,email:'a@example.com'}})
     if(path.endsWith('/logout'))return route.fulfill({status:204})
     if(path.endsWith('/token')){
       if(req.postDataJSON().password==='incorrect')return route.fulfill({status:400,json:{message:'Bad password'}})
       return route.fulfill({json:{access_token:'test-token-'+id,refresh_token:'test-refresh',expires_in:3600,token_type:'bearer',user:{id,email:id+'@example.com'}}})
     }
   }
   if(url.origin==='https://api.example.com'){
     calls.push(path)
     if(req.headers().authorization!=='Bearer test-token-'+id)errors.push('Incorrect bearer')
     if(path==='/v1/watchlist')return route.fulfill({json:{items:[{id,domain:id+'.example',created_at:new Date().toISOString(),coverage:'mapped'}],source_health:'ok',last_success_at:null}})
     if(path==='/v1/alerts')return route.fulfill({json:{items:[],next_cursor:null}})
     if(path==='/v1/services/aliases')return route.fulfill({json:{}})
     if(path==='/v1/notifications')return route.fulfill({json:{minimum:'off',available:false}})
   }
   errors.push('Unexpected destination '+url.origin+path)
   await route.abort()
 })
 const btn=name=>page.getByRole('button',{name,exact:true})
 const fill=async pwd=>{
   await page.getByLabel('Email',{exact:true}).fill(id+'@example.com')
   await page.getByLabel('Password',{exact:true}).fill(pwd)
 }
 let app='https://app.example.com'
 if(extension){
   const worker=browser.serviceWorkers()[0]??await browser.waitForEvent('serviceworker',{timeout:10000})
   app='chrome-extension://'+new URL(worker.url()).hostname
   for(const other of browser.pages())if(other!==page)await other.close()
 }
 await page.goto(app+'/dashboard.html#access_token=discard&refresh_token=discard')
 await btn('Sign in').waitFor()
 assert.equal(new URL(page.url()).hash,'')
 await btn('Create an account').click()
 await fill('example-password')
 await btn('Create account').click()
 await page.getByText(/Check your email for/).waitFor()
 await fill('incorrect')
 await btn('Sign in').click()
 await page.getByText(/Sign-in failed/).waitFor()
 assert.equal(calls.length,0)
 for(id of ['alpha','beta']){
   await fill('example-password')
   await btn('Sign in').click()
   await btn('Continue').click()
   await btn('Continue').click()
   await btn('Finish setup').click()
   await page.getByRole('link',{name:'Sites',exact:true}).click()
   await page.getByText(id+'.example',{exact:true}).waitFor()
   await page.reload()
   await page.getByText(id+'.example',{exact:true}).waitFor()
   const cache=extension?await page.evaluate(async()=>JSON.stringify(await chrome.storage.local.get(null))):await page.evaluate(()=>localStorage.getItem(Object.keys(localStorage).find(k=>k.startsWith('sitewatch-accounts:'))))
   assert(cache.includes(id+'.example')&&!cache.includes('test-token')&&!cache.includes('test-refresh'))
   if(id==='beta')assert(!cache.includes('alpha.example'))
   await page.getByRole('link',{name:'Settings',exact:true}).click()
   await btn('Sign out').click()
   await btn('Sign in').waitFor()
   await page.waitForFunction(async()=>![...Object.values(localStorage),globalThis.chrome?.storage?JSON.stringify(await chrome.storage.local.get(null)):''].some(value=>
     ['test-token','test-refresh','alpha.example','beta.example'].some(marker=>value.includes(marker))))

 }
 assert(calls.includes('/v1/alerts'))
 assert.deepEqual(errors,[])
 console.log('PASS signup, confirmation, rejected credentials, two users, bearer, reload, sign-out and cache isolation')
 }catch(e){console.log(await page.locator('body').innerText(),errors);throw e}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
