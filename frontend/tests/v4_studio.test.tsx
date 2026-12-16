import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {PolicySimulator,ContractEvolution} from '../src/v4_studio'
import {TraceabilityView} from '../src/v4_traceability'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('sends exact minor units and presents reference outcomes as non-authoritative',async()=>{
 const fetchMock=vi.fn(async(_path:string,_init:RequestInit)=>({ok:true,json:async()=>({
  kind:'REFERENCE_POLICY_SIMULATION',release_authority:false,candidate_executed:false,revision:1,
  source_limit_minor:1000000,proposed_limit_minor:430000,proposed_limit_is_authoritative:true,
  amount_minor:430001,pending_rule:'ACTIVE_POLICY',approval_state:'DRAFT',
  cases:[{case_id:'FRESH_ORDER',title:'New refund under each snapshot',
   previous:{accepted:true,decision:'APPROVED',steps:[{operation:'CREATE'},{operation:'APPROVE'}]},
   proposed:{accepted:false,decision:'APPROVAL_LIMIT',steps:[{operation:'ACTIVATE'},{operation:'CREATE'},{operation:'APPROVE'}]},
   outcome_changed:true,obligation_ids:['pending']}],limitation:'Reference only.'})}))
 vi.stubGlobal('fetch',fetchMock)
 render(<PolicySimulator changeId="c1" revision={1} oldLimit={1000000} newLimit={430000}/>)
 expect(screen.queryByText('Outcome changed')).toBeNull()
 expect((screen.getByLabelText('Refund amount (₹)') as HTMLInputElement).value).toBe('4300.01')
 fireEvent.click(screen.getByRole('button',{name:'Compare reference outcomes'}))
 expect(await screen.findByText('Outcome changed')).toBeTruthy()
 expect(within(screen.getByLabelText('Simulated policy outcomes')).queryByText(/Speculative threshold/)).toBeNull()
 const body=JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string)
 expect(body.amount_minor).toBe(430001)
 expect(body.proposed_limit_minor).toBeNull()
})

it('retains revision-specific contract and run identities',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({kind:'CONTRACT_EVOLUTION_HISTORY',current_revision:2,
  limitation:'Historical evidence remains bound.',revisions:[
   {revision:1,created_at:'t1',state:'APPROVED',source_hashes:['s1'],old_policy:{approval_limit_minor:1000000,aggregate_cap_minor:2000000},new_policy:{approval_limit_minor:430000,aggregate_cap_minor:2000000},selected_interpretations:{pending:'h1'},interpretation_values:[{field:'pending',hypothesis_id:'h1',value:'ACTIVE_POLICY'}],contract_hash:'contract-one',runs:[{id:'run-one',state:'COMPLETED',decision:'PASS',scope_id:'BASE_TRANSITION_V1'}]},
   {revision:2,created_at:'t2',state:'DRAFT',source_hashes:['s2'],old_policy:{approval_limit_minor:1000000,aggregate_cap_minor:2000000},new_policy:{approval_limit_minor:500000,aggregate_cap_minor:2000000},selected_interpretations:{},contract_hash:null,runs:[]}]})})))
 render(<ContractEvolution changeId="c1"/>)
 const region=screen.getByRole('region',{name:'Contract evolution history'})
 expect(await within(region).findByText(/Historical evidence remains bound/)).toBeTruthy()
 expect(within(region).getByText(/contract-one/)).toBeTruthy()
 expect(within(region).getByText(/not approved/)).toBeTruthy()
 fireEvent.click(within(region).getByText(/Revision 1 · APPROVED · 1 runs/))
 expect(within(region).getByText(/pending: ACTIVE_POLICY/)).toBeTruthy()
})

it('keeps a missing observation distinct from a satisfied subcase',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({kind:'ASSURANCE_TRACEABILITY',release_authority:false,
  revision:1,scope_id:'BASE_TRANSITION_V1',gate_decision:'HOLD',required_denominator:1,recorded_observation_rows:0,
  limitation:'Bounded evidence.',nodes:[],edges:[],rows:[{source:'BASE',obligation:'pending',subcase:'below',
   status:'SATISFIED',reason:'reported match',trace_ids:['trace'],finding_fingerprints:[],
   evidence_state:'MISSING_OBSERVATION',observations:[{trace_id:'trace',state:'MISSING_OBSERVATION',observation_count:0}]}]})})))
 render(<TraceabilityView runId="run"/>)
 const region=screen.getByLabelText('Assurance traceability graph')
 expect(await within(region).findByText(/1\/1 required rows gate-classified satisfied; 0\/1 have linked complete observations/)).toBeTruthy()
 expect(within(region).getAllByText(/missing observation/).length).toBeGreaterThan(0)
})

