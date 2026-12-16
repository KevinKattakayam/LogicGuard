import {afterEach,describe,expect,it,vi} from 'vitest'
import {act,fireEvent,render,screen,waitFor,cleanup} from '@testing-library/react'
import {App} from '../src/workspace'

afterEach(()=>{cleanup();vi.unstubAllGlobals();history.replaceState(null,'','/')})

function mockApi(){
 const calls:{path:string;body:unknown}[]=[]
 vi.stubGlobal('fetch',vi.fn(async (path:string,init?:RequestInit)=>{
  calls.push({path,body:init?.body?JSON.parse(String(init.body)):null})
  if(path==='/api/changes' && init?.method==='POST') return {ok:false,json:async()=>({code:'TEST_STOP',message:'request recorded'}),status:400}
  const data=path.endsWith('/changes')?[]:path.endsWith('/runs')?[]:
   path.endsWith('/status')?{demo_mode:false,live_provider_enabled:false,provider_configured:false}:
   path.endsWith('/overview')?{completed_runs:0,confirmed_findings:0}:
   path.endsWith('/research-cases/oscar-e1-r1')?null:
   path.endsWith('/research-cases/four-world')?null:
   path.endsWith('/research-cases/oarcda-matched')?null:
   path.endsWith('/candidates')?[{id:'correct',label:'Correct',demo_fault:false}]:
   path.endsWith('/scenarios')?[]:[]
  return {ok:true,json:async()=>data,status:200}
 }))
 return calls
}

