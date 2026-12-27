import { bulletinUrl } from '../services/backend'
import benchmark from '../evaluation.json'
import { useState } from 'react'
import { Activity, AlertCircle, CheckCircle2, ChevronRight, Clock3, ExternalLink, FlaskConical, GitBranch, Globe2, Radio, ShieldCheck } from 'lucide-react'
import type { Site } from '../types'
import type { Decision, Monitoring } from '../services/forgeClient'
import { siteWatch } from '../services/siteWatch'
import { relative, useApp } from './shared'
import './monitoring.css'

const reviewReasons:Record<string,string>={
  source_limit:'There are more sources than this review supports.',
  coverage:'The review could not account for all the evidence.',
  individual_impact_unknown:'There is not enough evidence to rate the impact on people.',
  wire_review:'The report needs validation before delivery.',
  guidance_review:'The recommended steps need further review.',
  scope_excluded:'The notice excludes the tracked service or product.',
  possible_truncation:'The source may be incomplete.',
  citation_review:'A claim could not be verified against its source.',
  field_review:'The exposed data types need confirmation.',
  catalog_review:'The catalog and the source text need reconciliation.',
  assessment_review:'The incident assessment needs further review.',
  context_review:'The notice has unresolved context.',
  ambiguous_repeat:'Repeated statements need clarification.',
  conflicting_sources:'The sources disagree.',
  unverified_origin:'The publisher could not be verified.',
}
const labels:Record<string,string>={
  confirmed:'Waiting for dispatch', queued:'Queued', processing:'Analyzing',
  review:'Under review', held:'Held for review', rejected:'Rejected',
  failed:'Technical failure', completed:'Verified', partial:'Partially verified', unrelated:'Excluded',
  superseded:'Replaced · history only', withdrawn:'Withdrawn · history only',
}
const format=(value:string)=>value.replaceAll('_',' ')
function DecisionBadge({state}:{state:string}){
  const tone=state==='completed'?'verified':state==='failed'?'error':
    ['review','held','rejected','partial'].includes(state)?'review':
    ['confirmed','queued','processing'].includes(state)?'pending':'neutral'
  const Icon=state==='completed'?CheckCircle2:tone==='error'||tone==='review'?AlertCircle:tone==='pending'?Clock3:null
  return <span className={'monitoring-badge '+tone}>{Icon&&<Icon size={14} aria-hidden="true"/>}{labels[state]??format(state)}</span>
}

function Timeline({item,site}:{item:Decision,site?:Site}){
  const domain=site?.domain??'Tracked service'
  const bulletin=item.state==='held'&&item.source==='hibp'?bulletinUrl(item.bulletin_id):null
  const steps=[
    ['Evidence retrieved',item.detected],['Service matched',item.matched],
    ['Candidate reviewed'+(item.reviewer?' by '+item.reviewer:''),item.reviewed],['Queued',item.queued],
    ['Dispatched',item.started],['Analysis finished',item.finished],['Added to inbox',item.delivered],
  ].filter(([,date])=>date)
  return <details className="decision">
    <summary className="decision-summary">
      <span className="decision-icon"><Globe2 size={19} aria-hidden="true"/></span>
      <span className="decision-identity">
        <strong>{domain}</strong>
        <span className="decision-subtitle">{item.title} <span className="decision-version">v{item.revision}</span></span>
      </span>
      <DecisionBadge state={item.state}/>
      <ChevronRight className="decision-chevron" size={18} aria-hidden="true"/>
    </summary>
    <div className="decision-details">
      <dl className="decision-metadata">
        <div><dt>Source</dt><dd>{item.source==='hibp'?'Have I Been Pwned':'Fictional evidence'}</dd></div>
        <div><dt>Match method</dt><dd>{format(item.method)}</dd></div>
        <div><dt>Decision reason</dt><dd>{format(item.reason)}</dd></div>
        {item.engine&&<div><dt>Analysis</dt><dd>{item.engine.startsWith('mock/')?'Simulated report':item.engine}</dd></div>}
        {item.feedback&&<div><dt>Inbox status</dt><dd>{format(item.feedback)}</dd></div>}
      </dl>
      {item.review_reason&&<p className="hold-reason"><strong>Why this report is held</strong> {reviewReasons[item.review_reason]??format(item.review_reason)}</p>}
      {bulletin&&<p>The catalog lists this service. The report is under review and personal exposure is unknown.{' '}
        <a className="text-link" href={bulletin} target="_blank" rel="noopener noreferrer">Read the public notice on Have I Been Pwned <ExternalLink size={13} aria-hidden="true"/></a>
      </p>}
      {item.quote&&<blockquote>“{item.quote}”</blockquote>}
      {site && item.finished && item.state==='completed' && Date.parse(site.addedAt)>Date.parse(item.finished)&&
        <p className="monitoring-note"><CheckCircle2 size={16} aria-hidden="true"/> Reused a previously verified report for this service.</p>}
      {item.error&&<p className="monitoring-error" role="alert"><AlertCircle size={16} aria-hidden="true"/><span>{item.error==='incomplete_evidence'?'Evidence collection':item.method==='candidate'?'Monitoring Agent':'Risk Agent'} · {format(item.error)}. {item.error==='configuration_error'?'Check the service credentials and model permissions.':item.error==='daily_limit'?'Wait until the next UTC day before retrying.':''}</span></p>}
      {!!steps.length&&<div className="decision-progress">
        <h3>Activity</h3>
        <ol>{steps.map(([label,date])=><li key={label}><span>{label}</span><time dateTime={date!}>{new Date(date!).toLocaleString()}</time></li>)}</ol>
      </div>}
    </div>
  </details>
}