it('labels a confirmed finding record separately from linked operation observations',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({kind:'ASSURANCE_TRACEABILITY',release_authority:false,
  revision:1,scope_id:'BASE_TRANSITION_V1',gate_decision:'BLOCK',required_denominator:0,recorded_observation_rows:0,
  limitation:'Bounded evidence.',nodes:[],edges:[],rows:[{source:'FINDING',obligation:'pending',subcase:'confirmed_violation',
   status:'VIOLATED',reason:'replay-confirmed semantic discrepancy',trace_ids:[],finding_fingerprints:['fingerprint-one'],
   evidence_state:'RECORDED',observations:[]}]})})))
 render(<TraceabilityView runId="run"/>)
 const region=screen.getByLabelText('Assurance traceability graph')
 expect(await within(region).findByText('finding record')).toBeTruthy()
 expect(within(region).getByText(/Inspect the original and reduced witness/)).toBeTruthy()
 expect(within(region).queryByText('Recorded observations: none linked')).toBeNull()
})

it('keeps the initial boundary input within the declared monetary bound',()=>{
 vi.stubGlobal('fetch',vi.fn())
 render(<PolicySimulator changeId="c1" revision={1} oldLimit={10**12} newLimit={10**12}/>)
 expect((screen.getByLabelText('Refund amount (₹)') as HTMLInputElement).value).toBe('10000000000.00')
})

it('shows only reference-computed threshold rows and clears stale rows after interpretation changes',async()=>{
 const fetchMock=vi.fn(async(_path:string,_init:RequestInit)=>({ok:true,json:async()=>({kind:'REFERENCE_DECISION_BOUNDARIES',release_authority:false,candidate_executed:false,boundary_amount_count:1,reference_world_executions:4,limitation:'Reference only.',rows:[{amount_minor:430001,boundary_labels:['ABOVE_PROPOSED_LIMIT'],cases:[{case_id:'FRESH_REFUND',previous:{accepted:true,reason:'allowed'},proposed:{accepted:false,reason:'approval limit'},outcome_changed:true},{case_id:'PENDING_REFUND',previous:{accepted:true,reason:'allowed'},proposed:{accepted:false,reason:'approval limit'},outcome_changed:true}]}]})}))
 vi.stubGlobal('fetch',fetchMock)
 render(<PolicySimulator changeId="c1" revision={1} oldLimit={1000000} newLimit={430000}/>)
 fireEvent.click(screen.getByRole('button',{name:'Explore threshold boundaries'}))
 const region=await screen.findByRole('region',{name:'Decision boundary results'})
 expect(within(region).getAllByText('₹4,300.01')).toHaveLength(2)
 expect(within(region).getByText(/Scroll the table horizontally/)).toBeTruthy()
 expect(within(region).getByText(/4 reference worlds/)).toBeTruthy()
 const body=JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string)
 expect(body.proposed_limit_minor).toBeNull()
 fireEvent.change(screen.getByLabelText('Pending approval interpretation'),{target:{value:'CREATION_POLICY'}})
 expect(screen.queryByRole('region',{name:'Decision boundary results'})).toBeNull()
})

it('renders a visible draft revision summary and its empty run history',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({kind:'CONTRACT_EVOLUTION_HISTORY',
  current_revision:1,limitation:'Bound to revision.',revisions:[{revision:1,created_at:'t1',
   state:'DRAFT',source_hashes:['s1'],old_policy:{approval_limit_minor:1000000,aggregate_cap_minor:2000000},
   new_policy:{approval_limit_minor:430000,aggregate_cap_minor:2000000},
   selected_interpretations:{},contract_hash:null,runs:[]}]})})))
 render(<ContractEvolution changeId="draft"/>)
 const region=screen.getByRole('region',{name:'Contract evolution history'})
 expect(await within(region).findByText('Revision 1 · DRAFT · 0 runs')).toBeTruthy()
 expect((within(region).getByLabelText('Earlier revision') as HTMLSelectElement).value).toBe('1')
 expect(within(region).getAllByText('Contract not approved')).toHaveLength(2)
})
