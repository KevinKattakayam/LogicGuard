import {useEffect,useState} from 'react'
import {api,post} from './api'
import {fromMinor,minorInput,toMinor} from './money'
import {ClarificationPanel} from './mcap'

type Step={operation:string;accepted:boolean;reason:string;active_policy:string;record_status:string|null;approval_policy:string|null}
type Outcome={steps:Step[];decision:string;accepted:boolean;approval_policy:string|null}
type Simulation={kind:string;release_authority:false;candidate_executed:false;revision:number;
 source_limit_minor:number;proposed_limit_minor:number;proposed_limit_is_authoritative:boolean;
 amount_minor:number;pending_rule:string;approval_state:string;
 cases:{case_id:string;title:string;previous:Outcome;proposed:Outcome;outcome_changed:boolean;obligation_ids:string[]}[];
 limitation:string}
type Boundaries={kind:'REFERENCE_DECISION_BOUNDARIES';release_authority:false;candidate_executed:false;
 boundary_amount_count:number;reference_world_executions:number;limitation:string;
 rows:{amount_minor:number;boundary_labels:string[];cases:{case_id:string;previous:{accepted:boolean;reason:string};proposed:{accepted:boolean;reason:string};outcome_changed:boolean}[]}[]}
type Revision={revision:number;created_at:string;state:string;source_hashes:string[];
 old_policy:{approval_limit_minor:number;aggregate_cap_minor:number};
 new_policy:{approval_limit_minor:number;aggregate_cap_minor:number};
 selected_interpretations:Record<string,string>;interpretation_values?:{field:string;hypothesis_id:string;value:string|null}[];contract_hash:string|null;
 runs:{id:string;state:string;decision:string|null;scope_id:string}[]}
type History={kind:string;current_revision:number;revisions:Revision[];limitation:string}

