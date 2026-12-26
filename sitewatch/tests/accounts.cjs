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
 let id='alpha', resendCount=0
 try{
 await page.route('**/*',async route=>{
   const req=route.request(), url=new URL(req.url()), path=url.pathname
   if(extension && url.protocol==='chrome-extension:')return route.continue()
   if(url.origin==='https://app.example.com')return route.fulfill({path:dist+path})
   if(url.origin==='https://auth.example.com'){
     assert.equal(req.headers().apikey,'sb_publishable_fakeForTesting')
     if(path.endsWith('/signup'))return route.fulfill({json:{id,email:'a@example.com'}})
     if(path.endsWith('/resend')){resendCount++;return route.fulfill({json:{}})}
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
 await page.getByText(/Returned from the confirmation link/).waitFor()
 await page.goto(app+'/dashboard.html?error=access_denied&error_code=otp_expired')
 await page.getByRole('alert').filter({hasText:'This confirmation link could not be used'}).waitFor()
 assert.equal(new URL(page.url()).hash,'')
 if(!extension){
   for(const width of [320,380,1280]){
     await page.setViewportSize({width,height:width===1280?800:560})
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Sign-in page overflows at '+width+'px')
   }
   await page.reload()
   await btn('Sign in').waitFor()
   if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/login.png'})
 }
 await btn('Create an account').click()
 await fill('example-password')
 await btn('Show password').click()
 assert.equal(await page.getByLabel('Password',{exact:true}).getAttribute('type'),'text')
 await btn('Hide password').click()
 assert.equal(await page.getByLabel('Password',{exact:true}).getAttribute('type'),'password')
 if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/signup.png'})
 await btn('Create account').click()
 await page.getByText(/Check your email for/).waitFor()
 if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/verification.png'})
 await btn('Resend verification email').click()
 await page.getByRole('status').filter({hasText:'Confirmation email requested'}).waitFor()
 assert.equal(resendCount,1)
 await btn('Edit email address').click()
 await page.getByLabel('Email',{exact:true}).fill('changed@example.com')
 await page.getByLabel('Password',{exact:true}).fill('example-password')
 await btn('Create account').click()
 await page.getByText('changed@example.com',{exact:true}).waitFor()
 await btn("Back to sign in").click()
 await fill('incorrect')
 await btn('Sign in').click()
 await page.getByText(/Sign-in failed/).waitFor()
 if(!extension){
   await page.setViewportSize({width:380,height:560})
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   // Popup-sized page with the same account UI, without modifying the signed-in state.
   await page.goto(app+'/popup.html')
   await btn('Sign in').waitFor()
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/popup.png',fullPage:true})
   await btn('Create an account').click()
   await fill('example-password')
   await btn('Create account').click()
   await page.getByText(/Check your email for/).waitFor()
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   assert(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+2),'Verification should fit the default popup')
   if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/popup-verification.png',fullPage:true})
   await page.emulateMedia({colorScheme:'dark'})
   if(process.env.SITEWATCH_SCREENSHOTS)await page.screenshot({path:process.env.SITEWATCH_SCREENSHOTS+'/popup-dark.png',fullPage:true})
   await page.emulateMedia({colorScheme:'light'})
   await page.setViewportSize({width:320,height:560})
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   await page.setViewportSize({width:1280,height:800})
   await page.goto(app+'/dashboard.html')
   await btn('Sign in').waitFor()
 }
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
 console.log('PASS signup, verification link feedback, email editing/resend, password visibility, responsive account UI, rejected credentials, two users, bearer, reload, sign-out and cache isolation')
 }catch(e){console.log(await page.locator('body').innerText(),errors);throw e}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
