import {useState} from 'react'
import {api} from './api'
import {ClarificationPanel} from './mcap'

export type Capability={id:string;title:string;phase:string;access:'AUTHORITATIVE_RUN'|'BOUNDED_LOCAL_EXPERIMENT'|'READ_ONLY_REPORT'|'LOCAL_CLI'|'HISTORICAL_RESULT';summary:string;finding:string;limitation:string;document:string;release_authority:boolean}
export type CapabilityCatalog={schema_version:number;authoritative:Capability[];experimental:Capability[];historical:Capability[];unsupported:string[];experimental_evidence_release_eligible:false;imported_evidence_release_eligible:false}
export type ExternalCase={case_id:string;title:string;status:string;release_authority:false;origin:string;execution:{history_records:number;agreeing_replay_pairs:number;manifested_execution_json_files:number;validation_errors:number};semantic_observation:{history:string;revision:string;aggregate_sequence_observed:number[];aggregate_sequence_expected:number[];finding_records:number;distinct_scenario_findings:number;classification:string};controls:{history:string;result:string}[];limitations:string[];local_digest_checks:Record<string,boolean>;local_digest_note:string}
type WorldObservation={accepted:boolean;reason:string;records:{status:string;refund_id:string}[];ledger:unknown[]}
type WorldProperty={status:string;source_clause:string;violations:string[]}
export type FourWorldExamples={schema_version:number;release_authority:false;origin:string;source_artifact:string;source_sha256:string;limitation:string;cases:{case_id:string;configuration:string;findings:string[];coverage:Record<string,boolean>;operations:{kind:string;operation_id:string;amount_minor:number|null}[];worlds:Record<string,{final_observation:WorldObservation;property:WorldProperty}>}[]}
type SelectorResult={positive_seed_runs:number;positive_finding_recognized:number;control_seed_runs:number;control_change_recognized:number;histories:number;candidate_operations:number;reference_operations:number}
type OracleResult={true_positives:number;false_negatives:number;positive_unresolved:number;true_negatives:number;false_positives:number;negative_unresolved:number}
export type MatchedResearch={schema_version:number;release_authority:false;origin:string;protocol_sha256:string;primary_sha256:string;comparison_sha256:string;supplement_sha256:string;target_fault_rows:number;correct_target_rows:number;selection:Record<string,Record<string,SelectorResult>>;oracles:Record<string,OracleResult>;response_ablation:{all_final_states_equal_without_response:boolean;old_final_response:{accepted:boolean;reason:string};updated_final_response:{accepted:boolean;reason:string};property_v2_updated_target:{status:string};strict_v3:{status:string;violations:string[]};idempotent_alternative_v3:{status:string};fresh_replay_confirmed:boolean};specification_mutation_budget_3:Record<string,{seed_runs:number;distinguished:number;unresolved_within_budget:number;reference_operations:number;information_condition:string[]}>;limitations:string[]}

type MembershipStep={kind:string;day:number;decision:string;reason:string;status:string|null;plan:string|null;paid_through_day:number|null;active_policy:string;creation_policy:string|null;governing_policy:string|null;eligible:boolean|null}
type MembershipComparison={schema_version:number;scope:string;release_authority:false;candidate_executed:false;previous_policy:{version:string;grace_days:number};proposed_policy:{version:string;grace_days:number};previous_policy_identity:string;proposed_policy_identity:string;case_count:number;reference_operation_count:number;cases:{case_id:string;interpretation:string;operations:{kind:string;day:number}[];previous:{steps:MembershipStep[];final:MembershipStep};proposed:{steps:MembershipStep[];final:MembershipStep};classification:'CHANGED'|'PRESERVED'}[];limitations:string[]}

