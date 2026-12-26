import {it,expect} from 'vitest'
import {renderToStaticMarkup as render} from 'react-dom/server'
import {Preview} from './Preview'
import {ReportPlan} from '../../src/components/ReportPlan'
import fixture from './fixture.json'
import {adapt,type Input} from './adapter'

const view=(input?:Input|null)=>render(<Preview reader="a" revision={1} source="<img src=x onerror=alert(1)>" input={input}/>)
it('separates service findings, personal uncertainty and advice',()=>{
 const html=view(fixture)
 for(const value of ['Moderate potential impact','Personal exposure: unknown','Passwords · Ruled out','Email addresses · Exposed','Keep an eye on this','&lt;img','details class="report-detail" open'])expect(html).toContain(value)
 expect(html).not.toMatch(/<img|href=|password_changed|Change your password/)
 expect(adapt(fixture).questions).toHaveLength(1)
})
it('matches quotes by field, source and passage',()=>{
 const input=structuredClone(fixture)
 const result=adapt(input)
 const notice='Email addresses were exposed. Passwords were not exposed.'
 for(const f of result.findings)for(const e of f.evidence)
   expect(Array.from(notice).slice(e.start,e.end).join('')).toBe(e.quote)
 expect(result.actions[0].citations[0]?.quote).toBe('Email addresses were exposed.')
 input.guidance.actions[0].evidence[0].passage=2
 expect(view(input)).toContain('Citation unavailable')
})
it('keeps missing ratings, loading and unavailable states distinct',()=>{
 expect(view()).toContain('Loading report')
 expect(view(null)).toContain('Report unavailable')
 const input:Input=structuredClone(fixture)
 input.analysis.risk.current={organization:{band:'High'}}
 expect(view(input)).toContain('Impact rating unavailable')
 input.analysis.risk.current.individual={band:null,reason:'earlier_harm_unresolved'}
 expect(view(input)).toContain('Earlier activity')
 input.analysis.risk={status:'unavailable',current:null}
 expect(view(input)).toContain('Impact rating unavailable')
})
it('renders conflicting findings without adding tasks or arbitrary questions',()=>{
 const input:Input=structuredClone(fixture)
 input.analysis.assessment.categories.credentials.types.passwords.verdict='conflicting'
 input.guidance.actions=[]
 input.guidance.first_action_id=null
 input.guidance.questions[0].id='unrecognized'
 const html=view(input)
 expect(html).toContain('Passwords · Conflicting reports')
 expect(html).not.toMatch(/<details|<fieldset/)
})
it('shows the first backend step and keeps subsequent steps in order',()=>{
 const html=render(<ReportPlan actions={['One','Two','Three']}/>)
 expect(html).toMatch(/One.*<details>.*Two.*Three/)
 expect(render(<ReportPlan actions={[]}/>)).toContain('No steps')
})
