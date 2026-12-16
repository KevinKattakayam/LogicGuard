import {useEffect,useState} from 'react'
import {api} from './api'
import {TraceabilityView} from './v4_traceability'
import {TrustGraphView} from './v10_trust_graph'
import {EvidenceInspector} from './v10_inspector'
import {VersionEvidenceReview} from './v5_evidence'

type Impact={schema_version:number;kind:string;change_id:string;revision:number;
 differences:{field:string;old:number|string[];new:number|string[];direction:string;obligations:string[];relationship:string}[];
 protected_rules:string[];approval_state:string;approved_contract_hash:string|null;
 analysis_mode:string|null;limitation:string}
type CoverageRow={source:string;obligation:string;subcase:string;status:string;reason:string;trace_ids:string[];finding_fingerprints:string[]}
type Gap={code:string;obligation:string|null;subcase?:string;explanation:string;next_step:string;
 expected_evidence?:string;recorded_evidence?:string[];revision?:number;approval_status?:string}
type Review={schema_version:number;kind:'UNSIGNED_REVIEW_SUMMARY';release_authority:false;run_id:string;
 change_id:string;revision:number;business_change:string;old_policy_version:string;new_policy_version:string;
 approval_state:string;approved_contract_hash:string|null;approval_binding_matches:boolean;
 scope_id:string;candidate_manifest_hash:string|null;lifecycle:string;gate_decision:string|null;
 gate_reason_codes:string[];coverage:CoverageRow[];gaps:Gap[];
 confirmed_findings:{obligation_id:string;fingerprint:string;reproduction_status:string}[];
 has_signed_attestation:boolean;has_evidence_bundle:boolean;limitation:string}

const label=(value:string)=>value.replaceAll('_',' ').toLowerCase()
const money=(value:number)=>`₹${(value/100).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})}`

export function PolicyImpactExplorer({changeId}:{changeId:string}){
 const [impact,setImpact]=useState<Impact|null>(null)
 const [error,setError]=useState('')
 useEffect(()=>{let active=true;setImpact(null);setError('');api<Impact>(`/changes/${encodeURIComponent(changeId)}/impact`)
  .then(value=>{if(active)setImpact(value)}).catch(e=>{if(active)setError(String(e))});return()=>{active=false}},[changeId])
 return <section className="v3-impact" aria-label="Business policy impact">
  <h3>Business policy impact</h3>
  {error&&<p role="alert">Impact review unavailable: {error}</p>}
  {!impact&&!error&&<p className="muted">Loading supported contract links…</p>}
  {impact&&<><p className="muted">Links below come from the supported refund contract grammar. Approval status: <b>{label(impact.approval_state)}</b>. {impact.approved_contract_hash?'This revision has a recorded contract identity.':'Interpretations remain proposed until human approval.'}</p>
   <div className="v3-impact-grid">{impact.differences.map(item=><div key={item.field} className="v3-impact-item">
    <b>{label(item.field)}</b><span className="badge">{item.direction}</span>
    <small>{typeof item.old==='number'?money(item.old):item.old.join(', ')} → {typeof item.new==='number'?money(item.new):item.new.join(', ')}</small>
    <small>Related obligations: {item.obligations.length?item.obligations.map(label).join(', '):'unknown'}</small>
   </div>)}</div>
   <p className="muted">Preserved protections: {impact.protected_rules.map(label).join(', ')||'none recorded'}. {impact.limitation}</p>
  </>}
 </section>
}