export function SubscriptionComparison(){
 const [oldGrace,setOldGrace]=useState('7'),[newGrace,setNewGrace]=useState('2')
 const [rule,setRule]=useState<'ACTIVE_POLICY'|'CREATION_POLICY'>('ACTIVE_POLICY')
 const [result,setResult]=useState<MembershipComparison|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 async function compare(event:React.FormEvent){
  event.preventDefault();setError('')
  if(![oldGrace,newGrace].every(x=>/^\d+$/.test(x)&&Number(x)<=30)){setError('Grace days must be whole numbers from 0 through 30.');return}
  setBusy(true)
  try{const query=new URLSearchParams({previous_grace_days:oldGrace,proposed_grace_days:newGrace,existing_rule:rule});setResult(await api<MembershipComparison>('/platform/research-cases/subscription?'+query))}
  catch(cause){setError(String(cause));setResult(null)}finally{setBusy(false)}
 }
 return <section className="panel subscription-comparison" aria-label="Experimental subscription policy comparison">
  <div className="panel-title"><div><span className="eyebrow">Second synthetic domain · reference only</span><h2>Subscription policy comparison</h2></div><span className="research-mode">No release authority</span></div>
  <p>Compare membership grace periods on seven fixed, bounded histories. PLUS can retain premium access during grace; BASIC cannot. These are author-derived reference expectations, never observed candidate behavior or a release decision.</p>
  <form className="subscription-controls" onSubmit={compare}>
   <label>Previous grace days<input inputMode="numeric" value={oldGrace} onChange={e=>setOldGrace(e.target.value)}/></label>
   <label>Proposed grace days<input inputMode="numeric" value={newGrace} onChange={e=>setNewGrace(e.target.value)}/></label>
   <label>Existing subscription interpretation<select value={rule} onChange={e=>setRule(e.target.value as typeof rule)}><option value="ACTIVE_POLICY">Active policy</option><option value="CREATION_POLICY">Creation policy</option></select></label>
   <button type="submit" disabled={busy}>{busy?'Comparing…':'Compare reference outcomes'}</button>
  </form>
  {error&&<p role="alert">{error}</p>}
  {!result&&!error&&<p className="muted">Choose supported values, then compare. No subscription contract is approved or candidate executed.</p>}
  {result&&<><p role="status">{result.case_count} synthetic histories · {result.reference_operation_count} reference operations. Previous grace: {result.previous_policy.grace_days} days; proposed: {result.proposed_policy.grace_days} days.</p>
   <p className="muted v5-scroll-hint">Scroll the table horizontally to compare all outcomes on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Subscription reference outcomes" tabIndex={0}><table><thead><tr><th>Executed history and interpretation</th><th>Previous policy</th><th>Proposed policy</th><th>Outcome</th></tr></thead><tbody>{result.cases.map(row=><tr key={row.case_id}><th scope="row">{row.operations.map(op=>`${op.kind} day ${op.day}`).join(' → ')}<br/><small>{row.interpretation.replaceAll('_',' ').toLowerCase()}</small></th><td>{row.previous.final.decision} · {row.previous.final.reason}</td><td>{row.proposed.final.decision} · {row.proposed.final.reason}</td><td>{row.classification.toLowerCase()}</td></tr>)}</tbody></table></div>
   <details><summary>Operation histories, observations and policy identities</summary>{result.cases.map(row=><details key={row.case_id}><summary>{row.case_id.replaceAll('_',' ')} · {row.interpretation}</summary><pre className="raw">{JSON.stringify({operations:row.operations,previous:row.previous.steps,proposed:row.proposed.steps},null,2)}</pre></details>)}<p className="mono wrap">Previous identity: {result.previous_policy_identity}<br/>Proposed identity: {result.proposed_policy_identity}</p></details>
   <ul className="research-limitations">{result.limitations.map(x=><li key={x}>{x}</li>)}</ul>
  </>}
 </section>
}

