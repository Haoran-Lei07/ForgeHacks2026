import { describe, expect, it, vi } from 'vitest'
import { siteWatch } from '../src/services/siteWatch'

// Opt in ONLY with a fresh, disposable backend demo database.
// This tests public demo-a / demo-b; it adds and removes notes.example.
const live = process.env.SITEWATCH_LIVE_TEST === '1' ? describe : describe.skip
live('running Forge demo integration',()=>{
 it('adds, waits for analysis, reads evidence, acknowledges, checks isolation and removes',async()=>{
  const store=new Map<string,string>()
  vi.stubGlobal('localStorage',{getItem:(k:string)=>store.get(k)??null,setItem:(k:string,v:string)=>store.set(k,v)})
  vi.stubGlobal('navigator',{onLine:true})
  await siteWatch.connectBackend('demo-a')
  expect((await siteWatch.getSites()).some(s=>s.domain==='mail.example')).toBe(true)
  expect((await siteWatch.getSites()).some(s=>s.domain==='notes.example')).toBe(false)
  try {
   await siteWatch.addSite('app.notes.example')
   let notes=(await siteWatch.getSites()).find(s=>s.domain==='notes.example')
   expect(notes?.watchId).toBeTruthy()
   let incident=(await siteWatch.getIncidents()).find(i=>i.site==='notes.example')
   for(let attempt=0;!incident&&attempt<20;attempt++){
    await new Promise(r=>setTimeout(r,1000))
    await siteWatch.runCheck()
    incident=(await siteWatch.getIncidents()).find(i=>i.site==='notes.example')
   }
   expect(incident?.report?.personal_exposure).toBe('unknown')
   expect(incident?.sources?.length).toBeGreaterThan(0)
   await siteWatch.markResolved(incident!.id)
   expect((await siteWatch.getIncidents()).find(i=>i.id===incident!.id)?.feedback).toBe('resolved')
   await siteWatch.connectBackend('demo-b')
   expect((await siteWatch.getIncidents()).some(i=>i.id===incident!.id)).toBe(false)
   await siteWatch.connectBackend('demo-a')
   expect((await siteWatch.getIncidents()).find(i=>i.id===incident!.id)?.feedback).toBe('resolved')
  } finally {
   await siteWatch.connectBackend('demo-a')
   await siteWatch.deleteSites(['notes.example'])
  }
  expect((await siteWatch.getSites()).some(s=>s.domain==='notes.example')).toBe(false)
  expect((await siteWatch.getIncidents()).some(i=>i.site==='notes.example')).toBe(false)
 },60000)
})
