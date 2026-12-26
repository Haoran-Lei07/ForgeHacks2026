import { bulletinUrl } from '../services/backend'
import benchmark from '../evaluation.json'
import { useState } from 'react'
import type { Site } from '../types'
import type { Decision, Monitoring } from '../services/forgeClient'
import { siteWatch } from '../services/siteWatch'
import { relative, useApp } from './shared'
import './monitoring.css'

const labels:Record<string,string>={
  confirmed:'Waiting for dispatch', queued:'Queued', processing:'Analyzing',
  review:'Under review', held:'Insufficient evidence', rejected:'Rejected',
  failed:'Technical failure', completed:'Verified', unrelated:'Excluded',
  superseded:'Replaced · history only', withdrawn:'Withdrawn · history only',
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
    <summary><strong>{domain}</strong> · {item.title} · v{item.revision} <span>{labels[item.state]??item.state}</span></summary>
    <p>{item.source==='hibp'?'Have I Been Pwned':'Fictional evidence'} · {item.method.replaceAll('_',' ')} · {item.reason.replaceAll('_',' ')}</p>
    {bulletin&&<p>The catalog lists this service. The report is under review and personal exposure is unknown.{' '}
      <a href={bulletin} target="_blank" rel="noopener noreferrer">Read the public notice on Have I Been Pwned</a>
    </p>}
    {item.quote&&<blockquote>“{item.quote}”</blockquote>}
    {item.engine&&<p>Analysis · {item.engine.startsWith('mock/')?'Simulated report':item.engine}</p>}
    {site && item.finished && item.state==='completed' && Date.parse(site.addedAt)>Date.parse(item.finished)&&
      <p>Reused a previously verified report for this service.</p>}
    {item.error&&<p role="alert">{item.method==='candidate'?'Monitoring Agent':'Risk Agent'} · {item.error.replaceAll('_',' ')}. {item.error==='configuration_error'?'Check the service credentials and model permissions.':item.error==='daily_limit'?'Wait until the next UTC day before retrying.':''}</p>}
    <ol>{steps.map(([label,date])=><li key={label}>{label} · {new Date(date!).toLocaleString()}</li>)}</ol>
    {item.feedback&&<p>Inbox status · {item.feedback.replaceAll('_',' ')}</p>}
  </details>
}

export function MonitoringPanel({data,sites}:{data:Monitoring,sites:Site[]}){
  const {run,busy}=useApp()
  const [filter,setFilter]=useState('All decisions')
  const rows=data.decisions.filter(row=>filter==='All decisions' ||
    (filter==='Under review'&&['review','held','rejected'].includes(row.state))||
    (filter==='History'&&['withdrawn','superseded'].includes(row.state))||
    (filter==='Failures'&&row.state==='failed'))
  return <section className="card panel monitoring-panel">
    <div className="monitoring-title"><h2>Monitoring timeline</h2>
      <select aria-label="Filter decisions" value={filter} onChange={e=>setFilter(e.target.value)}>
        {['All decisions','Under review','History','Failures'].map(v=><option key={v}>{v}</option>)}
      </select>
    </div>
    <p className="subtle">Worker {data.scheduler} · {relative(data.last_beat)} · Matching {data.classifier.replaceAll('_',' ')} · Risk agent {data.risk.replaceAll('_',' ')} · {data.engine}</p>
    {!!data.failed&&<button className="btn secondary" disabled={busy} onClick={()=>run(()=>siteWatch.requestCheck(undefined,true),'Retry requested.')}>Retry up to 3 failed analyses</button>}
    {!rows.length&&<p className="subtle">No matching decisions in recent activity.</p>}
    {rows.map((row,i)=><Timeline key={[row.watch_id,row.matched,row.queued,i].join(':')} item={row}
      site={sites.find(s=>s.watchId===row.watch_id)}/>)}
    <details className="decision">
      <summary>Evaluation · {benchmark.cases} fictional cases · {benchmark.measured}</summary>
      <p>Domain matching benchmark. Confirmed matches require an exact domain or a verified alias.</p>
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
    </details>
    {data.truncated&&<p>Showing the latest 100 decisions.</p>}
  </section>
}