export function PolicySimulator({changeId,revision,oldLimit,newLimit,showClarification=true}:{changeId:string;revision:number;oldLimit:number;newLimit:number;showClarification?:boolean}){
 const boundary=Math.min(Math.min(oldLimit,newLimit)+1,10**12)
 const [amount,setAmount]=useState(minorInput(boundary))
 const [alternative,setAlternative]=useState('')
 const [rule,setRule]=useState<'ACTIVE_POLICY'|'CREATION_POLICY'>('ACTIVE_POLICY')
 const [result,setResult]=useState<Simulation|null>(null)
 const [boundaries,setBoundaries]=useState<Boundaries|null>(null)
 const [error,setError]=useState('')
 const [busy,setBusy]=useState(false)
 useEffect(()=>{setAmount(minorInput(Math.min(Math.min(oldLimit,newLimit)+1,10**12)));setAlternative('');setResult(null);setBoundaries(null);setError('')},[changeId,revision,oldLimit,newLimit])
 async function compare(){
  setError('');setResult(null);setBusy(true)
  try{
   const data=await post<Simulation>(`/changes/${encodeURIComponent(changeId)}/simulate`,{
    revision,amount_minor:toMinor(amount),pending_rule:rule,
    proposed_limit_minor:alternative.trim()?toMinor(alternative):null})
   if(!Array.isArray(data.cases)||data.release_authority!==false||data.candidate_executed!==false)throw new Error('Invalid simulation response')
   setResult(data)
  }catch(exc){setError(exc instanceof Error?exc.message:String(exc))}finally{setBusy(false)}
 }
 async function explore(){
  setError('');setBoundaries(null);setBusy(true)
  try{
   const data=await post<Boundaries>(`/changes/${encodeURIComponent(changeId)}/boundaries`,{
    revision,pending_rule:rule,proposed_limit_minor:alternative.trim()?toMinor(alternative):null})
   if(!Array.isArray(data.rows)||data.rows.length>6||data.release_authority!==false||data.candidate_executed!==false)throw new Error('Invalid boundary response')
   setBoundaries(data)
  }catch(exc){setError(exc instanceof Error?exc.message:String(exc))}finally{setBusy(false)}
 }
 return <><section className="panel v4-simulator" aria-label="Interactive policy simulator">
  <div className="panel-title"><div><span className="eyebrow">Reference-only policy analysis</span><h2>Interactive policy simulator</h2></div><span className="research-mode">No release authority</span></div>
  <p>Compare supported synthetic refund decisions before approval. The proposed threshold below is an optional what-if value; changing it here does not edit the contract.</p>
  <div className="v4-controls">
   <label>Refund amount (₹)<input inputMode="decimal" value={amount} onChange={e=>{setAmount(e.target.value);setResult(null)}}/></label>
   <label>Alternative proposed limit (₹, optional)<input inputMode="decimal" value={alternative} onChange={e=>{setAlternative(e.target.value);setResult(null);setBoundaries(null)}} placeholder={minorInput(newLimit)}/></label>
   <label>Pending approval interpretation<select value={rule} onChange={e=>{setRule(e.target.value as typeof rule);setResult(null);setBoundaries(null)}}><option value="ACTIVE_POLICY">Active policy</option><option value="CREATION_POLICY">Creation policy</option></select></label>
  </div>
  <p className="muted">Snapshot limits: previous {fromMinor(oldLimit)} · proposed {fromMinor(newLimit)}. Boundary input starts one minor unit above the lower limit; edit it to test another supported amount.</p>
  <button className="secondary" disabled={busy} onClick={()=>void compare()}>{busy?'Evaluating reference…':'Compare reference outcomes'}</button>
  <button className="secondary v5-boundary-action" disabled={busy} onClick={()=>void explore()}>Explore threshold boundaries</button>
  {error&&<p role="alert" className="alert error">{error}</p>}
  {result&&<div aria-label="Simulated policy outcomes"><p className="muted">{result.proposed_limit_is_authoritative?'Validated proposed threshold':'Speculative threshold; not the approved policy'}: {fromMinor(result.proposed_limit_minor)}. {result.limitation}</p>
   {result.cases.map(item=><div className="v4-case" key={item.case_id}><h3>{item.title} <span className={'badge '+(item.outcome_changed?'changed':'satisfied')}>{item.outcome_changed?'Outcome changed':'Outcome preserved'}</span></h3>
    <div className="v4-outcomes"><div><b>Previous policy</b><strong>{item.previous.accepted?'Allowed':'Denied'} · {item.previous.decision}</strong><small>{item.previous.steps.map(s=>s.operation).join(' → ')}</small></div><div><b>Proposed policy</b><strong>{item.proposed.accepted?'Allowed':'Denied'} · {item.proposed.decision}</strong><small>{item.proposed.steps.map(s=>s.operation).join(' → ')}</small></div></div>
    <details><summary>Reference observations and provenance</summary><pre className="raw">{JSON.stringify({previous:item.previous.steps,proposed:item.proposed.steps},null,2)}</pre></details>
   </div>)}</div>}
  {boundaries&&<section className="v5-boundaries" aria-label="Decision boundary results"><h3>Policy decision boundaries</h3><p className="muted">{boundaries.boundary_amount_count} distinct amounts · {boundaries.reference_world_executions} reference worlds. {boundaries.limitation}</p><p className="muted v5-scroll-hint">Scroll the table horizontally to compare both policy decisions on a narrow screen.</p><div className="table-scroll"><table><thead><tr><th>Amount</th><th>Boundary</th><th>Business case</th><th>Previous</th><th>Proposed</th><th>Comparison</th></tr></thead><tbody>{boundaries.rows.flatMap(row=>row.cases.map(item=><tr key={`${row.amount_minor}:${item.case_id}`}><td>{fromMinor(row.amount_minor)}</td><td>{row.boundary_labels.join(', ').replaceAll('_',' ').toLowerCase()}</td><td>{item.case_id.replaceAll('_',' ').toLowerCase()}</td><td>{item.previous.accepted?'Allowed':'Denied'} · {item.previous.reason}</td><td>{item.proposed.accepted?'Allowed':'Denied'} · {item.proposed.reason}</td><td><span className={'badge '+(item.outcome_changed?'changed':'satisfied')}>{item.outcome_changed?'Changed':'Preserved'}</span></td></tr>))}</tbody></table></div></section>}
 </section>{showClarification&&<ClarificationPanel key={`${changeId}:${revision}`} path={`/changes/${encodeURIComponent(changeId)}/mcap?revision=${revision}`} title="Outcome sensitivity and clarification" changeId={changeId} revision={revision}/>}</>
}