function MatchedStudy({study}:{study:MatchedResearch}){
 const [budget,setBudget]=useState('3')
 return <section className="panel matched-study" aria-label="Matched synthetic comparison">
  <div className="panel-title"><div><span className="eyebrow">Oracle integrity inspector · unsigned research</span><h2>Selection and semantic evidence</h2></div><span className="research-mode">No release authority</span></div>
  <p>{study.origin}. Selection and semantic-oracle results use separate experiments. Repeated seeds are runs, not independent defects.</p>
  <label>History budget<select value={budget} onChange={event=>setBudget(event.target.value)}><option value="1">1 history</option><option value="3">3 histories</option><option value="6">6 histories</option></select></label>
  <h3>Experiment A · history selection, common evaluator</h3>
  <div className="table-scroll"><table><thead><tr><th>Selector</th><th>Target-fault finding</th><th>Authorized-change control</th><th>Histories</th><th>Candidate operations</th></tr></thead><tbody>{Object.entries(study.selection).map(([name,budgets])=>{const row=budgets[budget];const unit=name==='seeded_random'||name==='hypothesis_stateful_pool'?'seed-runs':'case runs';return <tr key={name}><th scope="row">{name.replaceAll('_',' ')}</th><td>{row.positive_finding_recognized}/{row.positive_seed_runs} {unit}</td><td>{row.control_change_recognized}/{row.control_seed_runs} {unit}</td><td>{row.histories}</td><td>{row.candidate_operations}</td></tr>})}</tbody></table></div>
  <p className="muted">The Hypothesis state machine schedules the same finite typed-history pool; it does not generate new business histories. Only seeded random and Hypothesis repeat cases across seeds. Denominators differ, so raw totals alone do not rank the selectors.</p>
  <h3>Experiment B · identical histories, different semantic checks</h3>
  <div className="table-scroll"><table><thead><tr><th>Semantic check</th><th>Detected target faults</th><th>Correct targets accepted</th><th>False positives</th><th>False negatives</th><th>Unresolved</th></tr></thead><tbody>{Object.entries(study.oracles).map(([name,row])=><tr key={name}><th scope="row">{name.replaceAll('_',' ')}</th><td>{row.true_positives}/{study.target_fault_rows}</td><td>{row.true_negatives}/{study.correct_target_rows}</td><td>{row.false_positives}</td><td>{row.false_negatives}</td><td>{row.negative_unresolved+row.positive_unresolved}</td></tr>)}</tbody></table></div>
  <p className="muted">The audited method leaves incomplete or conflicting evidence unresolved. Its zero false positives on these authored cases does not mean all correct controls were accepted.</p>
  <details><summary>Operation-response and specification controls</summary><p>State-only final observations agree across four worlds: {study.response_ablation.all_final_states_equal_without_response?'yes':'no'}. The final response changed from {study.response_ablation.old_final_response.reason} to {study.response_ablation.updated_final_response.reason}. Property v2: {study.response_ablation.property_v2_updated_target.status}; strict response v3: {study.response_ablation.strict_v3.status}; explicit idempotent-success alternative: {study.response_ablation.idempotent_alternative_v3.status}. This is an authored semantic alternative, not proof of merchant intent.</p><p>Specification-mutation discrimination at budget 3 is retained separately. Mutation-assisted selection sees the mutated clause and has more information than the equal-information selectors.</p><div className="table-scroll"><table><thead><tr><th>Method</th><th>Distinguished</th><th>Not distinguished within budget</th></tr></thead><tbody>{Object.entries(study.specification_mutation_budget_3).map(([name,row])=><tr key={name}><th scope="row">{name.replaceAll('_',' ')}</th><td>{row.distinguished}/{row.seed_runs}</td><td>{row.unresolved_within_budget}</td></tr>)}</tbody></table></div></details>
  <details><summary>Evidence provenance and limitations</summary><p>Protocol SHA-256: <code>{study.protocol_sha256}</code>. Primary: <code>{study.primary_sha256}</code>. Comparison: <code>{study.comparison_sha256}</code>. Supplement: <code>{study.supplement_sha256}</code>.</p><ul className="research-limitations">{study.limitations.map(x=><li key={x}>{x}</li>)}</ul><p>These local digests identify content; they do not authenticate execution.</p></details>
 </section>
}

