import {suggestion} from '../src/services/suggestions'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { normalizeDomain,isExcluded } from '../src/services/domain'
import { defaultState, demoState } from '../src/services/mockData'
import { siteWatch,urgentOrder } from '../src/services/siteWatch'
import type { WatchState } from '../src/types'
const store=new Map<string,string>()
vi.stubGlobal('localStorage',{getItem:(k:string)=>store.get(k)??null,setItem:(k:string,v:string)=>store.set(k,v)})
vi.stubGlobal('navigator',{onLine:true})
beforeEach(()=>store.clear())
const init=(s:WatchState)=>store.set('sitewatch-v1',JSON.stringify(s))
describe('domain-only storage',()=>{
 it('normalizes HTTP(S), drops path, query, fragment and port',()=>{
   expect(normalizeDomain('https://EXAMPLE.com:443/path?secret=abc#token')).toBe('example.com')
   expect(normalizeDomain('News.Example.com')).toBe('news.example.com')
 })
 it('rejects unsafe protocols, credentials, local and invalid domains',()=>{
   for(const value of ['file:///tmp/file','chrome://settings','https://user:pass@example.com/','http://localhost','https://127.0.0.1','a','foo.local','bad_.com']) expect(normalizeDomain(value)).toBeNull()
 })
 it('matches exact exclusions and subdomains only',()=>{
   expect(isExcluded('blog.example.com',['example.com'])).toBe(true)
   expect(isExcluded('notexample.com',['example.com'])).toBe(false)
 })
 it('never collects visits before consent, while paused, or in incognito',async()=>{
   init(defaultState())
   await siteWatch.recordVisit('https://public.example/secret',false)
   expect((await siteWatch.getSites()).length).toBe(0)
   await siteWatch.onboard('automatic')
   await siteWatch.recordVisit('https://public.example/secret',true)
   expect((await siteWatch.getSites()).length).toBe(0)
   await siteWatch.updateSettings({paused:true})
   await siteWatch.recordVisit('https://public.example/secret',false)
   expect((await siteWatch.getSites()).length).toBe(0)
   await siteWatch.updateSettings({paused:false})
   await siteWatch.recordVisit('https://public.example/secret?token=123',false)
   const exportData=await siteWatch.exportData()
   expect(exportData).toContain('public.example')
   expect(exportData).not.toContain('secret')
   expect(exportData).not.toContain('token=123')
 })
 it('exclusion removes matching sites and prevents future collection',async()=>{
   init(defaultState()); await siteWatch.onboard('automatic')
   await siteWatch.recordVisit('https://blog.example.com/path',false)
   await siteWatch.exclude('example.com')
   await siteWatch.recordVisit('https://blog.example.com/another',false)
   expect(await siteWatch.getSites()).toEqual([])
 })
})
describe('mock service',()=>{
 it('uses only fictional incident domains',()=>{
   const demo=demoState()
   expect(demo.incidents.every(i=>i.site.endsWith('.example')&&i.sourceLink.includes('.example/'))).toBe(true)
   expect(demo.incidents.filter(i=>!i.resolved).sort(urgentOrder)[0].severity).toBe('Critical')
 })
 it('does not report a real domain as checked',async()=>{
   init(defaultState());await siteWatch.addSite('example.com')
   await siteWatch.runCheck('example.com')
   expect((await siteWatch.getSites())[0]).toMatchObject({lastChecked:null,status:'Not checked yet'})
 })
 it('resolves and reopens a local alert',async()=>{
   init(demoState());await siteWatch.markResolved('demo-1')
   expect((await siteWatch.getIncidents()).find(i=>i.id==='demo-1')?.resolved).toBe(true)
   expect((await siteWatch.getSites()).find(s=>s.domain==='northstar-shop.example')?.status).toBe('At risk')
   await siteWatch.markResolved('demo-1',false)
   expect((await siteWatch.getSites()).find(s=>s.domain==='northstar-shop.example')?.status).toBe('At risk')
 })
 it('deletes related alerts, clears consent and resets records',async()=>{
   init(demoState());await siteWatch.deleteSites(['northstar-shop.example'])
   expect((await siteWatch.getIncidents()).some(i=>i.site==='northstar-shop.example')).toBe(false)
   await siteWatch.deleteAll()
   const s=await siteWatch.getState()
   expect(s.sites).toEqual([]);expect(s.incidents).toEqual([]);expect(s.settings.consented).toBe(false)
 })
 it('reports an offline error without updating checks',async()=>{
   init(demoState());vi.stubGlobal('navigator',{onLine:false})
   await expect(siteWatch.runCheck()).rejects.toThrow('offline')
   vi.stubGlobal('navigator',{onLine:true})
 })
})

it('rejects non-public suffixes before submission',()=>{
  for (const d of ['notes.invalid','abc.home.arpa','com.au','github.io']) expect(normalizeDomain(d)).toBeNull()
  expect(normalizeDomain('notes.example')).toBe('notes.example')
})

it('computes local suggestions without retaining a URL or confirming an account',async()=>{
  init(defaultState())
  await siteWatch.onboard('automatic')
  await siteWatch.recordVisit('https://github.com/settings/profile?private=123',false)
  const [site]=await siteWatch.getSites()
  expect(suggestion(site)).toBe('Review suggestion')
  expect(site.hasAccount).toBe(false)
  expect(site.watchId).toBeUndefined()
  expect(JSON.stringify(site)).not.toMatch(/profile|private/)
})
