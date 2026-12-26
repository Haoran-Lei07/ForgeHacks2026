import { useState } from 'react'
import type { Alert } from '../services/forgeClient'

const checks = [
  ['Did you reuse a password on this service?', 'Replace each reused password with a unique one.'],
  ['Have you seen unfamiliar sign-ins?', 'Open the official app, review active sessions and sign out unfamiliar devices.'],
]
function PrivateCheck() {
  const [answers, setAnswers] = useState<string[]>([])
  return <details className="decision" onToggle={event => {
    if (!event.currentTarget.open) setAnswers([])
  }}>
    <summary>Optional private check</summary>
    <p>Answers stay on this screen and clear when you close this section. You can skip either question. Personal exposure remains unknown.</p>
    {checks.map(([question, action], i) => <div key={question}>
      <label>{question} <select value={answers[i] || ''} onChange={event => {
        const next = [...answers]
        next[i] = event.target.value
        setAnswers(next)
      }}>
        <option value="">Skip</option><option>Yes</option><option>No</option><option>Unsure</option>
      </select></label>
      {answers[i] === 'Yes' && <p>{action}</p>}
      {answers[i] === 'Unsure' && <p>Check the security settings in the official app.</p>}
    </div>)}
    <button className="btn secondary" onClick={() => setAnswers([])}>Clear answers</button>
  </details>
}

export function ReportDetails({report, sources}: Pick<Alert, 'report' | 'sources'>) {
  if (report.schema_version !== '2.0') return null
  return <div className="report-details">
    {report.scope_notes?.map(note => <p key={note}><strong>Who this applies to</strong> · {note}</p>)}
    {report.plan?.map((action, i) => <details key={action.id} className="decision">
      <summary>{i + 1}. {action.title} · {action.priority}</summary>
      <p>{action.reason}</p>
      <ol>{action.steps.map((step, j) => <li key={j}>{step}</li>)}</ol>
      <p><strong>How to confirm</strong> · {action.done_when}</p>
      <p><strong>Remaining risk</strong> · {action.remaining_risk}</p>
    </details>)}
    <PrivateCheck/>
    <details className="decision">
      <summary>Check the original passages</summary>
      {report.citations?.map((ref, i) => {
        const source = sources.find(s => s.id === ref.source_id)
        const excerpt = Array.from(source?.excerpt ?? '')
        const claim = report.claims[ref.claim_index]
        if (ref.offset_unit !== 'unicode_code_point' || !source || !claim?.evidence_ids.includes(source.id) || ref.start < 0 ||
            ref.end > excerpt.length || ref.start >= ref.end) return <p key={i}>Evidence unavailable</p>
        return <div key={i}>
          <p>{claim.text} · Evidence {sources.indexOf(source)+1}, passage {ref.passage}</p>
          <blockquote>{excerpt.slice(ref.start, ref.end).join('')}</blockquote>
        </div>
      })}
    </details>
  </div>
}
