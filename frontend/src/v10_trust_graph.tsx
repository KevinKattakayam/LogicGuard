import {useEffect,useState} from 'react'
import {api} from './api'

type Node={id:string;kind:string;state:string;source_record:string;label:string|null}
type Edge={from:string;to:string;relationship:string;state:string;source_record:string;reason:string}
type Issue={code:string;source_record:string;reason:string}
type Graph={kind:'ADVISORY_ASSURANCE_TRUST_GRAPH';release_authority:false;run_id:string;revision:number;
 current_revision:number;stored_gate_decision:string|null;nodes:Node[];edges:Edge[];issues:Issue[];limitation:string}
const label=(value:string)=>value.replaceAll('_',' ').toLowerCase()

/** Identity and evidence navigation only. The server's stored gate result remains authoritative. */
export function TrustGraphView({runId,showLifecycle=true}:{runId:string;showLifecycle?:boolean}){
 const [graph,setGraph]=useState<Graph|null>(null),[selected,setSelected]=useState(''),[error,setError]=useState('')
 const [attempt,setAttempt]=useState(0)
 useEffect(()=>{let active=true;setGraph(null);setSelected('');setError('')
  api<Graph>(`/runs/${encodeURIComponent(runId)}/trust-graph`).then(value=>{
   if(value.kind!=='ADVISORY_ASSURANCE_TRUST_GRAPH'||value.release_authority!==false||!Array.isArray(value.nodes)||!Array.isArray(value.edges)||!Array.isArray(value.issues))throw new Error('Incomplete trust graph response')
   if(active)setGraph(value)
  }).catch(cause=>{if(active)setError(String(cause))})
  return()=>{active=false}
 },[runId,attempt])
 const node=graph?.nodes.find(item=>item.id===selected)
 const connected=graph?.edges.filter(edge=>edge.from===selected||edge.to===selected)||[]
 const edgeRow=(edge:Edge,index:number)=><li key={`${edge.from}:${edge.to}:${index}`}><b>{label(edge.relationship)} · {label(edge.state)}</b><br/>{edge.reason}<br/><small className="wrap">{edge.from} → {edge.to} · source {edge.source_record}</small></li>
 return <section className="v10-trust" aria-label="Advisory assurance trust links">
  <h3>Assurance trust links <span className="research-mode">Advisory only</span></h3>
  {error&&<div><p role="alert">Trust links unavailable: {error}</p><button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry trust links</button></div>}
  {!graph&&!error&&<p className="muted">Loading retained identity relationships…</p>}
  {graph&&<><p className="muted">Revision {graph.revision}{graph.revision!==graph.current_revision?' · historical evidence':''} · stored gate {graph.stored_gate_decision||'not evaluated'} · {graph.nodes.length} record nodes · {graph.edges.length} source-backed links · {graph.issues.length} review issue(s). {graph.limitation}</p>
   {showLifecycle&&<div className="v10-trust-chain" aria-label="Assurance lifecycle overview"><span>Requirement and revision</span><span>Interpretation and feedback</span><span>Approved clause</span><span>Run and observations</span><span>Stored gate result</span></div>}
   <div className="trust-records"><label>Inspect retained record<select value={selected} onChange={event=>setSelected(event.target.value)}><option value="">Select a graph record</option>{graph.nodes.map(item=><option key={item.id} value={item.id}>{label(item.kind)} · {item.label||item.id}</option>)}</select></label>
   {node&&<div className="subpanel" role="region" aria-label="Selected assurance record"><b>{label(node.kind)} · {label(node.state)}</b><p className="mono wrap">{node.id}</p><p>Source record: <code className="wrap">{node.source_record}</code></p>{connected.length?<><p>{connected.length} retained relationship(s) for this record.</p><ul>{connected.slice(0,5).map(edgeRow)}</ul>{connected.length>5&&<details><summary>Show {connected.length-5} additional relationship(s)</summary><ul>{connected.slice(5).map((edge,index)=>edgeRow(edge,index+5))}</ul></details>}</>:<p className="muted">No established relationship is retained for this record.</p>}</div>}
   </div><details><summary>{graph.issues.length} missing, conflicting or incomplete relationship(s)</summary>{graph.issues.length?<ul>{graph.issues.map((issue,index)=><li key={`${issue.code}:${issue.source_record}:${index}`}><b>{label(issue.code)}</b>: {issue.reason} <small className="wrap">Source {issue.source_record}</small></li>)}</ul>:<p>No advisory identity or evidence issue was classified in this bounded projection.</p>}</details>
  </>}
 </section>
}
