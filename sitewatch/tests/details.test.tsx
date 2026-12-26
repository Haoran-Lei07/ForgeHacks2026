import {it, expect} from 'vitest'
import {renderToStaticMarkup} from 'react-dom/server'
import {ReportDetails} from '../src/components/ReportDetails'
import type {Alert} from '../src/services/forgeClient'

const sources:Alert['sources']=[{id:'a',source:'hibp',url:'',excerpt:'🍁. Notice.',retrieved_at:''}]
const report:Alert['report']={
  schema_version:'2.0',job_id:'test',revision:1,status:'verified',personal_exposure:'unknown',
  severity:'medium',confidence:'limited',claims:[{text:'Finding',evidence_ids:['a']}],
  actions:[],notification_title:'Security notice',scope_notes:['Subset only'],
  citations:[{offset_unit:'unicode_code_point',claim_index:0,field:'names',verdict:'exposed',
    source_id:'a',passage:2,start:3,end:10,form:'none'}],
}
it('renders a Unicode passage with its scope and a private check',()=>{
  const html=renderToStaticMarkup(<ReportDetails report={report} sources={sources}/>)
  expect(html).toContain('<blockquote>Notice.</blockquote>')
  expect(html).toContain('Subset only')
  expect(html).toContain('Clear answers')
})
it('handles missing evidence and legacy reports',()=>{
  expect(renderToStaticMarkup(<ReportDetails report={report} sources={[]}/>)).toContain('Evidence unavailable')
  expect(renderToStaticMarkup(<ReportDetails report={{...report,schema_version:'1.0'}} sources={sources}/>)).toBe('')
})
