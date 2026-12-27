import { ReportDetails } from '../components/ReportDetails'
import { accounts, signOut, publicDemo } from '../services/account'
import { apiFor } from '../services/backend'
import { suggestion } from '../services/suggestions'
import { MonitoringPanel } from '../components/MonitoringPanel'
import { useEffect,useMemo,useState,type ReactNode } from 'react'
import { Activity, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Bell, Check, CheckCircle2, ChevronRight, CircleHelp, Database, Download, ExternalLink, Globe2, History, LayoutDashboard, ListFilter, LockKeyhole, Plus, Search, Settings as Gear, Shield, ShieldAlert, Trash2, X, AlertTriangle, Clock3 } from 'lucide-react'
import type { Identity, DemoUser, Incident, Site, Status } from '../types'
import { isExtension, siteWatch, urgentOrder } from '../services/siteWatch'
import { Brand, CheckButton, ConfirmDialog, DemoNote, Feedback, NoticeLink, formatDate, IncidentMeta, relative, SeverityBadge, severityList, SiteIcon, SourceLink, StatePanel, StatusBadge, statuses, ThemeToggle, Toggle, useApp } from '../components/shared'

const nav=[{key:'overview',label:'Overview',icon:LayoutDashboard},{key:'sites',label:'Sites',icon:Globe2},{key:'alerts',label:'Alerts',icon:Bell},{key:'settings',label:'Settings',icon:Gear}]
const go=(page:string)=>{location.hash=page}
const statusIcon={'At risk':ShieldAlert,'Needs attention':AlertTriangle,'No known issues':CheckCircle2,'Not checked yet':CircleHelp,'Monitoring':Shield}
const tone={'At risk':'red','Needs attention':'amber','No known issues':'grey','Not checked yet':'grey','Monitoring':'grey'}
import { ReportPlan } from '../components/ReportPlan'
function PageTitle({title,subtitle,action}:{title:string,subtitle:string,action?:ReactNode}){return <header className="page-title"><div><h1>{title}</h1><p>{subtitle}</p></div>{action&&<div className="page-action">{action}</div>}</header>}
function Panel({title,action,children,description}:{title:string,action?:ReactNode,children:ReactNode,description?:string}){return <section className="card panel"><div className="panel-header"><div><h2>{title}</h2>{description&&<p>{description}</p>}</div>{action}</div>{children}</section>}
function IncidentRow({incident,showResolved=false}:{incident:Incident,showResolved?:boolean}){
 const {state}=useApp()
 return <button className="incident-row" onClick={()=>go('site/'+encodeURIComponent(incident.site))}><SiteIcon domain={incident.site} site={state?.sites.find(s=>s.domain===incident.site)}/><div className="incident-row-main"><strong>{incident.site}</strong><span>{incident.type} · Disclosed {relative(incident.disclosedAt)}</span></div>{showResolved&&incident.resolved?<span className="status-badge grey"><Check size={14}/>Resolved</span>:<SeverityBadge severity={incident.severity}/>}<ChevronRight size={17} className="muted-icon"/></button>
}
function ResetDemo(){const {run,busy}=useApp();return <button className="btn secondary" disabled={busy} onClick={()=>void run(()=>siteWatch.loadDemo(),'Demo reset.')}>Reset demo</button>}
function Overview(){
 const {state}=useApp();if(!state)return null
 const pending=state.incidents.filter(i=>!i.resolved).sort(urgentOrder)
 const recent=[...state.incidents].sort((a,b)=>b.disclosedAt.localeCompare(a.disclosedAt))
 const visibleStatuses=statuses.filter(s=>state.backend?s!=='No known issues':s!=='Monitoring')
 const count=(status:Status)=>state.sites.filter(s=>s.status===status).length
 return <>
 <PageTitle title="Overview" subtitle="Monitor your tracked domains and review security incidents." action={<CheckButton full/>}/>
 <div className="overview-summary"><span><Clock3 size={16}/> {state.backend?'Last synced:':'Last full check:'} <strong>{relative(state.lastFullCheck)}</strong></span><span><Globe2 size={16}/> <strong>{state.backend?state.sites.filter(s=>s.watchId).length:state.sites.length}</strong> monitored sites</span><span><Bell size={16}/> <strong>{pending.length}</strong> unresolved alerts</span></div>
 <div className="status-grid">{visibleStatuses.map(status=>{const Icon=statusIcon[status];return <button key={status} className={'card stat-card '+tone[status]} onClick={()=>go('sites?status='+encodeURIComponent(status))}><div className="stat-top"><span className="stat-icon"><Icon size={20}/></span><ChevronRight size={18} className="muted-icon"/></div><strong>{count(status)}</strong><span className="stat-label">{status}</span></button>})}</div>
 {publicDemo&&<section className="card public-demo-guide"><div><h2>Try a sample breach</h2><p>Replay the fictional Notes Example incident: domain matching, simulated risk review, then a report with evidence. The ambiguous parent-company notice is held back.</p></div><div className="public-demo-actions"><button className="btn secondary" onClick={()=>go('alerts')}>View sample alert</button><ResetDemo/></div></section>}
 {(state.backend?.monitoring||state.demoMonitoring)&&<MonitoringPanel data={(state.backend?.monitoring||state.demoMonitoring)!} sites={state.sites}/>}
 <div className="overview-columns">
 <Panel title="Unresolved alerts" description="Prioritized by severity" action={<button className="text-link" onClick={()=>go('alerts')}>View alerts <ArrowRight size={15}/></button>}>
 {pending.length?pending.slice(0,4).map(i=><IncidentRow key={i.id} incident={i}/>):<StatePanel title="No unresolved alerts" description={state.backend?"No unresolved reports in the current inbox. Reports may still be pending.":"New mock incidents would appear here."}/>}
 </Panel>
 <Panel title="Tracked site status" description={state.sites.length+' domains in your list'}>
 <div className="status-distribution"><div className="distribution-bar" role="img" aria-label={visibleStatuses.map(s=>s+': '+count(s)).join(', ')}>{visibleStatuses.map((s,i)=><div key={s} style={{width:(state.sites.length?count(s)/state.sites.length*100:0)+'%',background:['#b74949','#b68124','#788996','#c5cbd2'][i]}}/>)}</div><div className="distribution-legend">{visibleStatuses.map(s=>{const Icon=statusIcon[s];return <button className="legend-row" key={s} onClick={()=>go('sites?status='+encodeURIComponent(s))}><Icon size={16} style={{color:'var(--'+tone[s]+')'}}/><span>{s}</span><strong>{count(s)}</strong></button>})}</div></div>
 </Panel>
 </div>
 <Panel title="Recent incidents" description="Latest disclosures across your tracked sites" action={<button className="text-link" onClick={()=>go('alerts')}>All incidents <ArrowRight size={15}/></button>}>{recent.length?recent.slice(0,5).map(i=><IncidentRow key={i.id} incident={i} showResolved/>):<StatePanel title="No incidents to display" description={state.backend?"No reports returned by the backend. This is not proof of safety.":"Connect the local backend in Settings to monitor domains."}/>}</Panel>
 </>
}
function Sites({initialStatus}:{initialStatus:Status|'All'}){
 const {state,run,busy}=useApp()
 const [query,setQuery]=useState(''),[filter,setFilter]=useState<Status|'All'>(initialStatus),[sort,setSort]=useState<'domain'|'status'|'lastVisit'|'lastChecked'>('domain'),[ascending,setAscending]=useState(true),[selected,setSelected]=useState<string[]>([]),[add,setAdd]=useState(false),[domain,setDomain]=useState(''),[confirm,setConfirm]=useState(false)
 useEffect(()=>{setFilter(initialStatus)},[initialStatus])
 const sites=useMemo(()=>[...(state?.sites??[])].filter(s=>(filter==='All'||s.status===filter)&&s.domain.includes(query.trim().toLowerCase())).sort((a,b)=>{
 const compare=sort==='status'?statuses.indexOf(a.status)-statuses.indexOf(b.status):String(a[sort]??'').localeCompare(String(b[sort]??''));return ascending?compare:-compare}),[state?.sites,filter,query,sort,ascending])
 const visibleSelected=selected.filter(d=>sites.some(s=>s.domain===d))
 const all=sites.length>0&&visibleSelected.length===sites.length
 function sortBy(key:typeof sort){if(sort===key)setAscending(!ascending);else{setSort(key);setAscending(true)}}
 function sortHeader(label:string,key:typeof sort){return <th aria-sort={sort===key?(ascending?'ascending':'descending'):'none'}><button onClick={()=>sortBy(key)}>{label}{sort===key&&(ascending?<ArrowUp size={13}/>:<ArrowDown size={13}/>)}</button></th>}
 async function addDomain(){if(await run(()=>siteWatch.addSite(domain),'Site addition submitted.')){setDomain('');setAdd(false)}}
 return <>
 <PageTitle title="Sites" subtitle="Manage the domains you monitor." action={<button className="btn primary" onClick={()=>setAdd(!add)}><Plus size={18}/> Add site</button>}/>
 {add&&<section className="card add-form"><h2>Add a domain</h2>{state?.backend&&<p className="subtle mb-2">Confirming sends only this domain to the backend for monitoring.</p>}<form className="flex gap-2 flex-wrap" onSubmit={e=>{e.preventDefault();void addDomain()}}><label className="sr-only" htmlFor="new-site">Domain</label><input autoFocus id="new-site" className="field flex-1" placeholder="example.com" value={domain} onChange={e=>setDomain(e.target.value)}/><button type="submit" className="btn primary" disabled={busy}>Add site</button><button type="button" className="btn secondary" onClick={()=>setAdd(false)}>Cancel</button></form></section>}
 <section className="card table-card">
 <div className="table-tools"><div className="search-field"><Search size={18}/><input aria-label="Search domains" placeholder="Search domains…" value={query} onChange={e=>{setQuery(e.target.value);setSelected([])}}/></div><div className="filter-field"><ListFilter size={17}/><select aria-label="Filter by status" value={filter} onChange={e=>{setFilter(e.target.value as typeof filter);setSelected([])}}><option value="All">All statuses</option>{statuses.map(s=><option key={s}>{s}</option>)}</select></div>{visibleSelected.length>0&&<button className="btn danger-outline" onClick={()=>setConfirm(true)}><Trash2 size={16}/> Delete {visibleSelected.length}</button>}<span className="table-count">{sites.length} {sites.length===1?'site':'sites'}</span></div>
 {sites.length?<div className="table-scroll"><table><thead><tr><th><input type="checkbox" aria-label="Select all visible sites" checked={all} onChange={e=>setSelected(e.target.checked?sites.map(s=>s.domain):[])}/></th>{sortHeader('Domain','domain')}{sortHeader('Status','status')}{sortHeader('Last visit','lastVisit')}{sortHeader(state?.backend?'Last synced':'Last checked','lastChecked')}<th>Account</th><th><span className="sr-only">Details</span></th></tr></thead><tbody>{sites.map(s=><tr key={s.domain}><td><input type="checkbox" aria-label={'Select '+s.domain} checked={selected.includes(s.domain)} onChange={e=>setSelected(prev=>e.target.checked?[...prev,s.domain]:prev.filter(d=>d!==s.domain))}/></td><td><button className="table-domain" onClick={()=>go('site/'+encodeURIComponent(s.domain))}><SiteIcon site={s} size={32}/><strong>{s.domain}</strong></button></td><td><StatusBadge status={s.status}/>{!s.watchId&&suggestion(s)&&<span className="subtle block">{suggestion(s)} · local rules</span>}{state?.backend&&!s.watchId&&<button className="text-link block" disabled={busy} onClick={()=>run(()=>siteWatch.addSite(s.domain,'discovery'),'Monitoring requested.')}>Confirm monitoring</button>}{s.coverage==='exact_only'&&<span className="subtle block">Exact domain only</span>}</td><td>{relative(s.lastVisit)}</td><td>{relative(s.lastChecked)}</td><td>{s.hasAccount?'Yes':'No'}</td><td><button className="icon-btn" aria-label={'View '+s.domain} onClick={()=>go('site/'+encodeURIComponent(s.domain))}><ChevronRight size={18}/></button></td></tr>)}</tbody></table></div>:<StatePanel title={state?.sites.length?'No matching sites':'No tracked sites'} description={state?.sites.length?'Try a different search or filter.':'Add a domain to get started.'} action={<button className="btn secondary" onClick={()=>{if(state?.sites.length){setQuery('');setFilter('All')}else setAdd(true)}}>{state?.sites.length?'Clear filters':'Add a site'}</button>}/>}
 </section>{confirm&&<ConfirmDialog title={'Delete '+visibleSelected.length+' selected site(s)?'} description="This removes stored visits and associated incidents. If connected, this also stops monitoring on the backend. Future visits may create new local suggestions." confirmLabel="Delete sites" onClose={()=>setConfirm(false)} onConfirm={()=>{void run(()=>siteWatch.deleteSites(visibleSelected),'Selected sites removed.');setSelected([])}}/>}
 </>
}
const actions:Record<Incident['type'],string[]>={
 'Data breach':['Change the affected account password and any reused passwords.','Enable two-factor authentication where available.','Review recent account activity. If payment details were exposed, watch bank statements.'],
 'Phishing':['Avoid the flagged page and links from unexpected messages.','If you entered credentials, change your password through a known official address.','Enable two-factor authentication and review account activity.'],
 'Malware':['Avoid downloads from the affected site until the issue is verified as fixed.','If you downloaded or ran a file, scan your device using trusted security software.','Update your browser and operating system.'],
 'Certificate problem':['Do not bypass certificate warnings or enter sensitive information.','Verify the official address and check again after the certificate issue is repaired.','If you submitted information, review relevant account activity.']
}
function visitRelation(site:Site,i:Incident){if(!site.lastVisit)return 'No recorded last visit. Your exposure cannot be determined.';const visit=Date.parse(site.lastVisit),happened=Date.parse(i.happenedAt);return 'Your last recorded visit was '+(visit<happened?'before':visit>happened?'after':'at the reported time of')+' the incident. That timing alone does not indicate whether you were affected.'}
function IncidentCard({incident,site,showSite=true}:{incident:Incident,site?:Site,showSite?:boolean}){
 const {run,busy,state}=useApp()
 const report=incident.report
 return <article className="incident-card">
 <div className="incident-card-heading">{showSite&&<SiteIcon site={site} domain={incident.site}/>}<div className="flex-1"><h3>{showSite?incident.site:incident.title??incident.type}</h3><IncidentMeta incident={incident}/></div>
 {(!report||!incident.resolved)&&<button className={'btn '+(incident.resolved?'secondary':'primary-outline')} disabled={busy} onClick={()=>run(()=>siteWatch.markResolved(incident.id,!incident.resolved),incident.resolved?'Alert reopened.':'Alert acknowledged; security status is unchanged.')}>{incident.resolved?'Reopen':<><Check size={16}/> Mark resolved</>}</button>}
 {report&&!incident.resolved&&<button className="btn secondary" disabled={busy} onClick={()=>run(()=>siteWatch.markNotRelevant(incident.id),'Alert marked not relevant.')}>Not relevant</button>}
 </div>
 {report?.status==='partial'&&<div className="banner warning"><span><strong>Partially verified</strong> · The risk rating and recommendations apply only to the findings below. Other details remain under review.</span></div>}
 <p>{incident.description}{(state?.backend?.monitoring||state?.demoMonitoring)&&<NoticeLink to="overview?timeline=all" label="Overview → Monitoring timeline"/>}</p>
 {report&&<><p className="subtle">Report confidence: {report.confidence}. Personal exposure: unknown. {incident.backendDemo?'Fictional incident.':''} {incident.engine&&('Analysis · '+incident.engine)}</p><ReportPlan key={report.job_id} actions={report.actions}/><ReportDetails key={incident.id} report={report} sources={incident.sources??[]}/><h4>Reported findings</h4><ul className="report-claims">{report.claims.map((claim,i)=><li key={i}>{claim.text} <span className="subtle">[{claim.evidence_ids.map(id=>{const index=incident.sources?.findIndex(s=>s.id===id)??-1;return index>=0?'Evidence '+(index+1):'Evidence unavailable'}).join(', ')}]</span></li>)}</ul></>}
 <div className="incident-facts"><div><span>Occurred</span><strong>{formatDate(incident.happenedAt)}</strong></div><div><span>Disclosed</span><strong>{formatDate(incident.disclosedAt)}</strong></div><div><span>{report?.status==='partial'?'Verified data classes':'Reported data classes'}</span><strong>{incident.dataExposed.join(', ')||'Not specified'}</strong></div></div>
 {site&&<div className="visit-note"><History size={17}/><span>{visitRelation(site,incident)}</span></div>}
 {!report&&<ReportPlan actions={actions[incident.type]}/>}
 <div className="incident-bottom"><SourceLink incident={incident}/>{incident.resolved&&<span className="status-badge grey"><CheckCircle2 size={14}/> {incident.feedback==='not_relevant'?'Not relevant':report?'Acknowledged':'Resolved locally'}</span>}</div>
 </article>
}
function SiteDetail({domain}:{domain:string}){
 const {state,run,busy}=useApp(),[confirm,setConfirm]=useState(false)
 const site=state?.sites.find(s=>s.domain===domain)
 if(!site)return <StatePanel title="Site not found" description="This domain may have been removed." action={<button className="btn primary" onClick={()=>go('sites')}>Back to sites</button>}/>
 const incidents=state!.incidents.filter(i=>i.site===domain).sort((a,b)=>b.happenedAt.localeCompare(a.happenedAt))
 return <><button className="text-link back-link" onClick={()=>go('sites')}><ArrowLeft size={16}/> All sites</button><div className="site-detail-title"><SiteIcon site={site} size={54}/><PageTitle title={site.domain} subtitle="Site details and incident history" action={state?.backend&&!site.watchId?<button className="btn primary" disabled={busy} onClick={()=>run(()=>siteWatch.addSite(site.domain,'discovery'),'Monitoring requested.')}>Confirm monitoring</button>:<CheckButton domain={site.domain}/>}/></div>
 <section className="card detail-summary"><div><span>Status</span><StatusBadge status={site.status}/></div><div><span>First recorded visit</span><strong>{formatDate(site.firstVisit)}</strong></div><div><span>Last recorded visit</span><strong>{formatDate(site.lastVisit)}</strong></div><div><span>{state?.backend?'Last synced':'Last checked'}</span><strong>{relative(site.lastChecked)}</strong></div><div><span>I have an account here</span><Toggle label={'I have an account at '+site.domain} checked={site.hasAccount} onChange={hasAccount=>run(()=>siteWatch.setAccount(site.domain,hasAccount))}/></div></section>
 <div className="detail-layout"><Panel title="Incident timeline" description="Reported incidents and recommended actions">{incidents.length?incidents.map(i=><IncidentCard key={i.id} incident={i} site={site} showSite={false}/>):<StatePanel title="No reported incidents in the inbox" description="This does not establish whether a site is free of security issues."/>}</Panel><div className="detail-aside"><Panel title="Visit history" description="Domain and visit timestamp only">{site.visitHistory.length?<ul className="visit-history">{site.visitHistory.map(t=><li key={t}><span className="timeline-dot"/><div><strong>{formatDate(t)}</strong><span>{new Date(t).toLocaleTimeString(undefined,{hour:'numeric',minute:'2-digit'})}</span></div></li>)}</ul>:<StatePanel title="No visits recorded" description="This site may have been added manually."/>}</Panel><Panel title="Tracking"><div className="panel-padding"><p className="subtle">Exclude this domain and its subdomains from future tracking. Stored visits and alerts will be removed.</p><button className="btn danger-outline wide" onClick={()=>setConfirm(true)}>Don't track</button></div></Panel></div></div>
 {confirm&&<ConfirmDialog title="Exclude this domain?" description="Stored records and alerts for the domain and subdomains will be removed." confirmLabel="Exclude domain" onClose={()=>setConfirm(false)} onConfirm={async()=>{if(await run(()=>siteWatch.exclude(domain),'Domain excluded.'))go('sites')}}/>}</>
}
function Alerts(){
 const {state}=useApp(),[resolved,setResolved]=useState(false),[filter,setFilter]=useState('All')
 const unresolved=state?.incidents.filter(i=>!i.resolved).length??0
 const incidents=(state?.incidents??[]).filter(i=>i.resolved===resolved&&(filter==='All'||i.severity===filter)).sort(urgentOrder)
 return <><PageTitle title="Alerts" subtitle="Review reported incidents and choose what action to take."/><div className="card alerts-toolbar"><div className="tabs"><button className={!resolved?'active':''} aria-pressed={!resolved} onClick={()=>setResolved(false)}>Unresolved <span>{unresolved}</span></button><button className={resolved?'active':''} aria-pressed={resolved} onClick={()=>setResolved(true)}>Acknowledged <span>{(state?.incidents.length??0)-unresolved}</span></button></div><div className="filter-field"><ListFilter size={17}/><select aria-label="Severity filter" value={filter} onChange={e=>setFilter(e.target.value)}><option value="All">All severities</option>{severityList.map(s=><option key={s}>{s}</option>)}</select></div></div><div className="card alerts-list">{incidents.length?incidents.map(i=><IncidentCard key={i.id} incident={i} site={state?.sites.find(s=>s.domain===i.site)}/>):<StatePanel title={resolved?'No acknowledged alerts':'No unresolved alerts'} description={filter==='All'?'Alerts will appear here as appropriate.':'No alerts match this severity.'} action={filter!=='All'?<button className="btn secondary" onClick={()=>setFilter('All')}>Clear filter</button>:undefined}/>}</div></>
}
function SettingRow({title,description,children}:{title:string,description:string,children:ReactNode}){return <div className="setting-row"><div><h3>{title}</h3><p>{description}</p></div><div className="setting-control">{children}</div></div>}
function MailPreferences({user}:{user:Identity}){
 const {run,busy}=useApp()
 const [prefs,setPrefs]=useState<{available:boolean;minimum:string}>()
 useEffect(()=>{
   let mounted=true
   apiFor(user).preferences().then(value=>{if(mounted)setPrefs(value)}).catch(()=>{})
   return ()=>{mounted=false}
 },[user])
 const active=prefs?.available||prefs?.minimum&&prefs.minimum!=='off'
 return <SettingRow title="Email notifications" description={active?'Email verified notices to your confirmed account address. Open SiteWatch directly to review them.':'Mail delivery is disabled for this connection. Alerts stay in the app.'}>
   <select aria-label="Email severity threshold" disabled={!active||busy} value={prefs?.minimum??'off'}
     onChange={e=>{const value=e.target.value;void run(async()=>{
       const reply=await apiFor(user).setMinimum(value)
       setPrefs({available:!!prefs?.available,minimum:reply.minimum})
     },'Email preference saved.')}}>
     <option value="off">Off</option>
     <option value="critical">Critical only</option>
     <option value="high">High and critical</option>
     <option value="medium">Medium and above</option>
   </select>
 </SettingRow>
}
function SettingsPage(){
 const {state,run,busy}=useApp(),[domain,setDomain]=useState(''),[confirm,setConfirm]=useState<'delete'|'exclude'|'retention'|null>(null),[retention,setRetention]=useState<30|90|365|0>(90),[autoConsent,setAutoConsent]=useState(false),[user,setUser]=useState<DemoUser>(accounts?'demo-a':state?.backend?.user as DemoUser??'demo-a')
 if(!state)return null
 const s=state.settings
 async function enableAutomatic(){if(await run(async()=>{if(!autoConsent)throw new Error('Consent is required.');if(!await siteWatch.requestAutomaticPermission())throw new Error('Tabs permission was declined.');await siteWatch.updateSettings({mode:'automatic',consented:true,paused:false})},'Automatic tracking enabled.'))setAutoConsent(false)}
 async function exportData(){const content=await siteWatch.exportData();const url=URL.createObjectURL(new Blob([content],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='sitewatch-data.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <><PageTitle title="Settings" subtitle="Control how SiteWatch tracks, checks, and stores your domains."/>
 {publicDemo?<Panel title="Public demo" description="Fictional data stored only in this browser. No account, backend, or AI provider connection."><div className="panel-padding"><ResetDemo/></div></Panel>:accounts?<Panel title="Account" description="Signing out clears this device’s watchlist cache and visit history. Your subscriptions stay on the server."><button className="btn secondary" disabled={busy} onClick={()=>void run(signOut)}>Sign out</button></Panel>:<Panel title="Backend connection" description="Connect to the local ForgeHacks backend using a fictional demo identity.">
 <SettingRow title="Local demo identity" description="Connecting or switching identities clears the current device cache and local visit history. It does not delete server subscriptions."><select className="field" aria-label="Local demo identity" value={user} onChange={e=>setUser(e.target.value as DemoUser)}><option value="demo-a">demo-a</option><option value="demo-b">demo-b</option></select><button className="btn primary" disabled={busy} onClick={()=>{if(state.backend?.user===user||window.confirm('Replace the local cache and visit history with this demo identity?'))void run(()=>siteWatch.connectBackend(user),'Connected to '+user)}}>{state.backend?.user===user?'Reconnect':state.backend?'Switch identity':'Connect'}</button></SettingRow>
 {state.backend?<SettingRow title="Disconnect" description="Clears this device’s active session and cache. Backend subscriptions are retained."><button className="btn secondary" disabled={busy} onClick={()=>{if(window.confirm('Disconnect and clear local cache?'))void run(()=>siteWatch.disconnectBackend(),'Disconnected.')}}>Sign out</button></SettingRow>:<SettingRow title="Fictional offline demo" description="Explore the original frontend without API requests."><button className="btn secondary" disabled={busy} onClick={()=>run(()=>siteWatch.loadDemo(),'Offline demo loaded.')}>Load demo</button></SettingRow>}
 </Panel>}
 <Panel title="Tracking & checks" description="Manage collection and security check preferences">
 <span id="tracking-settings" tabIndex={-1} style={{display:"block",scrollMarginTop:90}}/><SettingRow title="Tracking method" description={publicDemo?'Browser demo only; automatic visit collection is disabled.':'Automatic visit collection requires consent and optional tabs access. New domains remain local suggestions until confirmed.'}><span className="status-badge grey">{s.mode==='automatic'?'Automatic':'Manual'}</span>{s.mode==='automatic'?<button className="btn secondary" onClick={()=>run(()=>siteWatch.disableAutomatic(),'Switched to manual tracking.')}>Use manual</button>:null}</SettingRow>
 {!publicDemo&&s.mode==='manual'&&<div className="settings-consent"><label className="consent"><input type="checkbox" checked={autoConsent} onChange={e=>setAutoConsent(e.target.checked)}/><span>I consent to storing visited public domains, visit times and day counts for sign-in and account pages locally, never full URL paths.</span></label><button className="btn primary" disabled={!autoConsent||busy} onClick={enableAutomatic}>Enable automatic tracking</button></div>}
 <SettingRow title="Pause tracking" description="Temporarily stop collecting new visits."><Toggle checked={s.paused} disabled={s.mode!=='automatic'} label="Pause automatic tracking" onChange={paused=>run(()=>siteWatch.updateSettings({paused}))}/></SettingRow>
 <SettingRow title="Check frequency" description="Preference only. The backend schedules source scans; refreshing the UI does not trigger a scan."><select aria-label="Check frequency" className="field" value={s.frequency} onChange={e=>run(()=>siteWatch.updateSettings({frequency:e.target.value as typeof s.frequency}))}><option value="daily">Every day</option><option value="weekly">Every week</option><option value="monthly">Every month</option></select></SettingRow>
 {state.backend?<MailPreferences key={state.backend.user} user={state.backend.user}/>:<SettingRow title="Notifications" description="Save your preference for future security notifications. Alerts appear in the app only."><Toggle label="Notifications" checked={s.notifications} onChange={notifications=>run(()=>siteWatch.updateSettings({notifications}))}/></SettingRow>}
 <SettingRow title="Appearance" description="Choose a light, dark, or system theme."><select aria-label="Appearance" className="field" value={s.theme} onChange={e=>run(()=>siteWatch.updateSettings({theme:e.target.value as typeof s.theme}))}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></SettingRow>
 </Panel>
 <Panel title="Privacy" description="Only domains are collected; incognito is excluded.">
 <SettingRow title="Retention period" description="Remove old local suggestions and visit records. Backend subscriptions remain until explicitly removed."><select aria-label="Retention period" className="field" value={s.retention} onChange={e=>{setRetention(Number(e.target.value) as typeof retention);setConfirm('retention')}}><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>1 year</option><option value={0}>Keep indefinitely</option></select></SettingRow>
 <div className="panel-padding"><h3 className="font-semibold">Excluded domains</h3><p className="subtle mt-1">Excluding a domain also excludes its subdomains and removes existing tracked data.</p><form className="flex gap-2 mt-3" onSubmit={e=>{e.preventDefault();setConfirm('exclude')}}><label className="sr-only" htmlFor="exclude-domain">Domain to exclude</label><input id="exclude-domain" className="field flex-1 min-w-0" value={domain} onChange={e=>setDomain(e.target.value)} placeholder="example.com" required/><button className="btn secondary"><Plus size={17}/> Exclude</button></form><div className="exclusion-list">{s.excludedDomains.length?s.excludedDomains.map(d=><div key={d}><span>{d}</span><button className="icon-btn" aria-label={'Remove exclusion '+d} onClick={()=>run(()=>siteWatch.removeExclusion(d),'Exclusion removed.')}><X size={17}/></button></div>):<span className="subtle">No excluded domains.</span>}</div></div>
 </Panel>
 <Panel title="Your data" description="Export the local cache or delete records and the connected watchlist."><SettingRow title="Export data" description="Download tracked domains, visit timestamps, incident records and preferences in JSON."><button className="btn secondary" onClick={()=>run(exportData)}><Download size={17}/> Export JSON</button></SettingRow><SettingRow title="Delete all data" description="Permanently remove visits, incidents, exclusions, preferences and subscriptions for the current connected identity. Automatic tracking will be disabled."><button className="btn danger-outline" onClick={()=>setConfirm('delete')}><Trash2 size={17}/> Delete all data</button></SettingRow></Panel>
 {confirm==='delete'&&<ConfirmDialog title="Delete all SiteWatch data?" description="This removes the current identity’s backend subscriptions (if connected) and local data. This cannot be undone." confirmLabel="Delete all data" onClose={()=>setConfirm(null)} onConfirm={()=>void run(()=>siteWatch.deleteAll(),'All SiteWatch data deleted.')}/>}
 {confirm==='exclude'&&<ConfirmDialog title="Exclude domain?" description="Existing records for this domain and its subdomains will be removed." confirmLabel="Exclude" onClose={()=>setConfirm(null)} onConfirm={async()=>{if(await run(()=>siteWatch.exclude(domain),'Domain excluded.'))setDomain('')}}/>}
 {confirm==='retention'&&<ConfirmDialog title="Change retention period?" description="Any records outside the new retention period will be removed permanently." confirmLabel="Apply retention" onClose={()=>setConfirm(null)} onConfirm={()=>void run(()=>siteWatch.updateSettings({retention}),'Retention period updated.')}/>}
 </>
}
export default function Dashboard(){
 const {state}=useApp()
 const [hash,setHash]=useState(location.hash.slice(1)||'overview')
 const [visit,setVisit]=useState(0)
 useEffect(()=>{
   const navigate=()=>{setHash(location.hash.slice(1)||'overview');setVisit(n=>n+1)}
   window.addEventListener('hashchange',navigate)
   window.addEventListener('sitewatch:navigate',navigate)
   return ()=>{window.removeEventListener('hashchange',navigate);window.removeEventListener('sitewatch:navigate',navigate)}
 },[])
 let page=hash.split(/[/?]/)[0];if(!['overview','sites','site','alerts','settings'].includes(page))page='overview'
 let domain='';try{domain=decodeURIComponent(hash.split('/')[1]??'')}catch{}
 const parsedFilter=new URLSearchParams(hash.split('?')[1]??'').get('status')
 const filter:Status|'All'=statuses.includes(parsedFilter as Status)?parsedFilter as Status:'All'
 const alertCount=state?.incidents.filter(i=>!i.resolved).length??0
 useEffect(()=>{document.title='SiteWatch — '+(page==='site'?'Site details':nav.find(n=>n.key===page)?.label??'Overview');},[page,domain])
 const hasTimeline=!!(state?.backend?.monitoring||state?.demoMonitoring)
 useEffect(()=>{
   const params=new URLSearchParams(hash.split('?')[1])
   const section=page==='overview'&&params.has('timeline')?'monitoring-timeline':
     page==='settings'&&params.get('section')==='tracking'?'tracking-settings':'main-content'
   const target=document.getElementById(section)??document.getElementById('main-content')
   target?.focus({preventScroll:true})
   target?.scrollIntoView({block:'start'})
 },[hash,visit,page,hasTimeline])
 return <div className="dashboard"><a className="skip-link" href="#main-content" onClick={e=>{e.preventDefault();document.getElementById('main-content')?.focus()}}>Skip to main content</a><aside className="sidebar"><div className="sidebar-brand"><Brand/></div><nav aria-label="Main navigation">{nav.map(({key,label,icon:Icon})=><a className={'nav-item '+((page==='site'?'sites':page)===key?'active':'')} key={key} href={'#'+key} aria-current={(page==='site'?'sites':page)===key?'page':undefined}><Icon size={19}/><span>{label}</span>{key==='alerts'&&alertCount>0&&<span className="nav-count">{alertCount}</span>}</a>)}</nav><div className="sidebar-bottom"><div className="sidebar-privacy"><div className="privacy-icon"><LockKeyhole size={17}/></div><div><strong>Privacy first</strong><span>Only confirmed domains are sent.</span></div></div><div className="sidebar-preview">{!isExtension&&<a href="./popup.html" target="_blank" rel="noreferrer" className="text-link">Preview popup <ExternalLink size={14}/></a>}{!isExtension&&!publicDemo&&<a href="./onboarding.html" className="text-link">Onboarding <ArrowRight size={14}/></a>}</div></div></aside>
 <div className="dashboard-body"><header className="topbar"><div className="breadcrumb"><Shield size={18}/><span>SiteWatch</span><ChevronRight size={15}/><strong>{page==='site'?'Site details':nav.find(n=>n.key===page)?.label}</strong></div><div className="topbar-right"><DemoNote/><ThemeToggle/></div></header><main id="main-content" className="main-content" tabIndex={-1}><Feedback/>{page==='overview'?<Overview key={visit}/>:page==='sites'?<Sites initialStatus={filter}/>:page==='site'?<SiteDetail key={domain} domain={domain}/>:page==='alerts'?<Alerts/>:<SettingsPage/>}<footer className="main-footer">“No known issues” is not a guarantee of security. Monitoring may miss incidents. · SiteWatch {publicDemo?'public demo':'11.0.0'}</footer></main></div></div>
}
