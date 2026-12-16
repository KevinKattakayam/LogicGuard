import {useEffect,useState} from 'react'
import {api} from './api'

type ApplicabilityRow={run_id:string;run_revision:number;state:string;reason:string;scope_id:string;gate_decision:string|null;contract_hash:string|null;candidate_manifest_hash:string|null;identity_state:string}
type Applicability={release_authority:false;current_revision:number;current_contract_hash:string|null;runs:ApplicabilityRow[];limitation:string}
type PlanItem={priority:number;kind:string;obligation:string|null;subcase:string|null;expected_evidence:string;recorded_evidence:string[];reason:string;supported_action:string;prerequisites:string[];revision:number}
type ReviewPlan={release_authority:false;gate_decision:string|null;items:PlanItem[];limitation:string}
type Summary={run_id:string;revision:number;contract_hash:string|null;scope_id:string;gate_decision:string|null;required_denominator:number;status_counts:Record<string,number>;recorded_observation_rows:number;confirmed_replay_count:number;candidate_manifest_hash:string|null}
type Comparison={release_authority:false;left:Summary;right:Summary;semantic_subcase_comparable:boolean;comparison_reason:string;subcase_differences:{obligation:string;subcase:string;left_status:string;right_status:string;left_evidence_state:string;right_evidence_state:string}[];limitation:string}
const label=(value:string)=>value.replaceAll('_',' ').toLowerCase()
const short=(value:string|null)=>value?`${value.slice(0,12)}…`:'unavailable'

/** Advisory projections only; this component never computes a gate verdict. */
export function VersionEvidenceReview({changeId,runId}:{changeId:string;runId:string}){
 const [applicability,setApplicability]=useState<Applicability|null>(null)
 const [plan,setPlan]=useState<ReviewPlan|null>(null)
 const [other,setOther]=useState('')
 const [comparison,setComparison]=useState<Comparison|null>(null)
 const [error,setError]=useState('')
 const [compareError,setCompareError]=useState('')
 useEffect(()=>{let active=true;setApplicability(null);setPlan(null);setComparison(null);setOther('');setError('')
  Promise.all([api<Applicability>(`/changes/${encodeURIComponent(changeId)}/evidence-applicability`),api<ReviewPlan>(`/runs/${encodeURIComponent(runId)}/review-plan`)]).then(([a,p])=>{
   if(a.release_authority!==false||p.release_authority!==false||!Array.isArray(a.runs)||!Array.isArray(p.items))throw new Error('Invalid advisory response')
   if(active){setApplicability(a);setPlan(p)}
  }).catch(e=>{if(active)setError(String(e))});return()=>{active=false}
 },[changeId,runId])
 async function compare(){setCompareError('');setComparison(null);if(!other)return
  try{const data=await api<Comparison>(`/runs/${encodeURIComponent(runId)}/compare/${encodeURIComponent(other)}`)
   if(data.release_authority!==false||!Array.isArray(data.subcase_differences))throw new Error('Invalid comparison response')
   setComparison(data)
  }catch(e){setCompareError(String(e))}
 }
 const current=applicability?.runs.find(row=>row.run_id===runId)
 const alternatives=applicability?.runs.filter(row=>row.run_id!==runId)||[]
 return <section className="v5-evidence" aria-label="Version-specific evidence review">
  <h3>Evidence dependency and freshness</h3>
  {error&&<p role="alert">Version review unavailable: {error}</p>}
  {!applicability&&!error&&<p className="muted">Loading exact revision and run bindings…</p>}
  {applicability&&<><p className="muted">Current revision {applicability.current_revision} · approved contract {short(applicability.current_contract_hash)}. {applicability.limitation}</p>
   {current&&<p className="v5-applicability"><b>Selected run: {label(current.state)}</b><span>{current.reason}</span><small>Run revision {current.run_revision} · contract {short(current.contract_hash)} · build {short(current.candidate_manifest_hash)} · scope {current.scope_id}</small></p>}
   {alternatives.length>0&&<div className="v5-compare-control"><label>Compare selected run with<select value={other} onChange={e=>{setOther(e.target.value);setComparison(null);setCompareError('')}}><option value="">Select a stored run</option>{alternatives.map(row=><option key={row.run_id} value={row.run_id}>Revision {row.run_revision} · {row.gate_decision||'no verdict'} · {row.run_id.slice(0,8)}</option>)}</select></label><button className="secondary" disabled={!other} onClick={()=>void compare()}>Compare recorded evidence</button></div>}
   {alternatives.length===0&&<p className="muted">No other stored run for this change. Revise and verify to compare version-specific evidence.</p>}
  </>}
  {compareError&&<p role="alert">Comparison unavailable: {compareError}</p>}
  {comparison&&<section aria-label="Stored release evidence comparison"><p><b>{comparison.semantic_subcase_comparable?'Exact-contract subcases comparable':'Subcase meanings cannot be equated'}</b> · {comparison.comparison_reason}</p>
   <div className="v5-comparison"><SummaryView item={comparison.left}/><SummaryView item={comparison.right}/></div>
   {comparison.semantic_subcase_comparable&&<details><summary>{comparison.subcase_differences.length} recorded subcase differences</summary>{comparison.subcase_differences.length?<ul>{comparison.subcase_differences.map(row=><li key={`${row.obligation}:${row.subcase}`}>{label(row.obligation)} / {label(row.subcase)}: {label(row.left_status)} → {label(row.right_status)}; observations {label(row.left_evidence_state)} → {label(row.right_evidence_state)}</li>)}</ul>:<p>No status or observation-completeness differences were recorded for the same contract and scope.</p>}</details>}
   <p className="muted">{comparison.limitation}</p></section>}
  <h3>Assurance review plan</h3>
  {plan&&<><p className="muted">Advisory checklist for this retained run. Gate decision: {plan.gate_decision||'not available'}. {plan.limitation}</p>
   {plan.items.length?<ol className="v5-plan">{plan.items.map((item,index)=><li key={`${item.kind}:${item.obligation}:${item.subcase}:${index}`}><b>{label(item.kind)}{item.obligation?` · ${label(item.obligation)}`:''}{item.subcase?` / ${label(item.subcase)}`:''}</b><p>{item.reason}</p><small>Expected: {item.expected_evidence}</small><small>Recorded: {item.recorded_evidence.filter(Boolean).join(', ')||'none'}</small><small>Review action: {item.supported_action}</small><small>Prerequisites: {item.prerequisites.join('; ')}</small></li>)}</ol>:<p className="muted">No review actions are generated from the retained gate and coverage record.</p>}</>}
 </section>
}

function SummaryView({item}:{item:Summary}){return <div><b>Revision {item.revision} · {item.gate_decision||'no verdict'}</b><small>Contract {short(item.contract_hash)} · scope {item.scope_id}</small><small>Required subcases: {item.required_denominator} · satisfied {item.status_counts.SATISFIED||0} · violated {item.status_counts.VIOLATED||0} · unresolved {item.status_counts.UNRESOLVED||0} · not evaluated {item.status_counts.NOT_EVALUATED||0}</small><small>Linked observations: {item.recorded_observation_rows} · confirmed finding fingerprints: {item.confirmed_replay_count}</small><small>Candidate build: {short(item.candidate_manifest_hash)}</small></div>}
