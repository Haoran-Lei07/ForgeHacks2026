import { beforeEach, describe, expect, it, vi } from 'vitest'
import { bulletinUrl } from '../src/services/backend'
import { siteWatch } from '../src/services/siteWatch'
import { defaultState, demoState } from '../src/services/mockData'
import type { Alert, Check } from '../src/services/forgeClient'

const store = new Map<string,string>()
vi.stubGlobal('localStorage',{getItem:(k:string)=>store.get(k)??null,setItem:(k:string,v:string)=>store.set(k,v)})
vi.stubGlobal('navigator',{onLine:true})
const json=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}})
const date='2026-12-01T00:00:00Z'
const stamp='2026-12-25T00:00:00Z'
const watch={id:'watch-a',domain:'notes.example',created_at:date,coverage:'mapped'}
const check:Check={id:'check-a',status:'done',matched_count:1,pending_reports:0,held_reports:0,source_health:'ok',last_success_at:stamp}
const alert:Alert={id:'alert-a',watch_id:watch.id,created_at:date,status:'unread',demo:true,
 service:{id:'service-a',name:'Notes Example',domain:'notes.example'},
 incident:{id:'incident-a',revision:1,kind:'breach',title:'Notes notice',occurred_on:'2026-11-01',published_at:'2026-12-01',data_classes:['Emails']},
 sources:[{id:'evidence-a',source:'demo_fixture',url:'https://notes.example/notice',excerpt:'Public incident notice.',retrieved_at:date}],
 report:{schema_version:'1.0',job_id:'job-a',revision:1,status:'verified',personal_exposure:'unknown',severity:'unknown',confidence:'moderate',claims:[{text:'A notice was published.',evidence_ids:['evidence-a']}],actions:['Review your account.'],notification_title:'Notes notice'}}
