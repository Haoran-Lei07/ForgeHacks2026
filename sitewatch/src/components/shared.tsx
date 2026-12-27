import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { AlertCircle, AlertTriangle, ArrowUpRight, CheckCircle2, CircleHelp, Clock3, Globe2, LoaderCircle, Moon, PauseCircle, Shield, ShieldAlert, Sun, WifiOff, X } from 'lucide-react'
import type { Incident, Severity, Site, Status, WatchState } from '../types'
import { accounts, publicDemo } from '../services/account'
import { siteWatch } from '../services/siteWatch'

export const statuses:Status[]=['At risk','Needs attention','No known issues','Monitoring','Not checked yet']
export const severityList:Severity[]=['Critical','High','Medium','Low','Unknown']
const statusConfig={ 'At risk':{icon:ShieldAlert,tone:'red'},'Needs attention':{icon:AlertTriangle,tone:'amber'},'No known issues':{icon:CheckCircle2,tone:'grey'},'Monitoring':{icon:Shield,tone:'grey'},'Not checked yet':{icon:CircleHelp,tone:'grey'} }
export const formatDate=(date:string|null)=>date?new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',year:'numeric'}).format(new Date(/^\d{4}-\d{2}-\d{2}$/.test(date)?date+'T12:00:00':date)):'—'
export function relative(date:string|null){
 if(!date)return 'Never'
 const minutes=Math.max(0,Math.floor((Date.now()-Date.parse(date))/60000))
 if(minutes<1)return 'Just now'
 if(minutes<60)return minutes+'m ago'
 if(minutes<1440)return Math.floor(minutes/60)+'h ago'
 if(minutes<10080)return Math.floor(minutes/1440)+'d ago'
 return formatDate(date)
}
export function Brand({small=false}:{small?:boolean}){return <div className="brand"><img src="./icons/icon-48.png" alt="" width={small?30:37} height={small?30:37}/><span>Site<span className="brand-accent">Watch</span></span></div>}
export function StatusBadge({status}:{status:Status}){const {icon:Icon,tone}=statusConfig[status];return <span className={'status-badge '+tone}><Icon size={14} aria-hidden="true"/>{status}</span>}
export function SeverityBadge({severity}:{severity:Severity}){return <span className={'severity '+(severity==='Critical'||severity==='High'?'red':severity==='Medium'?'amber':'grey')}><span className="severity-dot" aria-hidden="true"/>{severity}</span>}
export function SiteIcon({site,domain,size=36}:{site?:Site,domain?:string,size?:number}){const name=site?.domain??domain??'';return <span className="site-icon" style={{width:size,height:size}}>{site?.favicon?<img src={'./'+site.favicon} alt="" width={size} height={size}/>:<span aria-hidden="true">{name.charAt(0).toUpperCase()||<Globe2 size={18}/>}</span>}</span>}
export function Toggle({checked,onChange,label,disabled=false}:{checked:boolean,onChange:(v:boolean)=>void,label:string,disabled?:boolean}){return <button className={'toggle '+(checked?'on':'')} role="switch" aria-checked={checked} aria-label={label} onClick={()=>onChange(!checked)} disabled={disabled}><span/></button>}
export function StatePanel({kind='empty',title,description,action}:{kind?:'empty'|'loading'|'error'|'offline'|'paused',title:string,description?:string,action?:ReactNode}){const Icon=kind==='loading'?LoaderCircle:kind==='error'?AlertCircle:kind==='offline'?WifiOff:kind==='paused'?PauseCircle:Globe2;return <div className="state-panel" role={kind==='error'?'alert':'status'}><div className="state-icon"><Icon size={26} className={kind==='loading'?'spin':''}/></div><h3>{title}</h3>{description&&<p>{description}</p>}{action}</div>}
type ContextType={state:WatchState|null,loading:boolean,offline:boolean,error:string|null,notice:string|null,busy:boolean,run:(task:()=>Promise<unknown>,message?:string)=>Promise<boolean>,reload:()=>Promise<void>,dismiss:()=>void}
const AppContext=createContext<ContextType|null>(null)
export const useApp=()=>{const ctx=useContext(AppContext);if(!ctx)throw new Error('Missing provider');return ctx}
export function AppProvider({children}:{children:ReactNode}){
 const [state,setState]=useState<WatchState|null>(null),[loading,setLoading]=useState(true),[offline,setOffline]=useState(!navigator.onLine),[error,setError]=useState<string|null>(null),[notice,setNotice]=useState<string|null>(null),[busy,setBusy]=useState(false)
 const reload=useCallback(async()=>{try{setState(await siteWatch.getState())}catch(e){setError(e instanceof Error?e.message:'Could not load SiteWatch.')}finally{setLoading(false)}},[])
 useEffect(()=>{void reload();const unsubscribe=siteWatch.subscribe(()=>void reload());const update=()=>setOffline(!navigator.onLine);window.addEventListener('online',update);window.addEventListener('offline',update);return()=>{unsubscribe();window.removeEventListener('online',update);window.removeEventListener('offline',update)}},[reload])
 // Reschedule immediately when a new batch introduces pending work, even if
 // the current idle timer was already set for 30 seconds.
 const hasPending=!!state?.backend?.monitoring?.pending||Object.values(state?.backend?.checks??{}).some(c=>!c||c.status==='queued'||c.status==='running'||c.pending_reports>0)
 useEffect(()=>{
   if(!state?.backend?.user || offline)return
   let cancelled=false, timer:ReturnType<typeof setTimeout>
   async function sync(){
     try{
       const next=await siteWatch.refresh()
       if(cancelled)return
       const pending=!!next.backend?.monitoring?.pending||Object.values(next.backend?.checks??{}).some(c=>!c||c.status==='queued'||c.status==='running'||c.pending_reports>0)
       timer=setTimeout(sync,pending?5000:30000)
     }catch{if(!cancelled)timer=setTimeout(sync,30000)}
   }
   void sync()
   return()=>{cancelled=true;clearTimeout(timer)}
 },[state?.backend?.user,offline,hasPending])
 useEffect(()=>{const preference=state?.settings.theme??'system';const mq=matchMedia('(prefers-color-scheme: dark)');const apply=()=>{const dark=preference==='dark'||(preference==='system'&&mq.matches);document.documentElement.classList.toggle('dark',dark);document.documentElement.style.colorScheme=dark?'dark':'light'};apply();mq.addEventListener('change',apply);return()=>mq.removeEventListener('change',apply)},[state?.settings.theme])
 useEffect(()=>{if(notice){const timer=setTimeout(()=>setNotice(null),4000);return()=>clearTimeout(timer)}},[notice])
 async function run(task:()=>Promise<unknown>,message?:string){setBusy(true);setError(null);try{await task();await reload();if(message)setNotice(message);return true}catch(e){setError(e instanceof Error?e.message:'Something went wrong. Try again.');return false}finally{setBusy(false)}}
 return <AppContext.Provider value={{state,loading,offline,error,notice,busy,run,reload,dismiss:()=>{setError(null);setNotice(null)}}}>{children}</AppContext.Provider>
}
export function NoticeLink({to,label}:{to:string,label:string}){
 const popup=location.pathname.endsWith('/popup.html')
 return <> <a className="notice-link" href={(popup?'./dashboard.html':'')+'#'+to}
   target={popup?'_blank':undefined} rel={popup?'noopener noreferrer':undefined}
   onClick={event=>{
     if(!popup && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && location.hash==='#'+to){
       event.preventDefault()
       window.dispatchEvent(new Event('sitewatch:navigate'))
     }
   }}>{label}</a></>
}
export function Feedback(){const {error,notice,offline,state,dismiss}=useApp();return <div className="feedback" aria-live="polite">{offline&&<div className="banner warning"><WifiOff size={17}/><span>Offline — stored data is available. Checks are unavailable.</span></div>}{publicDemo&&<div className="banner muted"><Shield size={17}/><span>Interactive fictional demo. No live security checks, account access, or paid AI calls.</span></div>}{state?.backend&&<BackendFeedback state={state}/>}
 {state?.settings.paused&&<div className="banner muted"><PauseCircle size={17}/><span>Tracking paused. Existing sites are still available.<NoticeLink to="settings?section=tracking" label="Settings → Tracking"/></span></div>}{error&&<div className="banner warning" role="alert"><AlertCircle size={17}/><span>{error}</span><button className="icon-btn" aria-label="Dismiss error" onClick={dismiss}><X size={16}/></button></div>}{notice&&<div className="banner success" role="status"><CheckCircle2 size={17}/><span>{notice}</span><button className="icon-btn" aria-label="Dismiss message" onClick={dismiss}><X size={16}/></button></div>}</div>}