describe('workspace interactions',()=>{
 it('renders persisted empty state and exact policy form input',async()=>{
  const calls=mockApi()
  render(<App/>)
  expect(await screen.findByText('No verification runs yet')).toBeTruthy()
  fireEvent.click(screen.getByRole('button',{name:'Change Requests'}))
  const old=screen.getByLabelText('Old approval limit (₹)') as HTMLInputElement
  fireEvent.change(old,{target:{value:'1234.56'}})
  fireEvent.click(screen.getByRole('button',{name:'Create change request'}))
  await waitFor(()=>expect(calls.some(c=>c.path==='/api/changes' && (c.body as {old_limit_minor:number})?.old_limit_minor===123456)).toBe(true))
 })
 it('rejects unsupported monetary precision before API submission',async()=>{
  const calls=mockApi()
  render(<App/>)
  await screen.findByText('No verification runs yet')
  fireEvent.click(screen.getByRole('button',{name:'Change Requests'}))
  fireEvent.change(screen.getByLabelText('Old approval limit (₹)'),{target:{value:'1.001'}})
  fireEvent.click(screen.getByRole('button',{name:'Create change request'}))
  expect(await screen.findByText(/at most two decimal places/)).toBeTruthy()
  expect(calls.filter(c=>c.path==='/api/changes' && c.body)).toHaveLength(0)
 })
 it('renders the authenticated research inventory as inspection-only',async()=>{
  const calls=mockApi()
  const original=globalThis.fetch
  vi.stubGlobal('fetch',vi.fn(async (path:string,init?:RequestInit)=>{
   if(path==='/api/platform/capabilities')return {ok:true,status:200,json:async()=>({
    schema_version:1,authoritative:[{id:'BASE_TRANSITION_V1',title:'Base transition assurance'}],
    experimental:[{id:'multi_policy',title:'Multi-version policy and rollback',phase:'14',
     access:'LOCAL_CLI',summary:'Synthetic policy histories',finding:'Fixed 10/10; directed 8/10.',
     limitation:'Inspection only',document:'docs/PHASE14_RESEARCH_RESULTS.md',release_authority:false}],
    historical:[],unsupported:['Arbitrary external execution'],
    experimental_evidence_release_eligible:false,imported_evidence_release_eligible:false})}
   return original(path,init)
  }))
  render(<App/>);await screen.findByText('No verification runs yet')
  fireEvent.click(screen.getByRole('button',{name:'Research Lab'}))
  expect(await screen.findByText('Multi-version policy and rollback')).toBeTruthy()
  expect(screen.getByText(/cannot satisfy either release scope/)).toBeTruthy()
  expect(calls.some(c=>c.path==='/api/runs'&&c.body!==null)).toBe(false)
 })
 it('does not show a late response from a previously selected run',async()=>{
  history.replaceState(null,'','/?view=Verification%20Runs&run=old-run')
  let releaseOld:(value:unknown)=>void=()=>{}
  const pendingOld=new Promise<unknown>(resolve=>{releaseOld=resolve})
  const old={id:'old-run',change_id:'',revision:1,candidate:'stale_pending',scope_id:'BASE_TRANSITION_V1',
   state:'COMPLETED',stage:'DONE',decision:'BLOCK',started_at:'first-start',has_bundle:false,
   has_attestation:false,manifest:null,report:{decision:'BLOCK',reason_codes:['FAULT'],contract_hash:'x',
   candidate_id:'stale_pending',fixture_id:'f',satisfied:[],unresolved:[],inapplicable:[],blocking:['x'],
   planned_traces:1,executed_traces:1,replay_executions:1,operation_budget:10,
   evidence_complete:true,scope:'base',scope_id:'BASE_TRANSITION_V1'}}
  const newer={...old,id:'new-run',candidate:'correct',decision:'PASS',report:null,started_at:'second-start'}
  vi.stubGlobal('fetch',vi.fn(async (path:string)=>{
   const data=path==='/api/changes'?[]:path==='/api/runs'?[old,newer]:
    path==='/api/runs/old-run'?await pendingOld:path==='/api/runs/new-run'?newer:
    path==='/api/status'?{demo_mode:false}:path==='/api/overview'?{}:
    path==='/api/candidates'?[{id:'correct',label:'Correct',demo_fault:false}]:[]
   return {ok:true,status:200,json:async()=>data}
  }))
  render(<App/>)
  fireEvent.click(await screen.findByText('second-start'))
  expect(await screen.findByText(/Run new-run · r1/)).toBeTruthy()
  await act(async()=>releaseOld(old))
  expect(screen.queryByText('Confirmed semantic violation')).toBeNull()
 })
 it('includes required interaction gaps in the evidence report count',async()=>{
  history.replaceState(null,'','/?view=Evidence%20%26%20Reports&run=run-1')
  const run={id:'run-1',change_id:'',revision:1,candidate:'correct',scope_id:'ENHANCED_INTERACTION_V2',
   state:'COMPLETED',stage:'DONE',decision:'HOLD',started_at:'now',has_bundle:false,
   has_attestation:false,manifest:null,report:{decision:'HOLD',reason_codes:['UNRESOLVED'],contract_hash:'contract',
   candidate_id:'correct',fixture_id:'fixture',satisfied:[],unresolved:[],inapplicable:[],blocking:[],
   planned_traces:1,executed_traces:1,replay_executions:0,operation_budget:10,evidence_complete:false,
   scope:'bounded',scope_id:'ENHANCED_INTERACTION_V2',interaction:{decision:'HOLD',entries:[
    {status:'UNRESOLVED'},{status:'UNRESOLVED'}],unresolved:['a','b'],blocking:[],replay_executions:0}}}
  vi.stubGlobal('fetch',vi.fn(async (path:string)=>{
   const data=path==='/api/runs/run-1'?run:path==='/api/runs'?[run]:
    path==='/api/changes'?[]:path==='/api/status'?{demo_mode:false}:
    path==='/api/overview'?{}:path==='/api/candidates'?[]:[]
   return {ok:true,status:200,json:async()=>data}
  }))
  render(<App/>)
  const label=await screen.findByText('Unresolved mandatory subcases')
  expect(label.parentElement?.textContent).toContain('2')
 })
})
