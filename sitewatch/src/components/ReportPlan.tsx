export function ReportPlan({actions}:{actions:string[]}){
  const [first,...rest]=actions.filter(action=>action.trim())
  return <section className="report-plan">
    <h4>Recommended actions</h4>
    {first ? <p><strong>First step</strong> {first}</p> : <p>No steps were provided with this report.</p>}
    {rest.length>0 && <details>
      <summary>{rest.length} more {rest.length===1?'recommendation':'recommendations'}</summary>
      <ol start={2}>{rest.map((text,i)=><li key={i}>{text}</li>)}</ol>
    </details>}
  </section>
}
