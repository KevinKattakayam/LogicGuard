import {useEffect,useState} from 'react'
import {api,post} from '../src/api'

export type GuestRunSummary={run_id:string;revision:number;candidate_id:string;scope_id:string;decision:string;stale:boolean}
type Step={operation:string;amount_minor:number|null;expected:{accepted:boolean;reason:string;active_policy:string};observed:{accepted:boolean;reason:string;active_policy:string}}
type Trace={trace_id:string;obligation:string;status:string;steps:Step[];replay:string|null}
type Finding={trace_id:string;operation_index:number;classification:string;affected_fields:string[];expected:{accepted:boolean;reason:string};observed:{accepted:boolean;reason:string};fingerprint:string;replay_status:string|null}
type Coverage={obligation:string;subcase:string;status:string;reason:string}
export type GuestRun={kind:string;run_id:string;session_tag:string;revision:number;contract_hash:string;candidate_id:string;scope_id:string;trace_budget:number;operation_budget:number;decision:string;reason_codes:string[];planned_traces:number;executed_traces:number;replay_executions:number;coverage:{satisfied:Coverage[];unresolved:Coverage[];inapplicable:Coverage[]};findings:Finding[];traces:Trace[];manual_replays:{trace_id:string;status:string;same_observations:boolean;fresh_executions:number}[];interaction:{decision:string;executed_traces:number;replay_executions:number;entries:{obligation:string;status:string;reason:string;replay:string|null;diagnosis:{supported:string[];unresolved:string[]}|null}[]}|null;stale:boolean;release_authority:false;signed:false;limitation:string}
type Graph={kind:string;run_id:string;revision:number;current_revision:number;stale:boolean;nodes:{id:string;kind:string;label:string}[];edges:{from:string;to:string;relationship:string}[];limitation:string}

const candidates=[
 {id:'correct',label:'Correct built-in refund service',purpose:'Expected to satisfy the bounded contract.'},
 {id:'stale_pending',label:'Stale pending-policy variant',purpose:'An authored fault that can expose an approval discrepancy.'},
 {id:'revoke_approval',label:'Revoked-approval variant',purpose:'An authored fault affecting an earlier approval after activation.'},
] as const

