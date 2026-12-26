import {useState} from 'react'
import {adapt,type Input} from './adapter'

const labels:Record<string,string>={exposed:'Exposed',ruled_out:'Ruled out',unclear:'Unclear',conflicting:'Conflicting reports'}
const priorities:Record<string,string>={now:'Do now',soon:'Do soon',monitor:'Keep an eye on this'}
const choices:Record<string,string>={yes:'Yes',no:'No',unknown:'I’m not sure'}

function Question({id,text,options}:{id:string,text:string,options:string[]}){
  const [answer,set]=useState('')
  return <fieldset>
    <legend>{text}</legend>
    <div className="choices">
      {[...new Set([...options,'unknown'])].filter(x=>Object.hasOwn(choices,x)).map(x=>
        <label key={x}><input autoComplete="off" type="radio" name={id} checked={answer===x} onChange={()=>set(x)}/> {choices[x]}</label>)}
      <button onClick={()=>set('skip')}>Skip</button>
      <button onClick={()=>set('')}>Clear</button>
    </div>
    <p role="status">{answer==='skip'?'Skipped.':answer?'Personalization is unavailable. The general advice above is unchanged.':'No answer selected.'}</p>
  </fieldset>
}

export function Preview({input,source,reader,revision}:{input?:Input|null,source:string,reader:string,revision:number}){
  if(input===undefined)return <p role="status">Loading report…</p>
  if(!input)return <p role="alert">Report unavailable. Exposure is unknown.</p>
  const r=adapt(input)
  const title=(id:string)=>id==='ev-demo-1'?source:id
  return <article key={JSON.stringify([reader,input.analysis.incident_id,revision])}>
    <header><strong>SiteWatch · Fictional preview</strong><h1>{r.domain}</h1>
      <b>{r.band?r.band+' potential impact':'Impact rating unavailable'}</b>
      <p>Personal exposure: unknown.</p><p>{r.guidance.summary}</p>
      {r.unresolved&&<p>Earlier activity still needs checking.</p>}
      {r.guidance.review_required&&<p>Some details still need review.</p>}
    </header>
    <section><h2>What the notice says</h2>
      {Object.entries(labels).map(([key,label])=>r.findings.filter(f=>f.verdict===key).map(f=>
        <div key={f.field} className="finding"><strong>{f.label} · {label}</strong>
          {f.evidence.map((e,i)=><div key={i}><q>{e.quote}</q><small>{title(e.source_id)} · Passage {e.passage}</small></div>)}
        </div>))}
    </section>
    <section><h2>Recommended actions</h2><p>{r.guidance.scope}</p>
      {r.actions.map(a=><details className="report-detail" key={a.id} open={a.first}>
        <summary>{priorities[a.priority]??'Guidance'} · {a.title}</summary>
        <p>{a.action}</p><p><strong>Why</strong> — {a.reason}</p>
        <ol>{a.steps.map((s,i)=><li key={i}>{s}</li>)}</ol>
        <p><strong>How to check</strong> — {a.done_when}</p>
        <p><strong>Remaining risk</strong> — {a.remaining_risk}</p>
        {a.citations.map((e,i)=><small key={i}>{e?title(e.source_id)+' · Passage '+e.passage+' · “'+e.quote+'”':'Citation unavailable'}</small>)}
      </details>)}
    </section>
    {!!r.questions.length&&<section><h2>Optional questions</h2><p>{r.guidance.privacy_note}</p>
      <p>Preview only. Answers stay on this page and do not change your advice.</p>
      {r.questions.map(q=><Question key={q.id} id={q.id} text={q.text} options={q.choices}/>)}
    </section>}
  </article>
}
