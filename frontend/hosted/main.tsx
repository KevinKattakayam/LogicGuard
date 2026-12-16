import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {api,post,setCsrf} from '../src/api'
import {PolicySimulator,ContractEvolution} from '../src/v4_studio'
import {ClarificationPanel} from '../src/mcap'
import {TrustGraphView} from '../src/v10_trust_graph'
import {SubscriptionComparison} from '../src/research'
import {fromMinor,minorInput,toMinor} from '../src/money'
import {BusinessImpact,JudgeJourney,FourWorldExplorer,EvidenceDetail} from './JudgeExperience'
import type {JudgeRevision,JudgeView,RetainedEvidence} from './JudgeExperience'
import {VerificationWorkspace} from './VerificationWorkspace'
import type {GuestRunSummary} from './VerificationWorkspace'
import '../src/style.css'
import '../src/product.css'
import './style.css'

type Revision=JudgeRevision
type State={current:Revision;revisions:Revision[];runs:GuestRunSummary[];active_run_id:string|null;release_authority:false;limitation:string}
type Evidence=RetainedEvidence
type Research={kind:string;rows:{study:string;provenance:string;finding:string;limitation:string;source:string}[];limitation:string}
type View=JudgeView
const views:View[]=['Overview','Policy Studio','Intent Review','Contract Review','Verification','Retained Evidence','Research Lab']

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
 async function approve(){if(!revision||busy)return;setBusy(true);setError('');setNotice('');try{await post('/hosted/approve',{revision:revision.revision});await refresh();setNotice(`Guest synthetic approval recorded for revision ${revision.revision}. This is not authenticated local signoff.`)}catch(cause){setError(String(cause))}finally{setBusy(false)}}
 const revision=state?.current
 return <div className="shell"><a className="skip-link" href="#workspace-content">Skip to content</a>
  <aside className="sidebar"><div className="brand"><span className="brand-mark">L<span>G</span></span><div><strong>LogicGuard</strong><small>Release assurance</small></div></div>
   <nav aria-label="Judge workspace navigation"><span className="nav-group">JUDGE WORKSPACE</span>{views.map(view=><button key={view} className={'nav-item '+(page===view?'active':'')} aria-current={page===view?'page':undefined} onClick={()=>{setPage(view);setError('');setNotice('')}}>{view}</button>)}</nav>
   <div className="sidebar-foot"><div className="status-dot"/>Guest synthetic session<small>Temporary isolated data</small><a className="judge-fallback" href="https://kevinkattakayam.github.io/LogicGuard/">Static fallback</a></div>
  </aside>
  <div className="main"><header className="topbar"><div className="crumb">Judge workspace <span>/</span> {page}</div><div className="top-meta"><span className="env-pill">PUBLIC · SYNTHETIC ONLY</span><span className="mono">{revision?`Revision ${revision.revision}`:'Starting…'}</span></div></header>
   <main className="content" id="workspace-content" tabIndex={-1}>
    <div className="judge-boundary" role="note"><strong>Public judge mode</strong> · Live reference calculations, guest approval and fresh built-in synthetic verification are separate from retained research and the authenticated local release gate. Guest results are unsigned and cannot authorize release.</div>
    {error&&<div className="alert error" role="alert">{error} <button className="secondary" onClick={()=>void start()}>Retry workspace</button></div>}{notice&&<div className="alert success" role="status">{notice}</div>}
    {!state&&!error&&<section className="panel" role="status">Starting an isolated judge session…</section>}
    {state&&<>
     {page==='Overview'&&<><div className="heading"><div><span className="eyebrow">Synthetic policy assurance</span><h1>Overview</h1><p>Explore a refund approval policy change with the same interface used by the local prototype.</p></div></div>
      <section className="panel"><div className="panel-title"><h2>Current temporary contract</h2><span className="research-mode">{revision!.approval?'Guest approved':'Unapproved'}</span></div><div className="two-col"><div><span className="small-label">Previous approval limit</span><h3>{fromMinor(revision!.old_limit_minor)}</h3></div><div><span className="small-label">Proposed approval limit</span><h3>{fromMinor(revision!.new_limit_minor)}</h3></div></div><p>Pending refunds use the <b>{revision!.pending_rule==='ACTIVE_POLICY'?'active':'creation'}</b> policy. {state.runs.length} fresh hosted synthetic runs in this session.</p><div className="actions"><button className="primary" onClick={()=>setPage('Policy Studio')}>Review policy change</button><button className="secondary" onClick={()=>setPage('Verification')}>Run synthetic verification</button></div></section>
      <BusinessImpact revision={revision!} onNavigate={setPage}/><JudgeJourney onNavigate={setPage}/>
      <section className="panel"><h2>What this workspace can establish</h2><p>Live reference calculations show expected behavior. Fresh guest runs execute the built-in synthetic candidate through the bounded engine and produce unsigned, session-scoped evidence. Retained research remains historical. Only the private authenticated local gate can authorize a release.</p></section></>}
     {page==='Policy Studio'&&<><div className="heading"><div><span className="eyebrow">Live reference calculations</span><h1>Business policy studio</h1><p>Change a bounded synthetic threshold, then compare exact activation-boundary outcomes.</p></div></div>
      <form className="panel" onSubmit={event=>void savePolicy(event)}><div className="panel-title"><h2>Temporary policy draft</h2><span className="research-mode">Browser session only</span></div><div className="v4-controls"><label>Previous approval limit (₹)<input type="number" min="1" max="100000" step="0.01" value={oldLimit} onChange={event=>setOldLimit(event.target.value)}/></label><label>Proposed approval limit (₹)<input type="number" min="1" max="100000" step="0.01" value={newLimit} onChange={event=>setNewLimit(event.target.value)}/></label><label>Pending refund rule<select value={pendingRule} onChange={event=>setPendingRule(event.target.value as Revision['pending_rule'])}><option value="ACTIVE_POLICY">Active policy at approval</option><option value="CREATION_POLICY">Policy at creation</option></select></label></div><div className="actions"><button className="primary" type="submit" disabled={busy}>{busy?'Saving…':'Save draft revision'}</button><button className="secondary" type="button" disabled={busy} onClick={()=>void reset()}>Reset synthetic example</button></div></form>
      <PolicySimulator key={revision!.revision} changeId="judge" revision={revision!.revision} oldLimit={revision!.old_limit_minor} newLimit={revision!.new_limit_minor} showClarification={false}/></>}
     {page==='Intent Review'&&<><div className="heading"><div><span className="eyebrow">Finite reference interpretations</span><h1>Intent review</h1><p>Compare the supported policy meanings and ask which assumption changes the expected outcome.</p></div></div><ClarificationPanel key={revision!.revision} path="/changes/judge/mcap" title="Outcome sensitivity and clarification"/><section className="panel"><h2>Human authority boundary</h2><p>The guest contract action records only a temporary synthetic approval. It does not collect authenticated semantic signoff. The local workflow binds an identified reviewer and exact revision before any authoritative release run.</p></section></>}
      {page==='Contract Review'&&<><div className="heading"><div><span className="eyebrow">Exact temporary revisions</span><h1>Contract review</h1><p>Inspect draft values, choose the supported interpretation, and record an explicitly guest-scoped approval before verification.</p></div></div><section className="panel"><div className="panel-title"><h2>Current contract · revision {revision!.revision}</h2><span className="research-mode">{revision!.approval?'Guest approved':'Unapproved'}</span></div><div className="two-col"><div><b>Previous policy</b><p>Approval limit {fromMinor(revision!.old_limit_minor)}</p></div><div><b>Proposed policy</b><p>Approval limit {fromMinor(revision!.new_limit_minor)}</p></div></div><p>Pending approval interpretation: <b>{revision!.pending_rule}</b>.</p>{revision!.approval?<p>Guest approval binds only this browser session and contract SHA-256 <code>{revision!.approval.contract_hash}</code>. It is not authenticated reviewer signoff.</p>:<div className="actions"><button className="primary" disabled={busy} onClick={()=>void approve()}>{busy?'Recording…':'Approve this synthetic revision'}</button></div>}</section><ContractEvolution key={`${revision!.revision}-${Boolean(revision!.approval)}`} changeId="judge"/></>}
      {page==='Verification'&&<><div className="heading"><div><span className="eyebrow">Bounded synthetic assurance</span><h1>Verification workspace</h1><p>Execute author-controlled candidates and inspect newly calculated coverage, observations and replay.</p></div></div><VerificationWorkspace revision={revision!.revision} approved={Boolean(revision!.approval)} runs={state.runs} onRefresh={refresh} onNavigate={()=>setPage('Contract Review')}/></>}
      {page==='Retained Evidence'&&<><div className="heading"><div><span className="eyebrow">Previously validated synthetic runs</span><h1>Evidence review</h1><p>Inspect a sanitized summary and source-backed relationships from prior local validation.</p></div></div>{!evidence&&<section className="panel" role="status">Loading retained summary…</section>}{evidence&&<><section className="panel"><div className="panel-title"><h2>PASS, BLOCK and HOLD</h2><span className="research-mode">Retained · no live execution</span></div><p className="muted v5-scroll-hint">Scroll the table horizontally for provenance on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Retained verdicts" tabIndex={0}><table><thead><tr><th>Scenario</th><th>Stored verdict</th><th>Provenance</th></tr></thead><tbody>{evidence.results.map(row=><tr key={row.scenario}><th scope="row">{row.scenario}</th><td><span className={'badge '+row.decision.toLowerCase()}>{row.decision}</span></td><td>{row.provenance}</td></tr>)}</tbody></table></div><EvidenceDetail evidence={evidence}/><p className="muted">{evidence.limitation}</p><details><summary>Source identity and availability</summary><p>BLOCK bundle SHA-256: <code>{evidence.source_sha256}</code></p><p>{evidence.source_availability}</p><p>The bundle and private signing key are not on this host. A content hash does not establish independent semantic approval.</p></details></section><section className="panel"><TrustGraphView runId="retained-block" showLifecycle={false}/></section></>}</>}
     {page==='Research Lab'&&<><div className="heading"><div><span className="eyebrow">Research · no release authority</span><h1>Research Lab</h1><p>Separate live synthetic reference calculations from retained authored and retrospective results.</p></div></div><FourWorldExplorer/><SubscriptionComparison/>{!research&&<section className="panel" role="status">Loading reviewed research summaries…</section>}{research&&<section className="panel"><div className="panel-title"><h2>Retained findings and limits</h2><span className="research-mode">Read-only reports</span></div><p className="muted v5-scroll-hint">Scroll the table horizontally for findings and limits on a narrow screen.</p><div className="table-scroll" role="region" aria-label="Research results" tabIndex={0}><table><thead><tr><th>Study</th><th>Finding</th><th>Limit</th></tr></thead><tbody>{research.rows.map(row=><tr key={row.study}><th scope="row">{row.study}<br/><small>{row.provenance}</small></th><td>{row.finding}</td><td>{row.limitation}<br/><small className="mono">{row.source}</small></td></tr>)}</tbody></table></div><p className="muted">{research.limitation}</p></section>}</>}
    </>}
   </main>
  </div>
 </div>
}

createRoot(document.getElementById('root')!).render(<HostedWorkspace/>)