function FourWorldStudy({study}:{study:FourWorldExamples}){
 const [selected,setSelected]=useState(study.cases[0]?.case_id||'')
 const chosen=study.cases.find(c=>c.case_id===selected)||study.cases[0]
 if(!chosen)return null
 const labels:Record<string,string>={previous_reference:'Old · reference',previous_target:'Old · target',updated_reference:'New · reference',updated_target:'New · target'}
 const updatedReference=chosen.worlds.updated_reference
 const updatedTarget=chosen.worlds.updated_target
 const decisionsAgree=updatedReference.final_observation.accepted===updatedTarget.final_observation.accepted&&updatedReference.final_observation.reason===updatedTarget.final_observation.reason
 const sharedPropertyViolation=updatedReference.property.status==='VIOLATED'&&updatedTarget.property.status==='VIOLATED'
 return <section className="panel four-world-case" aria-label="Four-world relational research">
  <div className="panel-title"><div><span className="eyebrow">Policy evolution explorer · retained synthetic research</span><h2>Four-world policy comparison</h2></div><span className="research-mode">No release authority</span></div>
  <p>Each world ran the same typed history on a corresponding fresh fixture. The independent property check can disagree with both reference and target.</p>
  <p className="research-finding">New-policy final decisions {decisionsAgree?'agree':'differ'} between reference and target. {sharedPropertyViolation?'The separately coded property flags both as violations; agreement alone does not establish correct business behavior.':`The property reports ${updatedReference.property.status} for the reference and ${updatedTarget.property.status} for the target.`} This is author-derived synthetic evidence, not a release verdict.</p>
  <label>Observed case<select value={chosen.case_id} onChange={event=>setSelected(event.target.value)}>{study.cases.map(c=><option key={c.case_id} value={c.case_id}>{c.case_id.replaceAll('_',' ')} · {c.findings.join(', ')}</option>)}</select></label>
  <div className="research-operations" aria-label="Typed operation history">{chosen.operations.map((op,i)=><span key={op.operation_id} className={op.kind==='ACTIVATE'?'research-activation':''}>{i+1}. {op.kind}{op.amount_minor!=null?` · ${op.amount_minor} minor`:''}</span>)}</div>
  <div className="table-scroll"><table><thead><tr><th>World</th><th>Final operation</th><th>Final refund state</th><th>Ledger entries</th><th>Independent property</th></tr></thead><tbody>{Object.entries(labels).map(([key,label])=>{const world=chosen.worlds[key];return <tr key={key}><th scope="row">{label}</th><td>{world.final_observation.accepted?'Allowed':'Denied'} · {world.final_observation.reason}</td><td>{world.final_observation.records.map(r=>`${r.refund_id}: ${r.status}`).join(', ')||'—'}</td><td>{world.final_observation.ledger.length}</td><td>{world.property.status}{world.property.violations.length?` · ${world.property.violations.join(', ')}`:''}</td></tr>})}</tbody></table></div>
  <p className="muted">Recorded classification: <b>{chosen.findings.join(', ')}</b>. This property is separately coded but its meaning is author-derived. Ledger counts are shown above; expand raw observations for amounts and provenance.</p>
  <details><summary>Raw final observations and provenance</summary><pre className="raw">{JSON.stringify(chosen.worlds,null,2)}</pre></details>
  <details><summary>Source and limitations</summary><p>{study.origin}. Artifact: <code>{study.source_artifact}</code>; SHA-256: <code>{study.source_sha256}</code>.</p><p>{study.limitation}</p></details>
 </section>
}