export function MonitoringPanel({data,sites}:{data:Monitoring,sites:Site[]}){
  const {run,busy}=useApp()
  const initial=new URLSearchParams(location.hash.split('?')[1]).get('timeline')
  const [filter,setFilter]=useState(initial==='review'?'Under review':initial==='failures'?'Failures':'All decisions')
  const rows=data.decisions.filter(row=>filter==='All decisions' ||
    (filter==='Under review'&&['review','held','rejected'].includes(row.state))||
    (filter==='History'&&['withdrawn','superseded'].includes(row.state))||
    (filter==='Failures'&&row.state==='failed'))
  const workerReady=data.scheduler==='running'||data.scheduler==='fixture replay'
  const agentReady=['connected','mock'].includes(data.risk)
  return <section className="card panel monitoring-panel" id="monitoring-timeline" tabIndex={-1} aria-label="Monitoring timeline">
    <header className="panel-header monitoring-title">
      <div className="monitoring-heading"><span className="monitoring-heading-icon"><Activity size={20} aria-hidden="true"/></span><div><h2>Monitoring timeline</h2><p>{data.decisions.length} recent {data.decisions.length===1?'decision':'decisions'}</p></div></div>
      <select className="field monitoring-filter" aria-label="Filter decisions" value={filter} onChange={e=>setFilter(e.target.value)}>
        {['All decisions','Under review','History','Failures'].map(v=><option key={v}>{v}</option>)}
      </select>
    </header>
    <div className="monitoring-health">
      <div className="monitoring-health-item"><Radio size={17} aria-hidden="true"/><div><span>Worker</span><strong><i className={'monitoring-dot '+(workerReady?'online':'attention')}/>{format(data.scheduler)}</strong><small>Last heartbeat · {relative(data.last_beat)}</small></div></div>
      <div className="monitoring-health-item"><GitBranch size={17} aria-hidden="true"/><div><span>Matching</span><strong>{data.classifier==='openai'?'OpenAI':format(data.classifier)}</strong></div></div>
      <div className="monitoring-health-item"><ShieldCheck size={17} aria-hidden="true"/><div><span>Risk agent</span><strong><i className={'monitoring-dot '+(agentReady?'online':'attention')}/>{data.risk==='mock'?'Simulated':format(data.risk)}</strong><small>{data.engine}</small></div></div>
    </div>
    {!!data.advisories?.length&&<details className="monitoring-evaluation feed-summary">
      <summary><Radio size={17} aria-hidden="true"/><span>Public advisory feeds · {data.advisories.filter(feed=>feed.state==='ok').length} of {data.advisories.length} current</span><ChevronRight className="decision-chevron" size={18} aria-hidden="true"/></summary>
      <div className="evaluation-details">
      <p>Sampled software advisories provide background only. They cannot establish account exposure or prove that a site uses a product.</p>
      {data.advisories.map(feed=><p key={feed.source}>{feed.source} · {feed.state} · last success {relative(feed.success_at)}
        {feed.url&&/^https:\/\/(www\.cisa\.gov|nvd\.nist\.gov|www\.mozilla\.org)\//.test(feed.url)&&
          <> · <a className="text-link" href={feed.url} target="_blank" rel="noopener noreferrer">{feed.title}</a></>}</p>)}
      </div>
    </details>}
    {!!data.failed&&<div className="monitoring-retry"><span><AlertCircle size={16} aria-hidden="true"/> {data.failed} failed {data.failed===1?'analysis':'analyses'}</span><button className="btn secondary" disabled={busy} onClick={()=>run(()=>siteWatch.requestCheck(undefined,true),'Retry requested.')}>Retry up to 3 failed analyses</button></div>}
    <div className="monitoring-rows">
      {!rows.length&&<div className="monitoring-empty"><Activity size={21} aria-hidden="true"/><p>No matching decisions in recent activity.</p></div>}
      {rows.map((row,i)=><Timeline key={[row.watch_id,row.matched,row.queued,i].join(':')} item={row}
        site={sites.find(s=>s.watchId===row.watch_id)}/>)}
    </div>
    {data.truncated&&<p className="monitoring-truncated subtle">Showing the latest 100 decisions.</p>}
    <details className="monitoring-evaluation">
      <summary><FlaskConical size={18} aria-hidden="true"/><span><strong>Evaluation · {benchmark.cases} fictional cases</strong><small>Domain matching benchmark · {benchmark.measured}</small></span><ChevronRight className="decision-chevron" size={18} aria-hidden="true"/></summary>
      <div className="evaluation-details">
        <p>Confirmed matches require an exact domain or a verified alias.</p>
        <div className="table-scroll"><table>
          <thead><tr><th>Policy</th><th>Precision</th><th>Recall</th><th>Missed</th><th>False alarms</th></tr></thead>
          <tbody>{[benchmark.exact,benchmark.with_aliases].map((row,i)=><tr key={i}>
            <td>{i?'With aliases':'Exact only'}</td>
            <td>{(row.precision*100).toFixed(1)}%</td><td>{(row.recall*100).toFixed(1)}%</td>
            <td>{row.missed}</td><td>{row.false_positive}</td>
          </tr>)}</tbody>
        </table></div>
        <p>{benchmark.model} reviewed {benchmark.model_calls} ambiguous notices. {benchmark.validated} responses passed validation,
          {' '}{benchmark.excluded} excluded, {benchmark.wrong_exclusions} incorrect exclusions. Mean response time {benchmark.mean_ms} ms.</p>
        <p className="subtle">Small fixed sample. The model can flag or exclude a candidate. It cannot confirm exposure.</p>
      </div>
    </details>
  </section>
}
