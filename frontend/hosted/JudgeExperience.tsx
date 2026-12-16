import {useEffect,useState} from 'react'
import {api,post} from '../src/api'
import {fromMinor} from '../src/money'

export type JudgeRevision={revision:number;old_limit_minor:number;new_limit_minor:number;pending_rule:'ACTIVE_POLICY'|'CREATION_POLICY';approval:{kind:string;contract_hash:string;revision:number;release_authority:false}|null}
export type JudgeView='Overview'|'Policy Studio'|'Intent Review'|'Contract Review'|'Verification'|'Retained Evidence'|'Research Lab'

type ReferenceCase={case_id:string;previous:{accepted:boolean;decision:string};proposed:{accepted:boolean;decision:string};outcome_changed:boolean}
type ReferenceComparison={release_authority:false;candidate_executed:false;cases:ReferenceCase[]}

export function BusinessImpact({revision,onNavigate}:{revision:JudgeRevision;onNavigate:(view:JudgeView)=>void}){
 const [result,setResult]=useState<ReferenceCase|null>(null)
 const [error,setError]=useState('')
 const [attempt,setAttempt]=useState(0)
 const low=Math.min(revision.old_limit_minor,revision.new_limit_minor)
 const high=Math.max(revision.old_limit_minor,revision.new_limit_minor)
 const amount=low===high?low:Math.max(low+1,Math.ceil((low+high)/2))
 useEffect(()=>{let active=true;setResult(null);setError('')
  post<ReferenceComparison>('/changes/judge/simulate',{revision:revision.revision,amount_minor:amount,pending_rule:revision.pending_rule})
   .then(value=>{if(!active)return;if(value.release_authority!==false||value.candidate_executed!==false)throw new Error('Unexpected reference response');setResult(value.cases.find(row=>row.case_id==='FRESH_ORDER')||null)})
   .catch(cause=>{if(active)setError(cause instanceof Error?cause.message:String(cause))})
  return()=>{active=false}
 },[revision.revision,revision.old_limit_minor,revision.new_limit_minor,revision.pending_rule,amount,attempt])
 return <section className="panel impact-panel" aria-label="Business decision illustration">
  <div className="panel-title"><div><span className="eyebrow">Business consequence · live reference calculation</span><h2>One policy change, a different decision</h2></div><span className="research-mode">No candidate execution</span></div>
  <p>For a synthetic new refund of <strong>{fromMinor(amount)}</strong>, the reference model compares the previous and proposed approval limits. This illustrates the decision boundary; it is not a measured business loss or a release verdict.</p>
  {!result&&!error&&<p role="status" className="muted">Calculating reference outcomes…</p>}
  {error&&<p role="alert">Reference calculation unavailable: {error} <button className="secondary" onClick={()=>setAttempt(value=>value+1)}>Retry calculation</button></p>}
  {result&&<div className="impact-outcomes" role="group" aria-label="Previous and proposed reference decisions">
   <div><span className="small-label">Previous · {fromMinor(revision.old_limit_minor)} limit</span><strong>{result.previous.accepted?'Allowed':'Denied'}</strong><small>{result.previous.decision}</small></div>
   <div><span className="small-label">Proposed · {fromMinor(revision.new_limit_minor)} limit</span><strong>{result.proposed.accepted?'Allowed':'Denied'}</strong><small>{result.proposed.decision}</small></div>
   <p className="impact-conclusion">{result.outcome_changed?'The expected decision changes at this amount.':'The expected decision is preserved at this amount.'} A reviewer must still resolve how pending refunds cross activation.</p>
  </div>}
  <div className="actions"><button className="primary" onClick={()=>onNavigate('Policy Studio')}>Explore the policy boundary</button><button className="secondary" onClick={()=>onNavigate('Intent Review')}>Review the pending-rule ambiguity</button></div>
 </section>
}

