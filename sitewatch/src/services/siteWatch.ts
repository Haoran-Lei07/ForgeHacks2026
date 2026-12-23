import type { Incident, Settings, Site, Status, WatchState } from '../types'
import { defaultState, demoState } from './mockData'
import { isExcluded, normalizeDomain } from './domain'

const KEY='sitewatch-v1'
export const isExtension = typeof chrome !== 'undefined' && !!chrome.runtime?.id && !!chrome.storage?.local
const now=()=>new Date().toISOString()
const severityRank = {Critical:0,High:1,Medium:2,Low:3}
export const urgentOrder = (a:Incident,b:Incident) => severityRank[a.severity]-severityRank[b.severity] || b.disclosedAt.localeCompare(a.disclosedAt)
const listeners=new Set<()=>void>()
function notify(){listeners.forEach(fn=>fn())}
if(isExtension) chrome.storage.onChanged.addListener((changes,area)=>{if(area==='local'&&KEY in changes) notify()})
else if(typeof window!=='undefined') window.addEventListener('storage',e=>{if(e.key===KEY) notify()})
async function read():Promise<WatchState>{
  if(isExtension) return ((await chrome.storage.local.get(KEY))[KEY] as WatchState|undefined) ?? defaultState()
  const raw=localStorage.getItem(KEY)
  if(raw){try{return JSON.parse(raw)}catch{/* Restore demo on malformed preview data. */}}
  return demoState()
}
async function write(value:WatchState){
  if(isExtension) await chrome.storage.local.set({[KEY]:value})
  else localStorage.setItem(KEY,JSON.stringify(value))
  notify()
}
let queue=Promise.resolve()
function change(fn:(state:WatchState)=>WatchState|Promise<WatchState>):Promise<WatchState>{
  const transaction=async()=>{const state=prune(await read());const value=await fn(state);await write(prune(value));return prune(value)}
  // Serialize storage read/modify/write across popup, dashboard, and service worker.
  if(typeof navigator!=='undefined'&&navigator.locks) return navigator.locks.request(KEY,transaction)
  const next=queue.then(transaction);queue=next.then(()=>undefined,()=>undefined);return next
}
function prune(state:WatchState):WatchState {
  if(!state.settings.retention) return state
  const cutoff=Date.now()-state.settings.retention*86400000
  const sites=state.sites.filter(s=>Date.parse(s.lastVisit??s.addedAt)>=cutoff).map(s=>({...s,visitHistory:s.visitHistory.filter(t=>Date.parse(t)>=cutoff),firstVisit:s.firstVisit&&Date.parse(s.firstVisit)<cutoff?(s.visitHistory.filter(t=>Date.parse(t)>=cutoff).at(-1)??null):s.firstVisit}))
  const kept=new Set(sites.map(s=>s.domain))
  return {...state,sites,incidents:state.incidents.filter(i=>kept.has(i.site))}
}
function blankSite(domain:string,visited=false):Site {
 const stamp=now()
 return {domain,favicon:null,firstVisit:visited?stamp:null,lastVisit:visited?stamp:null,lastChecked:null,status:'Not checked yet',hasAccount:false,addedAt:stamp,visitHistory:visited?[stamp]:[]}
}
function statusFor(site:Site, demo:boolean):Status {
 // A locally dismissed alert is not evidence that a security issue was fixed.
 const fixture=demo?demoState().sites.find(s=>s.domain===site.domain):undefined
 return fixture ? (fixture.status==='Not checked yet'?'No known issues':fixture.status) : 'Not checked yet'
}
const delay=(ms:number)=>new Promise(r=>setTimeout(r,ms))
export const siteWatch = {
  subscribe(fn:()=>void){listeners.add(fn);return ()=>{listeners.delete(fn)}},
  async getState(){const raw=await read();const clean=prune(raw);if(JSON.stringify(clean)!==JSON.stringify(raw))return change(state=>state);return clean},
  async getSites(){return (await this.getState()).sites},
  async getIncidents(){return (await this.getState()).incidents},
  async currentDomain(){
    if(!isExtension)return 'northstar-shop.example'
    const [tab]=await chrome.tabs.query({active:true,currentWindow:true})
    return tab?.incognito ? null : normalizeDomain(tab?.url??'')
  },
  async requestAutomaticPermission(){
    return !isExtension || await chrome.permissions.request({permissions:['tabs']})
  },
  async onboard(mode:'automatic'|'manual',domains:string[]=[]){
    const result=await change(s=>{
      const base=s.demo?{...defaultState(),settings:{...defaultState().settings,theme:s.settings.theme}}:s
      const state={...base,onboarded:true,demo:false,settings:{...base.settings,mode,consented:mode==='automatic',paused:false}}
      const valid=Array.from(new Set(domains.map(normalizeDomain).filter((d):d is string=>!!d)))
      return {...state,sites:[...state.sites,...valid.filter(d=>!state.sites.some(x=>x.domain===d)&&!isExcluded(d,state.settings.excludedDomains)).map(d=>blankSite(d))]}
    })
    if(mode==='manual'&&isExtension)await chrome.permissions.remove({permissions:['tabs']})
    return result
  },
  async loadDemo(){
    const current=await read()
    if(!current.demo&&current.sites.length)throw new Error('Export and delete your current data before replacing it with fictional demo data.')
    if(isExtension) await chrome.permissions.remove({permissions:['tabs']}).catch(()=>false)
    return change(()=>demoState())
  },
  async addSite(input:string){
    const domain=normalizeDomain(input)
    if(!domain)throw new Error('Enter a valid public domain, such as example.com.')
    return change(s=>{
      if(isExcluded(domain,s.settings.excludedDomains))throw new Error('This domain is excluded. Remove it from exclusions first.')
      if(s.sites.some(x=>x.domain===domain))throw new Error('This domain is already tracked.')
      return {...s,sites:[...s.sites,blankSite(domain)]}
    })
  },
  async recordVisit(input:string,incognito:boolean){
    if(incognito)return
    const domain=normalizeDomain(input)
    if(!domain)return
    // Avoid writing to storage at all before explicit opt-in.
    const {settings}=await read()
    if(!settings.consented||settings.mode!=='automatic'||settings.paused||isExcluded(domain,settings.excludedDomains))return
    return change(s=>{
      if(!s.settings.consented||s.settings.mode!=='automatic'||s.settings.paused||isExcluded(domain,s.settings.excludedDomains))return s
      const old=s.sites.find(x=>x.domain===domain)
      if(!old)return {...s,sites:[...s.sites,blankSite(domain,true)]}
      if(old.lastVisit&&Date.now()-Date.parse(old.lastVisit)<60000)return s
      const stamp=now()
      return {...s,sites:s.sites.map(x=>x.domain===domain?{...x,firstVisit:x.firstVisit??stamp,lastVisit:stamp,visitHistory:[stamp,...x.visitHistory].slice(0,50)}:x)}
    })
  },
  async checkUntracked(input:string){
    if(!normalizeDomain(input))throw new Error('No valid domain is available.')
    if(typeof navigator!=='undefined'&&!navigator.onLine)throw new Error('You are offline. Reconnect and try again.')
    await delay(550)
    return {status:'Not checked yet' as Status,lastChecked:null}
  },
  async runCheck(domain?:string){
    if(typeof navigator!=='undefined'&&!navigator.onLine)throw new Error('You are offline. Reconnect and try again.')
    await delay(550)
    return change(s=>({...s,lastFullCheck:domain?s.lastFullCheck:now(),sites:s.sites.map(x=>!domain||x.domain===domain?{...x,status:statusFor(x,s.demo),lastChecked:s.demo&&demoState().sites.some(d=>d.domain===x.domain)?now():null}:x)}))
  },
  async markResolved(id:string,resolved=true){
    return change(s=>{
      const incidents=s.incidents.map(i=>i.id===id?{...i,resolved}:i)
      return {...s,incidents}
    })
  },
  async setAccount(domain:string,hasAccount:boolean){return change(s=>({...s,sites:s.sites.map(x=>x.domain===domain?{...x,hasAccount}:x)}))},
  async deleteSites(domains:string[]){return change(s=>({...s,sites:s.sites.filter(x=>!domains.includes(x.domain)),incidents:s.incidents.filter(x=>!domains.includes(x.site))}))},
  async exclude(input:string){
    const domain=normalizeDomain(input)
    if(!domain)throw new Error('Enter a valid domain.')
    return change(s=>({...s,settings:{...s.settings,excludedDomains:Array.from(new Set([...s.settings.excludedDomains,domain]))},sites:s.sites.filter(x=>!isExcluded(x.domain,[domain])),incidents:s.incidents.filter(x=>!isExcluded(x.site,[domain]))}))
  },
  async removeExclusion(domain:string){return change(s=>({...s,settings:{...s.settings,excludedDomains:s.settings.excludedDomains.filter(x=>x!==domain)}}))},
  async updateSettings(patch:Partial<Settings>){return change(s=>({...s,settings:{...s.settings,...patch}}))},
  async disableAutomatic(){
    await change(s=>({...s,settings:{...s.settings,consented:false,mode:'manual',paused:false}}))
    if(isExtension)await chrome.permissions.remove({permissions:['tabs']})
  },
  async deleteAll(){
    await change(()=>({...defaultState(),onboarded:true}))
    if(isExtension)await chrome.permissions.remove({permissions:['tabs']})
  },
  async exportData(){return JSON.stringify(await this.getState(),null,2)}
}
