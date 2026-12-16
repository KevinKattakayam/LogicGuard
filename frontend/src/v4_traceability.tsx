import {useEffect,useState} from 'react'
import {api} from './api'

type TraceRow={source:string;obligation:string;subcase:string;status:string;reason:string;
 trace_ids:string[];finding_fingerprints:string[];evidence_state:string;
 observations:{trace_id:string;state:string;observation_count:number}[]}
type Graph={kind:string;release_authority:false;revision:number;scope_id:string;
 gate_decision:string|null;required_denominator:number;recorded_observation_rows:number;rows:TraceRow[];
 nodes:{id:string;kind:string;state:string;label:string|null}[];
 edges:{from:string;to:string;relationship:string}[];limitation:string}
const friendly=(text:string)=>text.replaceAll('_',' ').toLowerCase()

export function TraceabilityView({runId}:{runId:string}){
 const [graph,setGraph]=useState<Graph|null>(null)
 const [error,setError]=useState('')
 useEffect(()=>{let active=true;setGraph(null);setError('');api<Graph>(`/runs/${encodeURIComponent(runId)}/traceability`)
  .then(value=>{if(!Array.isArray(value.rows)||!Array.isArray(value.edges)||value.release_authority!==false)throw new Error('Incomplete traceability response');if(active)setGraph(value)})
  .catch(exc=>{if(active)setError(String(exc))});return()=>{active=false}},[runId])
 const required=graph?.rows.filter(row=>row.source!=='FINDING')||[]
 const satisfied=required.filter(row=>row.status==='SATISFIED').length
 return <div className="v4-traceability" aria-label="Assurance traceability graph">
  {error&&<p role="alert">Traceability unavailable: {error}</p>}
  {!graph&&!error&&<p className="muted">Loading exact evidence links…</p>}
  {graph&&<><p className="muted">{satisfied}/{graph.required_denominator} required rows gate-classified satisfied; {graph.recorded_observation_rows}/{graph.required_denominator} have linked complete observations. The remaining rows may be violated, inapplicable or unevaluated. These are bounded evidence counts, not correctness percentages. {graph.limitation}</p>
   <div className="v4-chain" aria-label="Evidence chain"><span>Requirement r{graph.revision}</span><span>Approved contract</span><span>Obligation</span><span>Subcase</span><span>Observation or finding</span><span>Gate: {graph.gate_decision||'pending'}</span></div>
   <div className="v4-trace-list">{graph.rows.map(row=><details key={`${row.source}:${row.obligation}:${row.subcase}`} open={row.status==='VIOLATED'}>
    <summary><span><b>{row.source==='FINDING'?'Finding':row.source==='INTERACTION'?'Interaction':'Base'} · {friendly(row.obligation)}</b> / {friendly(row.subcase)}</span><span className="v4-state-group"><span className={'badge '+row.status.toLowerCase().replaceAll('_','-')}>{friendly(row.status)}</span><span className="badge">{row.source==='FINDING'&&row.evidence_state==='RECORDED'?'finding record':friendly(row.evidence_state)}</span></span></summary>
    <p>{row.reason}</p>{row.source==='FINDING'?<p>Inspect the original and reduced witness in Findings &amp; Diagnosis for operation observations.</p>:<p>Recorded observations: {row.observations.length?row.observations.map(o=>`${o.trace_id.slice(0,12)} (${friendly(o.state)}, ${o.observation_count} steps)`).join(' · '):'none linked'}</p>}
    {row.finding_fingerprints.length>0&&<p className="wrap mono">Confirmed fingerprints: {row.finding_fingerprints.join(', ')}</p>}
   </details>)}</div>
   <details className="v4-inline-details"><summary>Inspect exact identity links</summary><pre className="raw">{JSON.stringify(graph.edges,null,2)}</pre></details>
  </>}
 </div>
}
