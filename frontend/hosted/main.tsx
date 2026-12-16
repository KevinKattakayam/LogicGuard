import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {api,post,setCsrf} from '../src/api'
import {PolicySimulator,ContractEvolution} from '../src/v4_studio'
import {ClarificationPanel} from '../src/mcap'
import {TrustGraphView} from '../src/v10_trust_graph'
import {SubscriptionComparison} from '../src/research'
import {fromMinor,minorInput,toMinor} from '../src/money'
import '../src/style.css'
import '../src/product.css'
import './style.css'

type Revision={revision:number;old_limit_minor:number;new_limit_minor:number;pending_rule:'ACTIVE_POLICY'|'CREATION_POLICY'}
type State={current:Revision;revisions:Revision[];release_authority:false;candidate_executed:false;limitation:string}
type Evidence={kind:string;source_sha256:string;source_availability:string;results:{scenario:string;decision:string;provenance:string;reason?:string;executed_traces?:number;replay_executions?:number}[];limitation:string}
type Research={kind:string;rows:{study:string;provenance:string;finding:string;limitation:string;source:string}[];limitation:string}
type View='Overview'|'Policy Studio'|'Intent Review'|'Contract Review'|'Retained Evidence'|'Research Lab'
const views:View[]=['Overview','Policy Studio','Intent Review','Contract Review','Retained Evidence','Research Lab']