function BackendFeedback({state}:{state:WatchState}){
 const backend=state.backend!
 const checks=Object.values(backend.checks)
 const working=checks.some(c=>!c||c.status==='queued'||c.status==='running')
 const pending=Math.max(backend.monitoring?.pending??0,checks.reduce((sum,c)=>sum+(c?.pending_reports??0),0))
 const held=backend.monitoring?.held??checks.reduce((sum,c)=>sum+(c?.held_reports??0),0)
 const errors=backend.monitoring?.failed??checks.filter(c=>c?.failed_reports).length
 const mode=backend.monitoring?.engine.split("/")[0]
 const timeline=(view='all')=>backend.monitoring
   ? <NoticeLink to={'overview?timeline='+view} label="Overview → Monitoring timeline"/>
   : <NoticeLink to="overview" label="Overview"/>
 const failed=checks.some(c=>c?.status==='failed'||c?.status==='partial')
 return <>
 {mode==='live'&&<div className="banner muted"><Shield size={17}/><span>Public HIBP catalog · AI review of service incidents. Personal exposure remains unknown.{timeline()}</span></div>}
 {(mode==='mock' ||mode==='demo')&&<div className="banner muted"><Shield size={17}/><span>
   {mode==='mock'?'Simulated risk reports':'AI risk analysis'} · Fictional catalog only. Live breaches are not checked.{timeline()}
 </span></div>}
 {backend.monitoring?.classifier==='configuration_error'&&<div className="banner warning"><span>Monitoring Agent credentials unavailable. Ambiguous matches need review.{timeline()}</span></div>}
 {(mode==='demo'||mode==='live')&&backend.monitoring?.risk!=='connected'&&<div className="banner warning"><span>Risk Agent unavailable. New reports may be delayed.{timeline()}</span></div>}
 {backend.error?<div className="banner warning"><AlertCircle size={17}/><span>{backend.error} Displaying last stored results.<NoticeLink to="settings" label="Settings"/></span></div>:
 backend.sourceHealth!=='ok'?<div className="banner warning"><AlertCircle size={17}/><span>Security source {backend.sourceHealth}. Last successful source update: {relative(backend.lastSuccess)}. Absence of alerts does not mean a site is safe.{timeline()}</span></div>:null}
 {(working||pending>0)&&<div className="banner muted"><LoaderCircle className="spin" size={17}/><span>{working?'Matching incidents. ':''}{pending>0?pending+' report(s) awaiting analysis. ':''}The inbox will refresh automatically while open.{timeline()}</span></div>}
 {!!errors&&<div className="banner warning"><AlertTriangle size={17}/><span>{errors} technical failure(s).{timeline('failures')}</span></div>}
 {backend.monitoring?.scheduler && backend.monitoring.scheduler!=='running'&&<div className="banner warning"><span>Monitoring worker unavailable. Results may be out of date.{timeline()}</span></div>}
 {(held>0||failed)&&<div className="banner warning"><AlertTriangle size={17}/><span>{held>0?held+(held===1?' report held for review. ':' reports held for review. '):''}{failed?'A check failed or partially completed.':''}{timeline(held?'review':'all')}</span></div>}
 {!!backend.rejected?.length&&<div className="banner warning"><AlertCircle size={17}/><span>Rejected domains: {backend.rejected.join(', ')}.<NoticeLink to="sites" label="Sites"/></span></div>}
 </>
}
export function ThemeToggle(){const {state,run}=useApp();const isDark=state?.settings.theme==='dark'||(state?.settings.theme==='system'&&matchMedia('(prefers-color-scheme: dark)').matches);return <button className="icon-btn" aria-label={isDark?'Switch to light theme':'Switch to dark theme'} onClick={()=>run(()=>siteWatch.updateSettings({theme:isDark?'light':'dark'}))}>{isDark?<Sun size={19}/>:<Moon size={19}/>}</button>}
export function ConfirmDialog({title,description,confirmLabel='Confirm',onConfirm,onClose}:{title:string,description:string,confirmLabel?:string,onConfirm:()=>void,onClose:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const el=ref.current;el?.showModal();return()=>el?.close()},[])
 return <dialog ref={ref} className="dialog" aria-labelledby="dialog-title" onCancel={e=>{e.preventDefault();onClose()}}><h2 id="dialog-title">{title}</h2><p>{description}</p><div className="dialog-actions"><button className="btn secondary" onClick={onClose} autoFocus>Cancel</button><button className="btn danger" onClick={()=>{onConfirm();onClose()}}>{confirmLabel}</button></div></dialog>
}
export function IncidentMeta({incident}:{incident:Incident}){return <div className="incident-meta"><SeverityBadge severity={incident.severity}/><span>{incident.type}</span><span className="dot-divider"/> <span>Disclosed {relative(incident.disclosedAt)}</span></div>}
export function SourceLink({incident}:{incident:Incident}){
 function safeUrl(url:string){
   try{
     const parsed=new URL(url)
     return !parsed.username&&!parsed.password&&parsed.origin==='https://haveibeenpwned.com'&&
       /^\/Breach\/[^/]+$/.test(parsed.pathname)&&!parsed.search&&!parsed.hash?parsed.href:null
   }catch{return null}
 }
 if(incident.sources)return <div className="source-list">
   {incident.sources.map((source,i)=>{const url=source.source==="hibp"?safeUrl(source.url):null;return <div key={source.id}><strong>Evidence {i+1} · {source.source==='hibp'?'Have I Been Pwned':source.source==='vendor'?'Reviewed official notice · '+source.url:'Fictional demo fixture'}</strong><p>{source.excerpt}</p>{url&&<a href={url} target="_blank" rel="noreferrer noopener" className="text-link">View source <ArrowUpRight size={14}/></a>}</div>})}
   {incident.sources.some(s=>s.source==='hibp')&&<a className="text-link" href="https://haveibeenpwned.com/" target="_blank" rel="noreferrer noopener">Data: Have I Been Pwned (CC BY 4.0)</a>}
 </div>
 return <a href={incident.sourceLink} target="_blank" rel="noreferrer noopener" className="text-link">Illustrative source <ArrowUpRight size={14}/><span className="sr-only"> (fictional, not a live advisory)</span></a>
}
export function DemoNote(){const {state}=useApp();return <div className="demo-note"><Shield size={15} aria-hidden="true"/>{publicDemo?'Public demo · fictional replay':accounts?'Signed in':state?.backend?(state.backend.monitoring?.engine.startsWith('live/')?'Public catalog · local account · ':'Local backend demo · ')+state.backend.user:state?.demo?'Offline demo · all incidents fictional':'Offline mode · no backend connected'}</div>}
export function CheckButton({domain,full=false}:{domain?:string,full?:boolean}){const {run,busy,offline,state}=useApp();return <button className="btn primary" disabled={busy||offline||(!full&&!domain)} onClick={()=>run(()=>state?.backend?siteWatch.requestCheck(domain):siteWatch.runCheck(domain),state?.backend?'Check requested. Recent source data may be reused.':publicDemo?'Fictional incident replay completed.':state?.demo?'Mock check completed.':'No backend connected.')}><Clock3 size={16} className={busy?'spin':''}/>{busy?'Checking…':publicDemo?(full?'Replay sample check':'Replay check'):state?.backend?(full?'Check now':'Check site'):full?'Check all sites':'Check now'}</button>}