export function ContractEvolution({changeId}:{changeId:string}){
 const [history,setHistory]=useState<History|null>(null)
 const [error,setError]=useState('')
 const [left,setLeft]=useState(1)
 const [right,setRight]=useState(1)
 useEffect(()=>{let active=true;setHistory(null);setError('');api<History>(`/changes/${encodeURIComponent(changeId)}/history`)
  .then(value=>{if(!Array.isArray(value.revisions))throw new Error('Invalid revision history');if(active){setHistory(value);setLeft(value.revisions[0]?.revision||1);setRight(value.current_revision)}})
  .catch(exc=>{if(active)setError(String(exc))});return()=>{active=false}},[changeId])
 const first=history?.revisions.find(r=>r.revision===left)
 const second=history?.revisions.find(r=>r.revision===right)
 return <section className="panel v4-history" aria-label="Contract evolution history"><div className="panel-title"><h2>Contract evolution history</h2><span className="research-mode">Stored revisions only</span></div>
  {error&&<p role="alert">History unavailable: {error}</p>}
  {!history&&!error&&<p className="muted">Loading recorded revisions…</p>}
  {history&&<><p className="muted">{history.limitation}</p><div className="v4-controls">
   <label>Earlier revision<select value={left} onChange={e=>setLeft(Number(e.target.value))}>{history.revisions.map(r=><option key={r.revision} value={r.revision}>Revision {r.revision}</option>)}</select></label>
   <label>Compare with<select value={right} onChange={e=>setRight(Number(e.target.value))}>{history.revisions.map(r=><option key={r.revision} value={r.revision}>Revision {r.revision}</option>)}</select></label>
  </div>{first&&second&&<div className="v4-outcomes"><div><b>Revision {first.revision} · {first.state}</b><span>Approval limit {fromMinor(first.new_policy.approval_limit_minor)}</span><span>Account cap {fromMinor(first.new_policy.aggregate_cap_minor)}</span><small className="wrap">Contract {first.contract_hash||'not approved'}</small><small>{first.runs.length} recorded runs</small></div><div><b>Revision {second.revision} · {second.state}</b><span>Approval limit {fromMinor(second.new_policy.approval_limit_minor)}</span><span>Account cap {fromMinor(second.new_policy.aggregate_cap_minor)}</span><small className="wrap">Contract {second.contract_hash||'not approved'}</small><small>{second.runs.length} recorded runs</small></div></div>}
  {history.revisions.map(r=><details key={r.revision}><summary>Revision {r.revision} · {r.state} · {r.runs.length} runs</summary><p>Selected interpretations: {r.interpretation_values?.length?r.interpretation_values.map(x=>`${x.field}: ${x.value||'unresolved identity'}`).join(' · '):Object.keys(r.selected_interpretations).length?'selection identities recorded; values unavailable':'none recorded'}</p><p>Source hashes: <span className="wrap mono">{r.source_hashes.join(', ')}</span></p><ul>{r.runs.map(run=><li key={run.id}><span className="mono">{run.id.slice(0,12)}</span> · {run.scope_id} · {run.decision||run.state}</li>)}</ul></details>)}</>}
 </section>
}