const journey:{view:JudgeView;title:string;description:string}[]=[
 {view:'Policy Studio',title:'Compare the business rule',description:'Change bounded synthetic thresholds and inspect actual reference outcomes.'},
 {view:'Intent Review',title:'Clarify what the policy means',description:'See which finite interpretations change an expected decision.'},
 {view:'Contract Review',title:'Inspect the temporary revision',description:'Check exact values and record a guest-scoped synthetic approval.'},
 {view:'Verification',title:'Run synthetic verification',description:'Execute a built-in candidate with the bounded local assurance engine.'},
 {view:'Retained Evidence',title:'Examine prior verification',description:'Separate stored PASS, BLOCK and HOLD from calculations made now.'},
 {view:'Research Lab',title:'Explore four worlds',description:'Compare previous and updated reference and target observations.'},
]
export function JudgeJourney({onNavigate}:{onNavigate:(view:JudgeView)=>void}){
 return <section className="panel journey-panel" aria-label="Recommended judge walkthrough"><div className="panel-title"><div><span className="eyebrow">Five-minute judge path</span><h2>Follow the evidence from question to boundary</h2></div><span className="research-mode">Guided · optional</span></div>
  <ol className="journey-list">{journey.map((item,index)=><li key={item.view}><span className="journey-number">{index+1}</span><div><h3>{item.title}</h3><p>{item.description}</p></div><button className="text-button" onClick={()=>onNavigate(item.view)} aria-label={`Open ${item.view}`}>Open <span aria-hidden="true">→</span></button></li>)}</ol>
 </section>
}

type World={accepted:boolean;reason:string;refund_states:string[];ledger_entries:number;property_status:string;property_violations:string[]}
type FourWorldCase={case_id:string;findings:string[];operations:{kind:string;amount_minor:number|null}[];worlds:Record<string,World>}
type FourWorldProjection={kind:'RETAINED_AUTHOR_CREATED_FOUR_WORLD_PROJECTION';release_authority:false;candidate_executed_now:false;origin:string;source_artifact:string;source_sha256:string;limitation:string;cases:FourWorldCase[]}
const caseLabels:Record<string,string>={refund_expected:'Expected threshold change',refund_reference_output:'Reference and target disagree',refund_shared:'Shared semantic violation',refund_observation:'Observation conflict'}
const worldLabels:{key:string;phase:string;role:string}[]=[
 {key:'previous_reference',phase:'Previous policy',role:'Reference'},
 {key:'previous_target',phase:'Previous policy',role:'Target'},
 {key:'updated_reference',phase:'Updated policy',role:'Reference'},
 {key:'updated_target',phase:'Updated policy',role:'Target'},
]
export function FourWorldExplorer(){
 const [study,setStudy]=useState<FourWorldProjection|null>(null),[selected,setSelected]=useState('refund_expected')
 const [error,setError]=useState(''),[attempt,setAttempt]=useState(0)
 useEffect(()=>{let active=true;api<FourWorldProjection>('/hosted/four-world').then(value=>{if(!active)return;if(value.kind!=='RETAINED_AUTHOR_CREATED_FOUR_WORLD_PROJECTION'||value.release_authority!==false||value.candidate_executed_now!==false)throw new Error('Unexpected research response');setStudy(value)}).catch(cause=>{if(active)setError(String(cause))});return()=>{active=false}},[attempt])
 const chosen=study?.cases.find(row=>row.case_id===selected)||study?.cases[0]
 const updatedReference=chosen?.worlds.updated_reference,updatedTarget=chosen?.worlds.updated_target
 const decisionsAgree=updatedReference&&updatedTarget&&updatedReference.accepted===updatedTarget.accepted&&updatedReference.reason===updatedTarget.reason
 const sharedViolation=updatedReference?.property_status==='VIOLATED'&&updatedTarget?.property_status==='VIOLATED'
 return <section className="panel four-world-explorer" aria-label="Four-world policy comparison">
  <div className="panel-title"><div><span className="eyebrow">Retained author-created research</span><h2>Four-world policy comparison</h2></div><span className="research-mode">No release authority</span></div>
  <p>The same typed synthetic history ran on four fresh fixtures. This retained research fixture changed its refund threshold from ₹10,000 to ₹5,000, independently of the temporary guest draft. Compare the previous and updated reference with their corresponding targets; the separately coded property can flag a shared mistake even when outcomes agree.</p>
  {error&&<p role="alert">Four-world projection unavailable: {error} <button className="secondary" onClick={()=>{setError('');setAttempt(value=>value+1)}}>Retry projection</button></p>}
  {!study&&!error&&<p role="status" className="muted">Loading retained four-world projection…</p>}
  {chosen&&<><label className="case-picker">Retained synthetic case<select value={chosen.case_id} onChange={event=>setSelected(event.target.value)}>{study!.cases.map(row=><option key={row.case_id} value={row.case_id}>{caseLabels[row.case_id]||row.case_id}</option>)}</select></label>
   <div className="operation-sequence" aria-label="Recorded typed operation history">{chosen.operations.map((operation,index)=><span key={`${chosen.case_id}-${index}`}>{index+1}. {operation.kind}{operation.amount_minor!=null?` · ${fromMinor(operation.amount_minor)}`:''}</span>)}</div>
   <div className="world-grid" role="group" aria-label="Four retained world outcomes">{worldLabels.map(label=>{const world=chosen.worlds[label.key];return <article className="world-cell" key={label.key}><div><span className="small-label">{label.phase}</span><h3>{label.role}</h3></div><strong>{world.accepted?'Allowed':'Denied'} · {world.reason}</strong><p>Refund state: {world.refund_states.join(', ')||'none'} · Ledger entries: {world.ledger_entries}</p><span className={'property-state '+(world.property_status==='VIOLATED'?'violated':world.property_status==='SATISFIED'?'satisfied':'unresolved')}>Independent property: {world.property_status.toLowerCase()}</span>{world.property_violations.length>0&&<small>Recorded property: {world.property_violations.join(', ')}</small>}</article>})}</div>
   <p className="world-reading" role="status"><b>{caseLabels[chosen.case_id]||chosen.case_id}:</b> {sharedViolation?'Both updated worlds agree on the decision, but the separately coded property records a violation in both.':decisionsAgree?'Updated reference and target decisions agree. Check the independent property and retained classification before interpreting agreement.':'Updated reference and target decisions differ. The comparison identifies a discrepancy, not its source-code cause.'} Retained classification: {chosen.findings.join(', ').replaceAll('_',' ').toLowerCase()}.</p>
   <details><summary>Source identity and research limits</summary><p>{study!.origin}. Source: <code>{study!.source_artifact}</code>; SHA-256: <code>{study!.source_sha256}</code>.</p><p>{study!.limitation} These are prior author-created observations, not a live hosted verification run or independent semantic signoff.</p></details>
  </>}
 </section>
}

