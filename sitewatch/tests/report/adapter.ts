import fixture from './fixture.json'
type Rating={band:string|null,reason?:string|null}
type Assessment={individual?:Rating|null,organization?:Rating|null}
type Draft=typeof fixture
export type Input={
  analysis:Omit<Draft['analysis'],'risk'>&{risk:{status:string,current:Assessment|null}}
  guidance:Omit<Draft['guidance'],'first_action_id'>&{first_action_id:string|null}
}
const verdicts=['exposed','ruled_out','unclear','conflicting']
const keys=['suspicious_activity','password_changed','password_reused','mfa_enabled']
export function adapt({analysis,guidance}:Input){
  const current=analysis.risk.status==='unavailable'?null:analysis.risk.current
  const findings=Object.values(analysis.assessment.categories).flatMap(group=>
    Object.entries(group.types).map(([field,value])=>({field,...value,
      verdict:verdicts.includes(value.verdict)?value.verdict:'unclear'})))
  return {
    domain:analysis.domain,
    band:current?.individual?.band??null,
    unresolved:current?.individual?.reason==='earlier_harm_unresolved',
    findings, guidance,
    questions:guidance.questions.filter(q=>keys.includes(q.id)),
    actions:guidance.actions.map(a=>({...a,first:a.id===guidance.first_action_id,
      citations:a.evidence.map(ref=>findings.find(f=>f.field===ref.field)?.evidence.find(
        e=>e.source_id===ref.source_id && e.passage===ref.passage))}))
  }
}