export function VerificationWorkspace({revision,approved,runs,onRefresh,onNavigate}:{revision:number;approved:boolean;runs:GuestRunSummary[];onRefresh:()=>Promise<void>;onNavigate:()=>void}){
 const [candidate,setCandidate]=useState<(typeof candidates)[number]['id']>('correct')
 const [scope,setScope]=useState<'BASE_TRANSITION_V1'|'ENHANCED_INTERACTION_V2'>('BASE_TRANSITION_V1')
 const [budget,setBudget]=useState(20),[selected,setSelected]=useState('')
 const [result,setResult]=useState<GuestRun|null>(null),[graph,setGraph]=useState<Graph|null>(null)
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const [traceId,setTraceId]=useState('')
 const [nodeId,setNodeId]=useState('')
 useEffect(()=>{if(!selected){setResult(null);setGraph(null);return}let active=true;setResult(null);setGraph(null);setError('');Promise.all([
  api<GuestRun>(`/hosted/runs/${selected}`),api<Graph>(`/hosted/runs/${selected}/trust-graph`)
 ]).then(([run,trust])=>{if(active){setResult(run);setGraph(trust);setTraceId(run.traces[0]?.trace_id||'');setNodeId(trust.nodes[0]?.id||'')}}).catch(cause=>{if(active)setError(String(cause))});return()=>{active=false}},[selected,revision])
 async function run(){if(busy)return;setBusy(true);setError('');setNotice('');try{
  const next=await post<GuestRun>('/hosted/runs',{revision,candidate_id:candidate,scope_id:scope,trace_budget:budget})
  await onRefresh();setSelected(next.run_id);setNotice('Fresh bounded synthetic run completed. This unsigned guest result is not a release decision.')
 }catch(cause){setError(cause instanceof Error?cause.message:String(cause))}finally{setBusy(false)}}
 async function cancel(){try{const response=await post<{cancelled:boolean}>('/hosted/runs/cancel',{});setNotice(response.cancelled?'Cancellation requested; the engine will stop at the next bounded operation.':'No active run remains.')}catch(cause){setError(String(cause))}}
 async function replay(){if(!result||!trace||busy)return;setBusy(true);setError('');setNotice('');try{
  const response=await post<{status:string}>(`/hosted/runs/${result.run_id}/replay`,{trace_id:trace.trace_id})
  setResult(await api<GuestRun>(`/hosted/runs/${result.run_id}`))
  setNotice(`Fresh synthetic trace replay: ${response.status.toLowerCase().replaceAll('_',' ')}. No release authority was created.`)
 }catch(cause){setError(cause instanceof Error?cause.message:String(cause))}finally{setBusy(false)}}
 async function downloadReport(){if(!result||busy)return;setBusy(true);setError('');try{
  const response=await fetch(`/api/hosted/runs/${encodeURIComponent(result.run_id)}/report`,{credentials:'same-origin'})
  if(response.status===401)window.dispatchEvent(new Event('logicguard:session-ended'))
  if(!response.ok){let detail='Evidence download unavailable';try{const body=await response.json();if(typeof body.detail==='string')detail=body.detail}catch{/* non-JSON response */}throw new Error(detail)}
  const objectUrl=URL.createObjectURL(await response.blob())
  const link=document.createElement('a');link.href=objectUrl;link.download=`logicguard-guest-${result.run_id}.json`;document.body.append(link);link.click();link.remove()
  window.setTimeout(()=>URL.revokeObjectURL(objectUrl),1000)
  setNotice('Unsigned synthetic evidence downloaded for this guest run.')
 }catch(cause){setError(cause instanceof Error?cause.message:String(cause))}finally{setBusy(false)}}
 const trace=result?.traces.find(item=>item.trace_id===traceId)||result?.traces[0]
 return <>
  <section className="panel" aria-label="Synthetic verification configuration"><div className="panel-title"><div><span className="eyebrow">Fresh hosted synthetic execution</span><h2>Run the bounded assurance engine</h2></div><span className="research-mode">Unsigned guest evidence</span></div>
   <p>Choose an author-controlled candidate, scope and trace budget. The existing reference model, SQLite candidate, planner, replay and selected bounded gate calculate a new result for this exact guest contract revision. No uploads, external targets, shell commands or private credentials are accepted.</p>
   {!approved&&<div className="alert" role="status">Revision {revision} has no guest approval. <button className="secondary" onClick={onNavigate}>Review and approve the synthetic contract</button></div>}
   <div className="v4-controls"><label>Built-in candidate<select value={candidate} onChange={event=>setCandidate(event.target.value as typeof candidate)} disabled={busy}>{candidates.map(item=><option value={item.id} key={item.id}>{item.label}</option>)}</select></label>
    <label>Assurance scope<select value={scope} onChange={event=>setScope(event.target.value as typeof scope)} disabled={busy}><option value="BASE_TRANSITION_V1">Base transition · V1</option><option value="ENHANCED_INTERACTION_V2">Enhanced interactions · V2</option></select></label>
    <label>Trace budget<select value={budget} onChange={event=>setBudget(Number(event.target.value))} disabled={busy}><option value={20}>Full bounded suite · up to 20 traces</option><option value={3}>Three traces · may HOLD for incomplete coverage</option><option value={0}>Zero traces · evidence gap HOLD</option></select></label></div>
   <p className="muted">{candidates.find(item=>item.id===candidate)?.purpose} Selected scope: <code>{scope}</code>. One run at a time globally; at most 12 runs per temporary session; 25-second execution deadline.</p>
   <div className="actions"><button className="primary" onClick={()=>void run()} disabled={!approved||busy}>{busy?'Running synthetic traces…':'Run fresh verification'}</button>{busy&&<button className="secondary" onClick={()=>void cancel()}>Cancel run</button>}</div>
   {error&&<p className="alert error" role="alert">{error} <button className="secondary" onClick={()=>setError('')}>Dismiss</button></p>}{notice&&<p className="alert success" role="status">{notice}</p>}
  </section>
  <section className="panel" aria-label="Guest run history"><div className="panel-title"><h2>Session run history</h2><span className="research-mode">{runs.length} of 12</span></div>
   {runs.length===0?<p className="muted">No hosted verification has run in this browser session. Approve the current synthetic contract, then run a built-in candidate.</p>:<><p className="muted v5-scroll-hint">Scroll horizontally to inspect all run identities and actions on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Session runs" tabIndex={0}><table><thead><tr><th>Run</th><th>Revision</th><th>Candidate</th><th>Scope</th><th>Result</th><th>Action</th></tr></thead><tbody>{runs.map(item=><tr key={item.run_id}><th scope="row"><code>{item.run_id}</code></th><td>{item.revision}{item.stale?' · historical':''}</td><td>{item.candidate_id}</td><td><code>{item.scope_id}</code></td><td><span className={'badge '+item.decision.toLowerCase()}>{item.decision}</span></td><td><button className="secondary" aria-pressed={selected===item.run_id} onClick={()=>setSelected(item.run_id)}>Inspect</button></td></tr>)}</tbody></table></div></>}
  </section>
  {selected&&!result&&!error&&<section className="panel" role="status">Loading run evidence…</section>}
  {result&&<><section className="panel" aria-label="Fresh run decision"><div className="panel-title"><div><span className="eyebrow">Fresh hosted synthetic evidence · unsigned</span><h2><span className={'badge '+result.decision.toLowerCase()}>{result.decision}</span> · {result.candidate_id}</h2></div><span className="research-mode">{result.stale?'Historical revision':'Current revision'}</span></div>
    <p>Run <code>{result.run_id}</code> · revision {result.revision} · <code>{result.scope_id}</code> · {result.executed_traces}/{result.planned_traces} traces executed · {result.replay_executions} replay executions.</p>
    <p>Reason: {result.reason_codes.join(', ').replaceAll('_',' ').toLowerCase()}. Coverage: {result.coverage.satisfied.length} satisfied, {result.coverage.unresolved.length} unresolved, {result.coverage.inapplicable.length} inapplicable.</p>
    {result.interaction&&<p>Enhanced interaction evidence: {result.interaction.decision} · {result.interaction.executed_traces} traces · {result.interaction.replay_executions} replays. Inspect each compound obligation below.</p>}
    {result.stale&&<p className="alert" role="note">This result belongs to an earlier contract revision. It cannot approve or verify revision {revision}.</p>}
    <details><summary>Exact run binding</summary><p>Session <code>{result.session_tag}</code> · contract SHA-256 <code>{result.contract_hash}</code> · candidate <code>{result.candidate_id}</code> · trace budget {result.trace_budget} · operation budget {result.operation_budget}.</p></details>
    <div className="actions"><button className="secondary" disabled={busy} onClick={()=>void downloadReport()}>{busy?'Preparing evidence…':'Download unsigned JSON evidence'}</button></div><p className="muted">{result.limitation}</p>
   </section>
   {result.interaction&&<section className="panel" aria-label="Enhanced interaction evidence"><div className="panel-title"><h2>Enhanced interaction obligations</h2><span className="research-mode">{result.interaction.decision}</span></div><div className="table-scroll" role="region" aria-label="Compound obligation results" tabIndex={0}><table><thead><tr><th>Obligation</th><th>State</th><th>Evidence</th><th>Replay</th></tr></thead><tbody>{result.interaction.entries.map(item=><tr key={item.obligation}><th scope="row">{item.obligation}</th><td>{item.status}</td><td>{item.reason}{item.diagnosis?.supported.length?` · observational associations: ${item.diagnosis.supported.join(', ')}`:''}</td><td>{item.replay||'Not required'}</td></tr>)}</tbody></table></div></section>}
   <section className="panel" aria-label="Findings and diagnosis"><div className="panel-title"><h2>Findings and diagnosis</h2><span className="research-mode">Observed semantics · no source-code root cause</span></div>
    {result.findings.length===0?<p className="muted">No semantic discrepancy was observed in the executed traces. Incomplete coverage still produces HOLD, not PASS.</p>:<><p className="muted v5-scroll-hint">Scroll horizontally to compare expected and observed decisions on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Observed discrepancies" tabIndex={0}><table><thead><tr><th>Trace</th><th>Expected</th><th>Observed</th><th>Replay</th></tr></thead><tbody>{result.findings.map((finding,index)=><tr key={`${finding.fingerprint}-${index}`}><th scope="row"><code>{finding.trace_id}</code><br/><small>{finding.affected_fields.join(', ')}</small></th><td>{finding.expected.accepted?'Allowed':'Denied'} · {finding.expected.reason}</td><td>{finding.observed.accepted?'Allowed':'Denied'} · {finding.observed.reason}</td><td>{finding.replay_status||'Not replayed'}</td></tr>)}</tbody></table></div></>}
   </section>
   <section className="panel" aria-label="Synthetic trace timeline"><div className="panel-title"><h2>Trace and replay inspection</h2><span className="research-mode">{result.traces.length} executed traces</span></div>
    {result.traces.length===0?<p className="muted">No trace was executed at this budget. Increase the trace budget and run again for evidence.</p>:<><label>Executed trace<select value={trace?.trace_id||''} onChange={event=>setTraceId(event.target.value)}>{result.traces.map(item=><option value={item.trace_id} key={item.trace_id}>{item.obligation} · {item.trace_id}</option>)}</select></label><p>Execution: {trace?.status}. Automatic discrepancy replay: {trace?.replay||'Not required'}.</p><div className="actions"><button className="secondary" disabled={busy||result.manual_replays.length>=3} onClick={()=>void replay()}>{busy?'Replaying…':'Replay selected synthetic trace'}</button>{busy&&<button className="secondary" onClick={()=>void cancel()}>Cancel replay</button>}</div>{result.manual_replays.length>=3&&<p className="muted">Three manual replays recorded for this run; start a fresh run to repeat.</p>}{result.manual_replays.length>0&&<ul>{result.manual_replays.map((item,index)=><li key={index}><code>{item.trace_id}</code> · {item.status} · {item.fresh_executions} fresh executions · {item.same_observations?'same observations':'observation changed'}</li>)}</ul>}<ol className="trace-steps">{trace?.steps.map((step,index)=><li key={index}><b>{step.operation}</b>{step.amount_minor!=null?` · ${step.amount_minor} minor units`:''}<span>Expected {step.expected.accepted?'allow':'deny'} ({step.expected.reason}) · observed {step.observed.accepted?'allow':'deny'} ({step.observed.reason})</span></li>)}</ol></>}
   </section>
   <section className="panel" aria-label="Session Trust Graph"><div className="panel-title"><h2>Session Trust Graph</h2><span className="research-mode">Derived from this run</span></div>{graph?<><p>{graph.limitation}</p><label>Inspect source record<select value={nodeId} onChange={event=>setNodeId(event.target.value)}>{graph.nodes.map(node=><option value={node.id} key={node.id}>{node.kind} · {node.label}</option>)}</select></label><p role="status"><b>{graph.nodes.find(node=>node.id===nodeId)?.kind}</b> · {graph.nodes.find(node=>node.id===nodeId)?.label}</p><ul>{graph.edges.filter(edge=>edge.from===nodeId||edge.to===nodeId).map((edge,index)=><li key={index}>{graph.nodes.find(node=>node.id===edge.from)?.label} → {edge.relationship.toLowerCase().replaceAll('_',' ')} → {graph.nodes.find(node=>node.id===edge.to)?.label}</li>)}</ul><details><summary>Exact record identity</summary><code>{nodeId}</code></details></>:<p role="status">Loading session graph…</p>}</section>
  </>}
 </>
}
