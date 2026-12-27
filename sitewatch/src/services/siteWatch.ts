import { recordSignal, pruneSignals } from './suggestions'
import type { Identity, Incident, Settings, Site, Status, WatchState } from '../types'
import { defaultState, demoState } from './mockData'
import { isExcluded, normalizeDomain } from './domain'
import { apiFor, blankSite, canonical, fetchSnapshot, friendlyError, newBackend, safeSnapshot, submitBatch } from './backend'
import { ForgeError, type Origin } from './forgeClient'

import {accounts,cacheKey,publicDemo} from './account'
import { publicDemoState, replayDemo, demoTarget } from './publicDemo'
const KEY=cacheKey
export const isExtension = typeof chrome !== 'undefined' && !!chrome.runtime?.id && !!chrome.storage?.local
const now=()=>new Date().toISOString()
const severityRank = {Critical:0,High:1,Medium:2,Low:3,Unknown:4}
export const urgentOrder = (a:Incident,b:Incident) => severityRank[a.severity]-severityRank[b.severity] || b.disclosedAt.localeCompare(a.disclosedAt)
const listeners=new Set<()=>void>()
function notify(){listeners.forEach(fn=>fn())}
if(isExtension) chrome.storage.onChanged.addListener((changes,area)=>{if(area==='local'&&KEY in changes) notify()})
else if(typeof window!=='undefined') window.addEventListener('storage',e=>{if(e.key===KEY) notify()})
async function read():Promise<WatchState>{
  if(isExtension) return ((await chrome.storage.local.get(KEY))[KEY] as WatchState|undefined) ?? defaultState()
  const raw=localStorage.getItem(KEY)
  if(raw){try{const state=JSON.parse(raw) as WatchState; if(!publicDemo||(!state.backend&&state.demo&&state.onboarded))return state}catch{/* Restore defaults on malformed preview data. */}}
  return publicDemo?publicDemoState():defaultState()
}
async function write(value:WatchState){
  if(isExtension) await chrome.storage.local.set({[KEY]:value})
  else localStorage.setItem(KEY,JSON.stringify(value))
  notify()
}
let queue=Promise.resolve()
function change(fn:(state:WatchState)=>WatchState|Promise<WatchState>):Promise<WatchState>{
  const transaction=async()=>{const state=prune(await read());const value=prune(await fn(state));await write(value);return value}
  // Serialize storage read/modify/write across popup, dashboard, and service worker.
  if(typeof navigator!=='undefined'&&navigator.locks) return navigator.locks.request(KEY,transaction)
  const next=queue.then(transaction);queue=next.then(()=>undefined,()=>undefined);return next
}
function prune(state:WatchState):WatchState {
  if(!state.settings.retention) return state
  const cutoff=Date.now()-state.settings.retention*86400000
  const sites=state.sites.filter(s=>s.watchId || Date.parse(s.lastVisit??s.addedAt)>=cutoff).map(s=> {
    const visitHistory=s.visitHistory.filter(t=>Date.parse(t)>=cutoff)
    return {...s,signalDays:pruneSignals(s,cutoff),visitHistory,firstVisit:s.firstVisit&&Date.parse(s.firstVisit)<cutoff?(visitHistory.at(-1)??null):s.firstVisit,
      lastVisit:s.lastVisit&&Date.parse(s.lastVisit)<cutoff?null:s.lastVisit}
  })
  const kept=new Set(sites.map(s=>s.domain))
  return {...state,sites,incidents:state.incidents.filter(i=>kept.has(i.site))}
}
function statusFor(site:Site, demo:boolean):Status {
 const fixture=demo?demoState().sites.find(s=>s.domain===site.domain):undefined
 return fixture ? (fixture.status==='Not checked yet'?'No known issues':fixture.status) : 'Not checked yet'
}
const delay=(ms:number)=>new Promise(r=>setTimeout(r,ms))
function validDomain(input:string, state:WatchState) {
  const normalized=normalizeDomain(input)
  if(!normalized) throw new Error('Enter a valid public domain, such as example.com.')
  if(publicDemo&&!normalized.endsWith('.example'))throw new Error('Use a fictional .example domain in the public demo.')
  const domain=publicDemo&&normalized==='app.notes.example'?demoTarget:canonical(normalized,state.backend)
  if(isExcluded(normalized,state.settings.excludedDomains)||isExcluded(domain,state.settings.excludedDomains))
    throw new Error('This domain is excluded. Remove it from exclusions first.')
  return domain
}
async function addConfirmed(state:WatchState, inputs:string[], origin:Origin='manual') {
  const domains=[...new Set(inputs.map(d=>validDomain(d,state)))]
  if(!domains.length) return state
  if(domains.length>100) throw new Error('Add at most 100 domains at a time.')
  if(state.backend) return submitBatch(state,domains,origin,write)
  return {...state,sites:[...state.sites,...domains.filter(d=>!state.sites.some(x=>x.domain===d)).map(d=>blankSite(d))]}
}
function removeLocal(state:WatchState, predicate:(site:Site)=>boolean):WatchState {
  const sites=state.sites.filter(s=>!predicate(s))
  const kept=new Set(sites.map(s=>s.domain))
  const backend=state.backend?{...state.backend,pendingBatch:undefined,monitoring:undefined}:undefined
  return {...state,backend,sites,incidents:state.incidents.filter(i=>kept.has(i.site)),...(publicDemo&&!kept.has(demoTarget)?{demoMonitoring:undefined}:{})}
}
async function removeMatching(state:WatchState, match:(domain:string)=>boolean, all=false):Promise<WatchState> {
  if(!state.backend) return removeLocal(state,s=>match(s.domain))
  const api=apiFor(state.backend.user)
  let current=state
  try {
    // Read the authoritative IDs, including subscriptions added in another client.
    const list=await api.watchlist()
    for(const watch of list.items.filter(w=>all||match(w.domain))) {
      try { await api.remove(watch.id) }
      catch(e) { if(!(e instanceof ForgeError && e.status===404))throw e }
      current=removeLocal(current,s=>s.watchId===watch.id||s.domain===watch.domain)
      await write(current)
    }
  } catch(e) {
    await write(await safeSnapshot(current))
    throw new Error(friendlyError(e))
  }
  return safeSnapshot(removeLocal(current,s=>all||match(s.domain)))
}
export const siteWatch = {
  subscribe(fn:()=>void){listeners.add(fn);return ()=>{listeners.delete(fn)}},
  async getState(){const raw=await read();const clean=prune(raw);if(JSON.stringify(clean)!==JSON.stringify(raw))return change(state=>state);return clean},
  async getSites(){return (await this.getState()).sites},
  async getIncidents(){return (await this.getState()).incidents},
  async currentDomain(){
    if(!isExtension)return publicDemo?demoTarget:'northstar-shop.example'
    const [tab]=await chrome.tabs.query({active:true,currentWindow:true})
    const domain=tab?.incognito ? null : normalizeDomain(tab?.url??'')
    return domain?canonical(domain,(await read()).backend):null
  },
  async requestAutomaticPermission(){
    return !isExtension || await chrome.permissions.request({permissions:['tabs']})
  },
  async connectBackend(user:Identity,keepTabsPermission=false){
    if(publicDemo)throw new Error('Public demo: backend connections are disabled.')
    if(accounts?!user.startsWith('account:'):user!=='demo-a'&&user!=='demo-b')throw new Error('Choose a local demo identity.')
    return change(async s=>{
      if(s.backend?.user===user){
        try{return await fetchSnapshot(s)}catch(e){throw new Error(friendlyError(e))}
      }
      // Never migrate local browsing records or another account's data automatically.
      const base={...defaultState(),onboarded:accounts?false:s.onboarded,settings:{...defaultState().settings,theme:s.settings.theme},backend:newBackend(user)}
      try{
        const next=await fetchSnapshot(base)
        if(isExtension&&!keepTabsPermission&&(s.backend||s.settings.consented))await chrome.permissions.remove({permissions:['tabs']}).catch(()=>false)
        return next
      }catch(e){throw new Error(friendlyError(e))}
    })
  },
  async clearAccount(){
    if(!accounts)return
    await change(()=>defaultState())
    if(isExtension)await chrome.permissions.remove({permissions:['tabs']}).catch(()=>false)
  },
  async disconnectBackend(keepTabsPermission=false){
    const result=await change(s=>({...defaultState(),onboarded:true,settings:{...defaultState().settings,theme:s.settings.theme}}))
    if(isExtension&&!keepTabsPermission)await chrome.permissions.remove({permissions:['tabs']}).catch(()=>false)
    return result
  },
  async refresh(){
    // Background collection never calls this; only an open UI refreshes.
    if(!(await read()).backend)return this.getState()
    return change(s=>s.backend?safeSnapshot(s):s)
  },
  async onboard(mode:'automatic'|'manual',domains:string[]=[]){
    const result=await change(async s=>{
      const base=s.demo?{...defaultState(),settings:{...defaultState().settings,theme:s.settings.theme}}:s
      const next=await addConfirmed(base,domains)
      return {...next,onboarded:true,demo:false,settings:{...next.settings,mode,consented:mode==='automatic',paused:false}}
    })
    if(mode==='manual'&&isExtension)await chrome.permissions.remove({permissions:['tabs']})
    return result
  },
  async loadDemo(){
    if(publicDemo)return change(()=>publicDemoState())
    const current=await read()
    if(current.backend||(!current.demo&&current.sites.length))throw new Error('Disconnect and clear local records before opening fictional demo data.')
    if(isExtension) await chrome.permissions.remove({permissions:['tabs']}).catch(()=>false)
    return change(()=>demoState())
  },
  async addSite(input:string,origin:Origin='manual'){
    return change(s=>addConfirmed(s,[input],origin))
  },
  async recordVisit(input:string,incognito:boolean){
    if(incognito)return
    const normalized=normalizeDomain(input)
    if(!normalized)return
    const {settings}=await read()
    if(!settings.consented||settings.mode!=='automatic'||settings.paused||isExcluded(normalized,settings.excludedDomains))return
    return change(s=>{
      const domain=canonical(normalized,s.backend)
      if(!s.settings.consented||s.settings.mode!=='automatic'||s.settings.paused||isExcluded(normalized,s.settings.excludedDomains)||isExcluded(domain,s.settings.excludedDomains))return s
      const old=s.sites.find(x=>x.domain===domain)
      if(!old)return {...s,sites:[...s.sites,recordSignal(blankSite(domain,true),input)]}
      if(old.lastVisit&&Date.now()-Date.parse(old.lastVisit)<60000)return {...s,sites:s.sites.map(x=>x===old?recordSignal(old,input):x)}
      const stamp=now()
      return {...s,sites:s.sites.map(x=>x.domain===domain?{...recordSignal(x,input),firstVisit:x.firstVisit??stamp,lastVisit:stamp,visitHistory:[stamp,...x.visitHistory].slice(0,50)}:x)}
    })
  },
  async checkUntracked(input:string){
    if(!normalizeDomain(input))throw new Error('No valid domain is available.')
    if((await read()).backend)throw new Error('Confirm monitoring this domain before checking. The backend has no untracked-site lookup.')
    if(typeof navigator!=='undefined'&&!navigator.onLine)throw new Error('You are offline. Reconnect and try again.')
    return {status:'Not checked yet' as Status,lastChecked:null}
  },
  async requestCheck(domain?:string,retry=false){
    return change(async s=>{
      if(!s.backend)throw new Error('Connect to the backend first.')
      const id=domain?s.sites.find(site=>site.domain===domain)?.watchId:undefined
      if(domain&&!id)throw new Error('Confirm monitoring this domain first.')
      if(!s.sites.some(site=>site.watchId))throw new Error('Add a monitored site first.')
      try{
        const {check_id}=await apiFor(s.backend.user).scan(id,retry)
        const result={...s,backend:{...s.backend,checks:{...s.backend.checks,[check_id]:null}}}
        await write(result)
        return safeSnapshot(result)
      }catch(e){throw new Error(friendlyError(e))}
    })
  },
  async runCheck(domain?:string){
    if(publicDemo){
      const start=now()
      const initial=await read()
      if(domain&&domain!==demoTarget || !initial.sites.some(s=>s.domain===demoTarget))
        throw new Error('Add notes.example and check it to replay the fictional notice. Other domains are not scanned.')
      await change(s=>replayDemo(s,'queued',start,domain))
      await delay(700)
      await change(s=>replayDemo(s,'processing',start,domain))
      await delay(900)
      return change(s=>replayDemo(s,'completed',start,domain))
    }
    if(typeof navigator!=='undefined'&&!navigator.onLine)throw new Error('You are offline. Reconnect and try again.')
    if((await read()).backend){
      const result=await this.refresh()
      if(result.backend?.error)throw new Error(result.backend.error)
      return result
    }
    await delay(150)
    return change(s=>({...s,lastFullCheck:domain?s.lastFullCheck:s.demo?now():null,sites:s.sites.map(x=>!domain||x.domain===domain?{...x,status:statusFor(x,s.demo),lastChecked:s.demo&&demoState().sites.some(d=>d.domain===x.domain)?now():null}:x)}))
  },
  async markResolved(id:string,resolved=true){
    return change(async s=>{
      if(s.backend){
        if(!resolved)throw new Error('The backend does not support reopening alerts.')
        return thisFeedback(s,id,'resolved')
      }
      return {...s,incidents:s.incidents.map(i=>i.id===id?{...i,resolved}:i)}
    })
  },
  async markNotRelevant(id:string){return change(s=>s.backend?thisFeedback(s,id,'not_relevant'):{...s,incidents:s.incidents.map(i=>i.id===id?{...i,resolved:true}:i)})},
  async setAccount(domain:string,hasAccount:boolean){return change(s=>({...s,sites:s.sites.map(x=>x.domain===domain?{...x,hasAccount}:x)}))},
  async deleteSites(domains:string[]){return change(s=>removeMatching(s,d=>domains.includes(d)))},
  async exclude(input:string){
    const domain=normalizeDomain(input)
    if(!domain)throw new Error('Enter a valid domain.')
    return change(async s=>{
      const exclusions=[...new Set([...s.settings.excludedDomains,domain,canonical(domain,s.backend)])]
      const next=await removeMatching(s,d=>isExcluded(d,exclusions))
      return {...next,settings:{...next.settings,excludedDomains:exclusions}}
    })
  },
  async removeExclusion(domain:string){return change(s=>({...s,settings:{...s.settings,excludedDomains:s.settings.excludedDomains.filter(x=>x!==domain)}}))},
  async updateSettings(patch:Partial<Settings>){return change(s=>({...s,settings:{...s.settings,...patch}}))},
  async disableAutomatic(){
    await change(s=>({...s,settings:{...s.settings,consented:false,mode:'manual',paused:false}}))
    if(isExtension)await chrome.permissions.remove({permissions:['tabs']})
  },
  async deleteAll(){
    await change(async s=>{
      if(s.backend)await removeMatching(s,()=>true,true)
      return {...defaultState(),onboarded:true,demo:publicDemo,backend:s.backend?newBackend(s.backend.user):undefined}
    })
    if(isExtension)await chrome.permissions.remove({permissions:['tabs']})
  },
  async exportData(){return JSON.stringify(await this.getState(),null,2)}
}
async function thisFeedback(s:WatchState,id:string,status:'resolved'|'not_relevant') {
  try {
    await apiFor(s.backend!.user).feedback(id,status)
    return safeSnapshot({...s,incidents:s.incidents.map(i=>i.id===id?{...i,resolved:true,feedback:status}:i)})
  }catch(e){throw new Error(friendlyError(e))}
}
