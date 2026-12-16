import {useRef,useState} from 'react'
import {post} from './api'

type Inspection={kind:'INSPECTION_ONLY_SIGNED_EVIDENCE';release_authority:false;trusted_release_eligible:false;
 schema_valid:boolean;content_valid:boolean;signature_valid:boolean;configured_key_trusted:boolean;
 expected_signer_match:boolean;expected_contract_match:boolean;expected_candidate_match:boolean;expected_scope_match:boolean;
 missing_independent_expectations:string[];all_supplied_bindings_match:boolean;stored_decision:string;limitation:string}

const checks:[string,keyof Inspection][]=[
 ['Schema','schema_valid'],['Content integrity','content_valid'],['Signature','signature_valid'],
 ['Configured trust key','configured_key_trusted'],['Expected signer','expected_signer_match'],
 ['Expected contract','expected_contract_match'],['Expected build','expected_candidate_match'],
 ['Expected scope','expected_scope_match']]
const missingField:Record<string,string>={
 'Expected signer':'signer_key_id','Expected contract':'contract_hash',
 'Expected build':'candidate_hash','Expected scope':'scope_id'}

/** Inspection uses independently supplied expectations; it cannot authorize release. */
export function EvidenceInspector(){
 const [envelope,setEnvelope]=useState<Record<string,unknown>|null>(null)
 const [expectedSigner,setExpectedSigner]=useState(''),[expectedContract,setExpectedContract]=useState('')
 const [expectedBuild,setExpectedBuild]=useState(''),[expectedScope,setExpectedScope]=useState('')
 const [result,setResult]=useState<Inspection|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 const fileVersion=useRef(0)
 const inspecting=useRef(false)
 async function load(file:File){const version=++fileVersion.current;setEnvelope(null);setResult(null);setError('')
  if(file.size>3_500_000){setError('Attestation exceeds the local inspection limit.');return}
  try{const parsed:unknown=JSON.parse(await file.text());if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw new Error('Expected a signed JSON object.')
   if(version===fileVersion.current)setEnvelope(parsed as Record<string,unknown>)}catch(cause){if(version===fileVersion.current)setError(cause instanceof Error?cause.message:'Invalid JSON attestation.')}
 }
 async function inspect(){if(!envelope||inspecting.current)return;inspecting.current=true;setBusy(true);setResult(null);setError('')
  try{const value=await post<Inspection>('/evidence/inspect',{envelope,
    expected_signer_key_id:expectedSigner.trim()||null,expected_contract_hash:expectedContract.trim()||null,
    expected_candidate_hash:expectedBuild.trim()||null,expected_scope_id:expectedScope||null})
   if(value.kind!=='INSPECTION_ONLY_SIGNED_EVIDENCE'||value.release_authority!==false||value.trusted_release_eligible!==false)throw new Error('Unsupported inspection response.')
   setResult(value)
  }catch(cause){setError(cause instanceof Error?cause.message:'Inspection failed.')}finally{inspecting.current=false;setBusy(false)}
 }
 return <section className="subpanel v10-inspector" aria-label="Independent evidence inspector">
  <div className="panel-title"><h2>Independent evidence inspector</h2><span className="research-mode">Inspection only</span></div>
  <p>Choose a signed attestation, then enter identities obtained independently of that file. The server checks its configured trust key. This review never changes a release decision.</p>
  <label className="file-input">Signed JSON attestation<input type="file" disabled={busy} accept=".json,application/json" onChange={event=>{const file=event.target.files?.[0];if(file)void load(file)}}/></label>
  <div className="v10-inspector-grid">
   <label>Expected signer key ID<input disabled={busy} value={expectedSigner} onChange={event=>{setExpectedSigner(event.target.value);setResult(null)}} autoComplete="off"/></label>
   <label>Expected contract hash<input disabled={busy} value={expectedContract} onChange={event=>{setExpectedContract(event.target.value);setResult(null)}} autoComplete="off"/></label>
   <label>Expected build hash<input disabled={busy} value={expectedBuild} onChange={event=>{setExpectedBuild(event.target.value);setResult(null)}} autoComplete="off"/></label>
   <label>Expected release scope<select disabled={busy} value={expectedScope} onChange={event=>{setExpectedScope(event.target.value);setResult(null)}}><option value="">Not supplied</option><option value="BASE_TRANSITION_V1">BASE_TRANSITION_V1</option><option value="ENHANCED_INTERACTION_V2">ENHANCED_INTERACTION_V2</option></select></label>
  </div>
  <button className="secondary" disabled={!envelope||busy} onClick={()=>void inspect()}>{busy?'Inspecting…':'Inspect signed evidence'}</button>
  {!envelope&&<p className="muted">Select a supported signed attestation to begin. Empty expectations remain unresolved.</p>}
  {error&&<p role="alert">Inspection could not complete: {error}. No trust result was established.</p>}
  {result&&<div className="subpanel" role="region" aria-live="polite" aria-label="Evidence inspection result">
   <h3>{result.all_supplied_bindings_match?'All supplied identities match':'Identity review incomplete or mismatched'}</h3>
   <p>Stored release verdict: <b>{result.stored_decision}</b> · trusted-release eligibility from this inspection: <b>no</b>.</p>
   <ul className="v10-inspector-checks">{checks.map(([name,key])=><li key={name}><span>{name}</span><b>{missingField[name]&&result.missing_independent_expectations.includes(missingField[name])?'Not supplied':result[key]?'Matches or valid':'Mismatch'}</b></li>)}</ul>
   {result.missing_independent_expectations.length>0&&<p>Missing independent expectations: {result.missing_independent_expectations.join(', ')}.</p>}
   <p className="muted">{result.limitation}</p>
  </div>}
 </section>
}
