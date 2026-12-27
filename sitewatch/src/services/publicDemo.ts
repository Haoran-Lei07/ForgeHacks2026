import type { Incident, Site, WatchState } from '../types'
import type { Alert, Decision, Monitoring } from './forgeClient'
import { defaultState, daysAgo } from './mockData'
import fixture from './publicDemoFixture.json'

const stamp = () => new Date().toISOString()
const engine = 'mock/fixture-replay'
const target = 'notes.example'
export const demoTarget = target
const evidence = fixture.job.evidence[0]
const report: Alert['report'] = {
  ...fixture.report as Alert['report'],
  schema_version: '2.0',
  scope_notes: ['This fictional service notice does not establish whether your own information was exposed.'],
  citations: [{offset_unit:'unicode_code_point',claim_index:0,field:'email_addresses',verdict:'exposed',
    source_id:evidence.id,passage:1,start:0,end:Array.from(evidence.excerpt).length,form:'none'}],
  plan: [{id:'verify_messages',priority:'monitor',title:'Verify unexpected messages independently',
    steps:['Pause before opening links or attachments.','Open the official app or website yourself.','Verify the request independently; never share a sign-in code.'],
    reason:'The example report includes email addresses.',
    done_when:'You have verified or reported the unexpected request.',
    remaining_risk:'Repeat this check for future suspicious messages.'}],
}
function sampleIncident(): Incident {
  return {id:'public-notes-demo',site:target,title:'Notes Example',type:'Data breach',severity:'Medium',
    happenedAt:daysAgo(6),disclosedAt:daysAgo(1),dataExposed:fixture.job.incident.data_classes,sourceLink:'',
    description:'Fictional service notice: support requests exposed email addresses.',resolved:false,report,
    sources:[{...evidence,source:'demo_fixture',retrieved_at:daysAgo(1)}],backendDemo:true,engine}
}
function demoSite(domain:string,days:number,checked:boolean):Site{
  return {domain,watchId:'sample:'+domain,favicon:null,firstVisit:daysAgo(days),lastVisit:daysAgo(1),
    lastChecked:checked?daysAgo(0,3):null,status:domain===target?'Needs attention':'Not checked yet',
    hasAccount:domain===target,addedAt:daysAgo(days),visitHistory:[daysAgo(1),daysAgo(days)]}
}
type Phase = 'queued'|'processing'|'completed'
function tracking(phase:Phase,started:string,previous?:Monitoring):Monitoring {
  const now=stamp()
  const old=previous?.decisions[0]
  const row:Decision={watch_id:'sample:'+target,title:'Notes Example',revision:1,state:phase,
    method:'exact_domain',reason:'affected_domain_listed',source:'demo_fixture',quote:evidence.excerpt,
    engine,error:null,feedback:null,detected:started,matched:started,reviewed:null,queued:started,
    started:phase==='queued'?null:old?.started||now,finished:phase==='completed'?now:null,delivered:phase==='completed'?now:null}
  const held:Decision={...row,title:'Example Holdings',state:'held',method:'candidate',reason:'ambiguous_parent_company',
    quote:'The parent of Notes Example disclosed an incident. Its scope is unknown.',review_reason:'context_review',
    queued:null,started:null,finished:null,delivered:null}
  return {engine,classifier:'simulated',scheduler:'fixture replay',risk:'mock',last_beat:now,
    decisions:[row,held],truncated:false,pending:phase==='completed'?0:1,held:1,failed:0}
}
export function publicDemoState():WatchState{
  return {...defaultState(),onboarded:true,demo:true,sites:[demoSite(target,24,true),demoSite('mail.example',12,false),demoSite('drive.example',8,false)],
    incidents:[sampleIncident()],lastFullCheck:daysAgo(0,3),demoMonitoring:tracking('completed',daysAgo(0,3))}
}
export function replayDemo(state:WatchState,phase:Phase,started:string,domain?:string):WatchState{
  if(domain&&domain!==target)return state
  if(!state.sites.some(s=>s.domain===target))return state
  return {...state,demo:true,
    sites:state.sites.map(s=>s.domain===target?{...s,watchId:'sample:'+target,
      status:phase==='completed'?'Needs attention':'Monitoring',lastChecked:phase==='completed'?stamp():s.lastChecked}:s),
    incidents:[...state.incidents.filter(i=>i.id!=='public-notes-demo'),...(phase==='completed'?[sampleIncident()]:[])],
    demoMonitoring:tracking(phase,started,state.demoMonitoring),lastFullCheck:phase==='completed'?stamp():state.lastFullCheck}
}
