import { publicDemo } from '../services/account'
import { useEffect,useState } from 'react'
import { ArrowRight, Bell, ChevronRight, Globe2, Shield, ShieldOff, X } from 'lucide-react'
import { Brand, CheckButton, ConfirmDialog, DemoNote, Feedback, IncidentMeta, relative, SiteIcon, StatePanel, StatusBadge, ThemeToggle, Toggle, useApp } from '../components/shared'
import { isExtension, siteWatch, urgentOrder } from '../services/siteWatch'
import { isExcluded } from '../services/domain'
export default function Popup(){
 const {state,loading,run,busy,offline,reload}=useApp()
 const [domain,setDomain]=useState<string|null>(null),[confirm,setConfirm]=useState(false),[domainLoading,setDomainLoading]=useState(true)
 useEffect(()=>{siteWatch.currentDomain().then(setDomain).catch(()=>setDomain(null)).finally(()=>setDomainLoading(false))},[])
 if(loading||!state)return <div className="popup"><StatePanel kind={loading?'loading':'error'} title={loading?'Loading SiteWatch…':'Could not load SiteWatch'} action={!loading?<button className="btn secondary" onClick={()=>void reload()}>Retry</button>:undefined}/></div>
 const site=state.sites.find(s=>s.domain===domain)
 const excluded=domain?isExcluded(domain,state.settings.excludedDomains):false
 const alerts=state.incidents.filter(i=>!i.resolved).sort(urgentOrder)
 const openPage=(page:string)=>{if(isExtension) void chrome.tabs.create({url:chrome.runtime.getURL(page)});else window.open('./'+page,'_blank','noopener')}
 return <div className="popup">
  <header className="popup-header"><Brand small/><ThemeToggle/></header>
  <div className="popup-body">
   {state.onboarded&&<Feedback/>}
   {!state.onboarded?<StatePanel title="Keep an eye on your sites" description="Choose how SiteWatch stores domains before you start tracking." action={<button className="btn primary" onClick={()=>openPage('onboarding.html')}>Set up SiteWatch <ArrowRight size={16}/></button>}/>:
   <>
   <div className="popup-heading"><h2>{publicDemo?'Sample site':'Current site'}</h2>{domain&&(!site||(state.backend&&!site.watchId))&&!excluded?<button className="text-link" disabled={busy} onClick={()=>run(()=>siteWatch.addSite(domain,site?'discovery':'manual'),'Monitoring requested.')}>{state.backend?'Confirm monitoring':'Track site'}</button>:<span className="subtle">{publicDemo?'Preview':'This tab'}</span>}</div>
   <section className="card current-card">
   {domainLoading?<StatePanel kind="loading" title="Identifying site…"/>:!domain?<div className="current-empty"><Globe2 size={24}/><div><strong>No website in this tab</strong><p>Open a regular webpage to check its domain.</p></div></div>:<>
    <div className="site-line"><SiteIcon site={site} domain={domain} size={38}/><div className="min-w-0"><strong className="domain-text">{domain}</strong><div className="subtle">{state.backend?'Last synced':'Last checked'} {relative(site?.lastChecked??null).toLowerCase()}</div></div></div>
    <div className="popup-status">{excluded?<span className="status-badge grey"><ShieldOff size={14}/>Excluded</span>:<StatusBadge status={site?.status??'Not checked yet'}/>}</div>
    <div className="popup-actions">{(!site||(state.backend&&!site.watchId))&&!excluded?<button disabled={busy||offline} className="btn primary" onClick={()=>state.backend?run(()=>siteWatch.addSite(domain,site?'discovery':'manual'),'Monitoring requested.'):run(()=>siteWatch.checkUntracked(domain),'No backend connected. Site remains not checked.')}>{busy?'Working…':state.backend?'Confirm monitoring':'Check now'}</button>:<CheckButton domain={site?.domain}/>}<button className="btn secondary" disabled={excluded} onClick={()=>setConfirm(true)}><X size={15}/>Don't track</button></div>
   </>}
   </section>
   <div className="popup-heading alert-heading"><h2><Bell size={17}/> Alerts <span className="count-pill">{alerts.length}</span></h2><button className="text-link" onClick={()=>openPage('dashboard.html#alerts')}>View all <ChevronRight size={15}/></button></div>
   <section className="card popup-alerts">
    {alerts.length===0?<div className="current-empty"><Shield size={23}/><span>No unresolved alerts.</span></div>:alerts.slice(0,3).map(i=><button key={i.id} className="popup-alert-row" onClick={()=>openPage('dashboard.html#site/'+encodeURIComponent(i.site))}><SiteIcon site={state.sites.find(s=>s.domain===i.site)} domain={i.site} size={30}/><div className="min-w-0 flex-1"><strong className="domain-text">{i.site}</strong><IncidentMeta incident={i}/></div><ChevronRight size={15} className="muted-icon"/></button>)}
   </section>
   </>}
  </div>
  <footer className="popup-footer"><div className="tracking-line"><div><strong>{state.backend?state.sites.filter(s=>s.watchId).length:state.sites.length} tracked sites</strong><span className="subtle block">{state.settings.mode==='automatic'?(state.settings.paused?'Automatic tracking paused':'Local visit collection active'):'Manual tracking'}</span></div><div className="flex items-center gap-2"><span className="subtle">Pause</span><Toggle checked={state.settings.paused} disabled={state.settings.mode!=='automatic'} label="Pause automatic tracking" onChange={paused=>run(()=>siteWatch.updateSettings({paused}))}/></div></div>
   <button className="btn secondary dashboard-btn" onClick={()=>openPage('dashboard.html')}>Open dashboard <ArrowRight size={17}/></button><DemoNote/>
  </footer>
  {confirm&&domain&&<ConfirmDialog title="Exclude this domain?" description="SiteWatch will stop collecting this domain and its subdomains, and remove their stored visits and alerts." confirmLabel="Don't track" onClose={()=>setConfirm(false)} onConfirm={()=>void run(()=>siteWatch.exclude(domain),'Domain excluded.')}/>}
 </div>
}