export function ReleaseReview({runId}:{runId:string}){
 const [review,setReview]=useState<Review|null>(null)
 const [dossier,setDossier]=useState<{kind:string;run_revision:number;current_revision:number;semantic_reviews:{id:string;stance:string;principal:string}[];unresolved_human_feedback:string[];gate_decision:string|null;release_authority:false;evidence_applicability:{state:string;reason:string}|null;clarification_to_contract_binding:string}|null>(null)
 const [error,setError]=useState('')
 useEffect(()=>{let active=true;setReview(null);setError('');api<Review>(`/runs/${encodeURIComponent(runId)}/review`)
  .then(value=>{if(typeof value.change_id!=='string'||!Array.isArray(value.coverage)||!Array.isArray(value.gaps)||!Array.isArray(value.gate_reason_codes)||!Array.isArray(value.confirmed_findings))throw new Error('Incomplete review response');if(active)setReview(value)}).catch(e=>{if(active)setError(String(e))});api<typeof dossier>(`/runs/${encodeURIComponent(runId)}/dossier`).then(value=>{if(value?.kind!=='UNSIGNED_POLICY_ASSURANCE_DOSSIER'||!Array.isArray(value.semantic_reviews)||!Array.isArray(value.unresolved_human_feedback)||typeof value.clarification_to_contract_binding!=='string')throw new Error('Incomplete dossier response');if(active)setDossier(value)}).catch(()=>{if(active)setDossier(null)});return()=>{active=false}},[runId])
 const counts=(review?.coverage||[]).reduce((result,row)=>{result[row.status]=(result[row.status]||0)+1;return result},{} as Record<string,number>)
 return <section className="panel v3-review" aria-label="Unified release review">
  <div className="panel-title"><div><span className="eyebrow">Business change → contract → evidence</span><h2>Release readiness passport</h2></div><span className="research-mode">Unsigned review summary</span></div>
  {error&&<p role="alert">Review unavailable: {error}</p>}
  {!review&&!error&&<p className="muted">Loading retained run and contract records…</p>}
  {review&&<>
   <p><b>{review.business_change}</b> · revision {review.revision} · {review.old_policy_version} → {review.new_policy_version}</p>
   <div className="v3-review-lead"><div><span className={'badge '+(review.gate_decision||'').toLowerCase()}>{review.gate_decision||review.lifecycle}</span><p>{review.gate_reason_codes.map(label).join(' · ')||'No completed gate report'}</p></div><div><b>{review.scope_id}</b><p>{!review.gate_decision?'Contract binding awaits a completed gate report.':review.approval_binding_matches?'Approved contract matches this run.':'Approval binding missing or does not match this run.'}</p></div></div>
   <p className="muted">This view copies the server gate decision. {review.limitation}</p>
   <div className="v3-review-counts" aria-label="Bounded coverage counts"><span>{counts.SATISFIED||0} satisfied rows</span><span>{counts.VIOLATED||0} confirmed finding rows</span><span>{counts.INAPPLICABLE||0} inapplicable rows</span><span>{review.coverage.length-(counts.SATISFIED||0)-(counts.VIOLATED||0)-(counts.INAPPLICABLE||0)} incomplete or unevaluated rows</span></div>
   <h3>Assurance traceability map</h3><TraceabilityView runId={runId}/><TrustGraphView runId={runId}/>
   <VersionEvidenceReview changeId={review.change_id} runId={runId}/>
   <h3>Evidence gaps and next review steps</h3>{review.gaps.length?<div className="v3-gaps">{review.gaps.map((gap,index)=><div key={`${gap.code}:${gap.obligation}:${index}`}><b>{label(gap.code)}{gap.obligation?` · ${label(gap.obligation)}`:''}{gap.subcase?` / ${label(gap.subcase)}`:''}</b><p>{gap.explanation}</p>{gap.expected_evidence&&<small>Expected: {gap.expected_evidence}</small>}{gap.recorded_evidence&&<small>Recorded: {gap.recorded_evidence.join(', ')||'none'} · revision {gap.revision} · approval {gap.approval_status}</small>}<small>Next: {gap.next_step}</small></div>)}</div>:<p className="muted">{review.gate_decision==='BLOCK'?'The confirmed violation determines BLOCK. Other unevaluated rows remain visible above, but are not HOLD tasks.':'No required evidence gaps are recorded in this bounded review.'}</p>}
   <p className="muted">Evidence bundle: {review.has_evidence_bundle?'available':'unavailable'} · Signed attestation: {review.has_signed_attestation?'available':'unavailable'} · Confirmed finding fingerprints: {review.confirmed_findings.length}, grouped into {review.coverage.filter(row=>row.source==='FINDING').length} coverage rows. Inspect original observations in Findings &amp; Diagnosis or download the signed artifact below.</p>
   <a className="secondary link-button" download href={`/api/runs/${encodeURIComponent(runId)}/review/export`}>Download unsigned review JSON</a>
   <div className="subpanel" role="region" aria-label="Policy assurance dossier"><h3>Policy assurance dossier</h3><p className="muted">Unsigned advisory projection. The gate verdict above comes from the retained run; feedback does not change it.</p>{dossier?<><p>Run revision {dossier.run_revision} · current revision {dossier.current_revision} · {dossier.semantic_reviews.length} recorded review response(s) · {dossier.unresolved_human_feedback.length} disagreement or uncertain response(s).</p><p>Evidence applicability: {dossier.evidence_applicability?.state.replaceAll("_"," ").toLowerCase()||"unknown"}. {dossier.evidence_applicability?.reason||"No retained applicability record."}</p><p className="muted">Clarification feedback to approved contract: {dossier.clarification_to_contract_binding.replaceAll("_"," ").toLowerCase()}. Inspect the exported record before drawing a lineage conclusion.</p><a className="secondary link-button" download href={`/api/runs/${encodeURIComponent(runId)}/dossier/export`}>Download unsigned dossier JSON</a></>:<p className="muted">Dossier unavailable or still loading. The release review above remains available.</p>}</div>
   <EvidenceInspector/>
  </>}
 </section>
}