export type RetainedEvidence={kind:string;source_sha256:string;source_availability:string;results:{scenario:string;decision:string;provenance:string;reason?:string;executed_traces?:number;replay_executions?:number}[];limitation:string}
export function EvidenceDetail({evidence}:{evidence:RetainedEvidence}){
 const [selected,setSelected]=useState(evidence.results[0]?.scenario||'')
 const row=evidence.results.find(item=>item.scenario===selected)||evidence.results[0]
 if(!row)return null
 return <div className="evidence-detail"><h3>Inspect a retained outcome</h3><div className="evidence-options" role="group" aria-label="Retained outcome selection">{evidence.results.map(item=><button key={item.scenario} className="secondary" aria-pressed={row.scenario===item.scenario} onClick={()=>setSelected(item.scenario)}>{item.decision} · {item.scenario}</button>)}</div>
  <div className="subpanel" aria-live="polite"><span className={'badge '+row.decision.toLowerCase()}>{row.decision}</span><h4>{row.scenario}</h4><p><b>Recorded in:</b> {row.provenance}.</p>{row.reason&&<p><b>Recorded reason:</b> {row.reason.replaceAll('_',' ').toLowerCase()}.</p>}{row.executed_traces!=null&&<p>{row.executed_traces} stored synthetic traces · {row.replay_executions} replay executions in the retained local bundle.</p>}<p>This particular record is historical. Fresh unsigned guest runs appear in Verification; neither source provides authenticated local release authority.</p></div>
 </div>
}