let watches:typeof watch[], inbox:Alert[], checkState:Check, failAdd:boolean, failWatch:boolean, health:'ok'|'stale', calls:{path:string;method:string;body:unknown;token:string|null;key:string|null}[]
beforeEach(()=>{
 store.clear()
 watches=[];inbox=[];checkState={...check};failAdd=false;failWatch=false;health='ok';calls=[]
 vi.stubGlobal('fetch',vi.fn(async (input:string,init:RequestInit={})=>{
  const url=new URL(input)
  expect(url.origin).toBe('http://127.0.0.1:8000')
  const headers=new Headers(init.headers)
  const token=headers.get('Authorization')
  const path=url.pathname
  const method=init.method??'GET'
  const body=init.body?JSON.parse(String(init.body)):undefined
  calls.push({path,method,body,token,key:headers.get('Idempotency-Key')})
  if(path==='/v1/services/aliases')return json({'app.notes.example':'notes.example'})
  if(path==='/v1/watchlist'){
    if(failWatch)throw new TypeError('offline')
    return json({items:token==='Bearer demo-a'?watches:[],source_health:health,last_success_at:stamp})
  }
  if(path==='/v1/watchlist/batch'){
    if(failAdd){failAdd=false;throw new TypeError('lost response')}
    watches=[watch]
    return json({items:[{...watch,result:'added'}],rejected:[],status:'queued',check_id:check.id},202)
  }
  if(path==='/v1/checks/check-a')return json(checkState)
  if(path==='/v1/alerts'){
    if(token!=='Bearer demo-a')return json({items:[],next_cursor:null})
    if(inbox.length>1&&!url.searchParams.has('cursor'))return json({items:inbox.slice(0,1),next_cursor:inbox[0].id})
    return json({items:url.searchParams.has('cursor')?inbox.slice(1):inbox,next_cursor:null})
  }
  if(path==='/v1/alerts/alert-a'&&method==='PATCH'){
    inbox=inbox.map(a=>a.id===alert.id?{...a,status:(body as {status:Alert['status']}).status}:a)
    return json({id:alert.id,status:body.status})
  }
  if(path==='/v1/watchlist/watch-a'&&method==='DELETE'){
    watches=[];inbox=[]
    return new Response(null,{status:204})
  }
  throw new Error('Unexpected endpoint '+path)
 }))
})
describe('Forge backend integration',()=>{
 it('shows only cited partial findings and drops stale or unqualified projections',async()=>{
  await siteWatch.connectBackend('demo-a')
  await siteWatch.addSite('notes.example')
  const partial:Alert={...alert,incident:{...alert.incident,data_classes:['Passwords','Email addresses']},
   report:{...alert.report,schema_version:'2.0',status:'partial',confidence:'limited',severity:'medium',
    scope_notes:['Only email addresses were verified.'],
    citations:[{claim_index:0,source_id:'evidence-a',field:'email_addresses',passage:1,form:'none',verdict:'exposed',start:0,end:23,offset_unit:'unicode_code_point'}],
    plan:[{id:'verify_messages',title:'Verify',priority:'monitor',reason:'Contact information',steps:['Check messages.'],done_when:'Checked',remaining_risk:'Phishing'}]}}
  inbox=[partial,{...partial,id:'stale',incident:{...partial.incident,revision:2}},
   {...partial,id:'missing',report:{...partial.report,scope_notes:[]}},
   {...partial,id:'uncited',report:{...partial.report,citations:[]}}]
  await siteWatch.runCheck()
  expect(await siteWatch.getIncidents()).toMatchObject([{dataExposed:['email addresses'],report:{status:'partial'}}])
 })
 it('keeps fictional mode separate and uses authenticated v1 endpoints when connected',async()=>{
  store.set('sitewatch-v1',JSON.stringify(demoState()))
  await siteWatch.runCheck()
  expect(calls).toEqual([])
  await siteWatch.connectBackend('demo-a')
  const s=await siteWatch.getState()
  expect(s.demo).toBe(false);expect(s.sites).toEqual([])
  expect(calls.every(c=>c.token==='Bearer demo-a')).toBe(true)
 })
 it('sends only the confirmed canonical domain, polls a pending report, then maps report and citations',async()=>{
  await siteWatch.connectBackend('demo-a')
  checkState={...check,pending_reports:1}
  await siteWatch.addSite('https://app.notes.example/settings?secret=test')
  const post=calls.find(c=>c.method==='POST')!
  expect(post.body).toEqual({domains:['notes.example'],origin:'manual'})
  expect(post.key).toBeTruthy()
  expect((await siteWatch.getState()).backend?.checks[check.id]?.pending_reports).toBe(1)
  expect((await siteWatch.getSites())[0]).toMatchObject({domain:watch.domain,watchId:watch.id,status:'Monitoring'})
  checkState=check;inbox=[alert,{...alert,id:'alert-b'},...(['unclear','rejected'] as const).map(status=>({...alert,id:status,report:{...alert.report,status}}))]
  await siteWatch.runCheck()
  expect((await siteWatch.getIncidents())).toHaveLength(2)
  expect((await siteWatch.getIncidents())[0]).toMatchObject({id:'alert-a',severity:'Unknown',report:alert.report,sources:alert.sources})
  expect((await siteWatch.getSites())[0].status).toBe('Needs attention')
  expect(calls.filter(c=>c.method==='POST')).toHaveLength(1)
 })
 it('collects automatic visits locally until the user confirms monitoring',async()=>{
  await siteWatch.connectBackend('demo-a')
  await siteWatch.onboard('automatic')
  const count=calls.length
  await siteWatch.recordVisit('https://app.notes.example/private?password=abc',false)
  expect(calls).toHaveLength(count)
  expect((await siteWatch.getSites())[0].watchId).toBeUndefined()
  await siteWatch.addSite('notes.example','discovery')
  expect(calls.find(c=>c.method==='POST')?.body).toEqual({domains:['notes.example'],origin:'discovery'})
  expect(await siteWatch.exportData()).not.toContain('password=abc')
 })
 it('reuses a persisted idempotency key after a lost response',async()=>{
  await siteWatch.connectBackend('demo-a')
  failAdd=true
  await expect(siteWatch.addSite('notes.example')).rejects.toThrow('Could not reach')
  await siteWatch.addSite('notes.example')
  const posts=calls.filter(c=>c.method==='POST')
  expect(posts).toHaveLength(2)
  expect(posts[0].key).toBe(posts[1].key)
  expect((await siteWatch.getState()).backend?.pendingBatch).toBeUndefined()
 })
 it('sends feedback and deletes subscriptions by backend IDs; does not reopen',async()=>{
  watches=[watch];inbox=[alert]
  await siteWatch.connectBackend('demo-a')
  await siteWatch.markResolved(alert.id)
  expect(calls.find(c=>c.method==='PATCH')?.body).toEqual({status:'resolved'})
  expect((await siteWatch.getIncidents())[0].resolved).toBe(true)
  expect((await siteWatch.getSites())[0].status).toBe('Needs attention')
  await expect(siteWatch.markResolved(alert.id,false)).rejects.toThrow('does not support')
  await siteWatch.markNotRelevant(alert.id)
  expect((await siteWatch.getIncidents())[0].feedback).toBe('not_relevant')
  expect((await siteWatch.getSites())[0].status).toBe('Monitoring')
  await siteWatch.deleteSites([watch.domain])
  expect(calls.some(c=>c.method==='DELETE'&&c.path==='/v1/watchlist/watch-a')).toBe(true)
  expect(await siteWatch.getSites()).toEqual([])
  expect(await siteWatch.getIncidents()).toEqual([])
 })
 it('handles stale sources and failed refreshes without discarding cached results',async()=>{
  watches=[watch];inbox=[alert]
  await siteWatch.connectBackend('demo-a')
  health='stale'
  await siteWatch.refresh()
  expect((await siteWatch.getState()).backend?.sourceHealth).toBe('stale')
  failWatch=true
  await expect(siteWatch.runCheck()).rejects.toThrow('Could not reach')
  expect((await siteWatch.getState()).backend?.error).toBeTruthy()
  expect(await siteWatch.getIncidents()).toHaveLength(1)
 })
 it('switches isolated identities and signs out without deleting backend data',async()=>{
  watches=[watch];inbox=[alert]
  await siteWatch.connectBackend('demo-a')
  await siteWatch.connectBackend('demo-b')
  expect(await siteWatch.getIncidents()).toEqual([])
  expect(await siteWatch.getSites()).toEqual([])
  expect(calls.at(-1)?.token).toBe('Bearer demo-b')
  await siteWatch.disconnectBackend()
  expect((await siteWatch.getState()).backend).toBeUndefined()
  expect(calls.some(c=>c.method==='DELETE')).toBe(false)
 })
 it('does not expire backend subscriptions due to local retention; delete all calls the server',async()=>{
  watches=[watch];inbox=[alert]
  store.set('sitewatch-v1',JSON.stringify(defaultState()))
  await siteWatch.connectBackend('demo-a')
  await siteWatch.updateSettings({retention:30})
  expect(await siteWatch.getSites()).toHaveLength(1)
  await siteWatch.deleteAll()
  expect(watches).toEqual([])
  expect(await siteWatch.getSites()).toEqual([])
 })
})

it('builds public notice links only on the HIBP domain',()=>{
 expect(bulletinUrl('Adobe')).toBe('https://haveibeenpwned.com/Breach/Adobe')
 for(const input of [null,'','..','//other.example','https://other.example','a%2fb','go?url=other']){
  expect(bulletinUrl(input)).toBeNull()
 }
})