function ExternalCaseStudy({study}:{study:ExternalCase}){
 const o=study.semantic_observation
 return <section className="panel external-case" aria-label="Oscar external research case">
  <div className="panel-title"><div><span className="eyebrow">Retrospective external research · unsigned</span><h2>{study.title}</h2></div><span className="research-mode">No release authority</span></div>
  <p>{study.origin}. The raw target was executed by the owner; this page displays a reviewed index of retained evidence.</p>
  <div className="research-scopes"><div><b>Execution</b><span>{study.execution.history_records} history records · {study.execution.agreeing_replay_pairs} agreeing replay pairs · {study.execution.validation_errors} validation errors</span></div><div><b>Independent scenarios</b><span>{o.distinct_scenario_findings} candidate finding · {o.finding_records} repeat observations</span></div></div>
  <h3>Shared-stock conservation at {o.history} on revision {o.revision}</h3>
  <div className="table-scroll"><table><thead><tr><th>State</th><th>Expected allocated</th><th>Observed allocated</th></tr></thead><tbody>{o.aggregate_sequence_expected.map((expected,i)=><tr key={i}><td>{i===0?'After placement':i===1?'After first cancellation':'After second cancellation'}</td><td>{expected}</td><td className={o.aggregate_sequence_observed[i]===expected?'':'semantic-difference'}>{o.aggregate_sequence_observed[i]}</td></tr>)}</tbody></table></div>
  <p className="muted">Author-derived conservation criterion; repeated observations are not independent defects. Control outcomes depend on the revision.</p>
  <details><summary>Control outcomes by revision</summary><ul className="research-limitations">{study.controls.map(control=><li key={control.history}><b>{control.history}</b>: {control.result}</li>)}</ul></details>
  <details><summary>Evidence integrity and limitations</summary><ul className="research-limitations">{Object.entries(study.local_digest_checks).map(([name,ok])=><li key={name}>{name.replaceAll('_',' ')}: {ok?'local digest matched':'unavailable or mismatch'}</li>)}{study.limitations.map(x=><li key={x}>{x}</li>)}</ul><p>{study.local_digest_note}</p></details>
 </section>
}

function Cards({items,onInteraction}:{items:Capability[];onInteraction:()=>void}){
 return <div className="research-grid">{items.map(item=><article className="panel research-card" key={item.id}>
  <div className="research-card-head"><div><span className="eyebrow">Phase {item.phase}</span><h3>{item.title}</h3></div><span className="research-mode">{item.access.replaceAll('_',' ').toLowerCase()}</span></div>
  <p>{item.summary}</p><div className="research-finding"><b>Observed</b><p>{item.finding}</p></div>
  <details><summary>Scope and reproduction</summary><p>{item.limitation}</p><p className="mono wrap">Report in checkout: {item.document}</p>{item.id==='interaction_lab'&&<button className="secondary" onClick={onInteraction}>Open bounded Interaction Lab</button>}</details>
 </article>)}</div>
}

export function ResearchLab({catalog,loading,onInteraction,externalCase,fourWorld,matched}:{catalog:CapabilityCatalog|null;loading:boolean;onInteraction:()=>void;externalCase:ExternalCase|null;fourWorld:FourWorldExamples|null;matched:MatchedResearch|null}){
 return <>
  <div className="heading"><div><span className="eyebrow">Unsigned, inspection-only research</span><h1>Research Lab</h1><p>Author-created synthetic experiments remain separate from approved contracts and signed release decisions.</p></div></div>
  {loading&&<section className="panel" role="status">Loading reviewed research inventory…</section>}
  {!loading&&!catalog&&<section className="panel" role="status">Research inventory unavailable. The authoritative workspace remains available.</section>}
  {catalog&&<>
   <section className="panel research-boundary"><h2>Authority boundary</h2><p>Only approved base and enhanced runs can produce authoritative scoped verdicts. Research records, local CLI results and imported evidence cannot satisfy either release scope.</p><div className="research-scopes">{catalog.authoritative.map(item=><div key={item.id}><b>{item.title}</b><span className="mono">{item.id}</span></div>)}</div></section>
   {matched&&<MatchedStudy study={matched}/>}
   <SubscriptionComparison/>
   <ClarificationPanel path="/platform/research-cases/mcap-subscription" title="Subscription interpretation sensitivity"/>
   {fourWorld&&<FourWorldStudy study={fourWorld}/>}
   {externalCase&&<ExternalCaseStudy study={externalCase}/>}
   <div className="section-heading"><h2>Executable and reviewed experiments</h2><span className="muted">No live model request or arbitrary target execution from this page</span></div>
   <Cards items={catalog.experimental} onInteraction={onInteraction}/>
   <div className="section-heading"><h2>Historical comparisons</h2></div><Cards items={catalog.historical} onInteraction={onInteraction}/>
   <section className="panel"><h2>Unsupported in this platform</h2><ul className="research-limitations">{catalog.unsupported.map(x=><li key={x}>{x}</li>)}</ul></section>
  </>}
 </>
}
