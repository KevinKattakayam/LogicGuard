type GuideChange={id:string;title:string;state:string;revision:number}
type GuideRun={id:string;change_id:string;decision:string|null;state:string}

export function JudgeJourney({changes,runs,onNavigate}:{changes:GuideChange[];runs:GuideRun[];
 onNavigate:(page:'Change Requests'|'Intent Review'|'Contracts'|'Verification Runs'|'Findings & Diagnosis'|'Evidence & Reports'|'Research Lab',changeId?:string,runId?:string)=>void}){
 const latest=changes[0]
 const recent=runs.find(r=>r.change_id===latest?.id)
 const steps:[string,string,Parameters<typeof onNavigate>[0],string|undefined,string|undefined][]=[
  ['1 · Propose a policy change','Create or inspect a synthetic refund policy revision.','Change Requests',latest?.id,undefined],
  ['2 · Compare and clarify','Use reference-only simulation and distinguishing experiments; review interpretations.','Intent Review',latest?.id,undefined],
  ['3 · Approve exact intent','An authenticated reviewer approves supported semantics for this revision.','Contracts',latest?.id,undefined],
  ['4 · Verify the candidate','Run the allowlisted correct or controlled faulty implementation.','Verification Runs',recent?.change_id||latest?.id,recent?.id],
  ['5 · Inspect the finding','Compare recorded observations and replay a confirmed semantic discrepancy.','Findings & Diagnosis',recent?.change_id,recent?.id],
  ['6 · Review release evidence','Trace required subcases, gaps, identity bindings and the existing gate verdict.','Evidence & Reports',recent?.change_id,recent?.id],
  ['7 · Examine research limits','Inspect retained four-world and oracle-audit results without release authority.','Research Lab',undefined,undefined],
 ]
 return <section className="panel v4-guide" aria-label="Guided judge workspace"><div className="panel-title"><div><span className="eyebrow">Offline synthetic walkthrough</span><h2>Guided judge workspace</h2></div><span className="research-mode">Actual application state</span></div>
  <p>Follow one business change from proposed policy to a scoped release review. Each step opens the existing workspace; it does not skip approval or create a result.</p>
  <ol>{steps.map(([title,detail,page,changeId,runId])=><li key={title}><div><b>{title}</b><small>{detail}</small></div><button className="text-button" onClick={()=>onNavigate(page,changeId,runId)}>Open {page}</button></li>)}</ol>
  {!latest&&<p className="muted">No change exists yet. Begin with a new synthetic change request.</p>}
 </section>
}