function HostedWorkspace(){
 const [state,setState]=useState<State|null>(null),[page,setPage]=useState<View>('Overview')
 const [oldLimit,setOldLimit]=useState('10000.00'),[newLimit,setNewLimit]=useState('4300.00')
 const [pendingRule,setPendingRule]=useState<Revision['pending_rule']>('ACTIVE_POLICY')
 const [error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false)
 const [evidence,setEvidence]=useState<Evidence|null>(null),[research,setResearch]=useState<Research|null>(null)
 async function refresh(){const next=await api<State>('/hosted/state');setState(next);setOldLimit(minorInput(next.current.old_limit_minor));setNewLimit(minorInput(next.current.new_limit_minor));setPendingRule(next.current.pending_rule)}
 async function start(){setError('');try{const session=await api<{csrf_token:string}>('/hosted/session');setCsrf(session.csrf_token);await refresh()}catch(cause){setError(cause instanceof Error?cause.message:String(cause))}}
 useEffect(()=>{void start()},[])
 useEffect(()=>{if(page!=='Retained Evidence'||evidence)return;let live=true;api<Evidence>('/hosted/evidence').then(value=>{if(live)setEvidence(value)}).catch(cause=>{if(live)setError(String(cause))});return()=>{live=false}},[page,evidence])
 useEffect(()=>{if(page!=='Research Lab'||research)return;let live=true;api<Research>('/hosted/research').then(value=>{if(live)setResearch(value)}).catch(cause=>{if(live)setError(String(cause))});return()=>{live=false}},[page,research])
 async function savePolicy(event:React.FormEvent){event.preventDefault();if(busy)return;setBusy(true);setError('');setNotice('')
  try{await post('/hosted/policy',{old_limit_minor:toMinor(oldLimit),new_limit_minor:toMinor(newLimit),pending_rule:pendingRule});await refresh();setNotice('Temporary draft revision saved. No approval or candidate run occurred.')}
  catch(cause){setError(cause instanceof Error?cause.message:String(cause))}finally{setBusy(false)}
 }
 async function reset(){if(busy)return;setBusy(true);setError('');setNotice('');try{await post('/hosted/reset');await refresh();setNotice('This browser session returned to the synthetic starting example.')}catch(cause){setError(String(cause))}finally{setBusy(false)}}
 const revision=state?.current
 return <div className="shell"><a className="skip-link" href="#workspace-content">Skip to content</a>
  <aside className="sidebar"><div className="brand"><span className="brand-mark">L<span>G</span></span><div><strong>LogicGuard</strong><small>Release assurance</small></div></div>
   <nav aria-label="Judge workspace navigation"><span className="nav-group">JUDGE WORKSPACE</span>{views.map(view=><button key={view} className={'nav-item '+(page===view?'active':'')} aria-current={page===view?'page':undefined} onClick={()=>{setPage(view);setError('');setNotice('')}}>{view}</button>)}</nav>
   <div className="sidebar-foot"><div className="status-dot"/>Guest reference session<small>Temporary synthetic data</small><a className="judge-fallback" href="https://kevinkattakayam.github.io/LogicGuard/">Static fallback</a></div>
  </aside>
  <div className="main"><header className="topbar"><div className="crumb">Judge workspace <span>/</span> {page}</div><div className="top-meta"><span className="env-pill">PUBLIC · REFERENCE ONLY</span><span className="mono">{revision?`Draft ${revision.revision}`:'Starting…'}</span></div></header>
   <main className="content" id="workspace-content" tabIndex={-1}>
    <div className="judge-boundary" role="note"><strong>Public judge mode</strong> · Live reference calculations and temporary drafts are separate from retained local verification. Nothing here approves a contract, executes a candidate or issues a release verdict.</div>
    {error&&<div className="alert error" role="alert">{error} <button className="secondary" onClick={()=>void start()}>Retry workspace</button></div>}{notice&&<div className="alert success" role="status">{notice}</div>}
    {!state&&!error&&<section className="panel" role="status">Starting an isolated judge session…</section>}
    {state&&<>
     {page==='Overview'&&<><div className="heading"><div><span className="eyebrow">Synthetic policy assurance</span><h1>Overview</h1><p>Explore a refund approval policy change with the same interface used by the local prototype.</p></div></div>
      <section className="panel"><div className="panel-title"><h2>Current temporary draft</h2><span className="research-mode">No approval</span></div><div className="two-col"><div><span className="small-label">Previous approval limit</span><h3>{fromMinor(revision!.old_limit_minor)}</h3></div><div><span className="small-label">Proposed approval limit</span><h3>{fromMinor(revision!.new_limit_minor)}</h3></div></div><p>Pending refunds use the <b>{revision!.pending_rule==='ACTIVE_POLICY'?'active':'creation'}</b> policy in this draft. No candidate has been executed.</p><div className="actions"><button className="primary" onClick={()=>setPage('Policy Studio')}>Review policy change</button><button className="secondary" onClick={()=>setPage('Retained Evidence')}>Inspect retained evidence</button></div></section>
      <section className="panel"><h2>What the hosted workspace can establish</h2><p>The reference model computes supported synthetic outcomes under the selected assumptions. The retained PASS, BLOCK and HOLD records come from previous local acceptance. Only the private local scoped gate can issue a new authoritative verdict.</p></section></>}
     {page==='Policy Studio'&&<><div className="heading"><div><span className="eyebrow">Live reference calculations</span><h1>Business policy studio</h1><p>Change a bounded synthetic threshold, then compare exact activation-boundary outcomes.</p></div></div>
      <form className="panel" onSubmit={event=>void savePolicy(event)}><div className="panel-title"><h2>Temporary policy draft</h2><span className="research-mode">Browser session only</span></div><div className="v4-controls"><label>Previous approval limit (₹)<input type="number" min="1" max="100000" step="0.01" value={oldLimit} onChange={event=>setOldLimit(event.target.value)}/></label><label>Proposed approval limit (₹)<input type="number" min="1" max="100000" step="0.01" value={newLimit} onChange={event=>setNewLimit(event.target.value)}/></label><label>Pending refund rule<select value={pendingRule} onChange={event=>setPendingRule(event.target.value as Revision['pending_rule'])}><option value="ACTIVE_POLICY">Active policy at approval</option><option value="CREATION_POLICY">Policy at creation</option></select></label></div><div className="actions"><button className="primary" type="submit" disabled={busy}>{busy?'Saving…':'Save draft revision'}</button><button className="secondary" type="button" disabled={busy} onClick={()=>void reset()}>Reset synthetic example</button></div></form>
      <PolicySimulator key={revision!.revision} changeId="judge" revision={revision!.revision} oldLimit={revision!.old_limit_minor} newLimit={revision!.new_limit_minor} showClarification={false}/></>}
     {page==='Intent Review'&&<><div className="heading"><div><span className="eyebrow">Finite reference interpretations</span><h1>Intent review</h1><p>Compare the supported policy meanings and ask which assumption changes the expected outcome.</p></div></div><ClarificationPanel key={revision!.revision} path="/changes/judge/mcap" title="Outcome sensitivity and clarification"/><section className="panel"><h2>Human authority boundary</h2><p>This guest workspace does not collect semantic signoff or approve a contract. The local authenticated workflow records an exact reviewer and revision before any authoritative run.</p></section></>}
     {page==='Contract Review'&&<><div className="heading"><div><span className="eyebrow">Exact temporary revisions</span><h1>Contract review</h1><p>Inspect how the draft values and pending-rule interpretation changed in this browser session.</p></div></div><section className="panel"><div className="panel-title"><h2>Current draft · revision {revision!.revision}</h2><span className="research-mode">Unapproved</span></div><div className="two-col"><div><b>Previous policy</b><p>Approval limit {fromMinor(revision!.old_limit_minor)}</p></div><div><b>Proposed policy</b><p>Approval limit {fromMinor(revision!.new_limit_minor)}</p></div></div><p>Pending approval interpretation: <b>{revision!.pending_rule}</b>. These values are a simulation draft; no signed approval identity exists.</p></section><ContractEvolution key={revision!.revision} changeId="judge"/></>}
      {page==='Retained Evidence'&&<><div className="heading"><div><span className="eyebrow">Previously validated synthetic runs</span><h1>Evidence review</h1><p>Inspect a sanitized summary and source-backed relationships from prior local validation.</p></div></div>{!evidence&&<section className="panel" role="status">Loading retained summary…</section>}{evidence&&<><section className="panel"><div className="panel-title"><h2>PASS, BLOCK and HOLD</h2><span className="research-mode">Retained · no live execution</span></div><p className="muted v5-scroll-hint">Scroll the table horizontally for provenance on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Retained verdicts" tabIndex={0}><table><thead><tr><th>Scenario</th><th>Stored verdict</th><th>Provenance</th></tr></thead><tbody>{evidence.results.map(row=><tr key={row.scenario}><th scope="row">{row.scenario}</th><td><span className={'badge '+row.decision.toLowerCase()}>{row.decision}</span></td><td>{row.provenance}</td></tr>)}</tbody></table></div><p className="muted">{evidence.limitation}</p><details><summary>Source identity and availability</summary><p>BLOCK bundle SHA-256: <code>{evidence.source_sha256}</code></p><p>{evidence.source_availability}</p><p>The bundle and private signing key are not on this host. A content hash does not establish independent semantic approval.</p></details></section><section className="panel"><TrustGraphView runId="retained-block" showLifecycle={false}/></section></>}</>}
     {page==='Research Lab'&&<><div className="heading"><div><span className="eyebrow">Research · no release authority</span><h1>Research Lab</h1><p>Separate live synthetic reference calculations from retained authored and retrospective results.</p></div></div><SubscriptionComparison/>{!research&&<section className="panel" role="status">Loading reviewed research summaries…</section>}{research&&<section className="panel"><div className="panel-title"><h2>Retained findings and limits</h2><span className="research-mode">Read-only reports</span></div><p className="muted v5-scroll-hint">Scroll the table horizontally for findings and limits on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Research results" tabIndex={0}><table><thead><tr><th>Study</th><th>Finding</th><th>Limit</th></tr></thead><tbody>{research.rows.map(row=><tr key={row.study}><th scope="row">{row.study}<br/><small>{row.provenance}</small></th><td>{row.finding}</td><td>{row.limitation}<br/><small className="mono">{row.source}</small></td></tr>)}</tbody></table></div><p className="muted">{research.limitation}</p></section>}</>}
    </>}
   </main>
  </div>
 </div>
}

createRoot(document.getElementById('root')!).render(<HostedWorkspace/>)
