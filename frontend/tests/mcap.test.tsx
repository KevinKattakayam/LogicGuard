import {afterEach,expect,it,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {ClarificationPanel} from '../src/mcap'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('retains feedback input and permits retry after a rejected API request',async()=>{
 const catalogue={kind:'EXPERIMENTAL_MCAP',domain:'SYNTHETIC_REFUND',release_authority:false,candidate_executed:false,
  catalogue_identity:'a'.repeat(64),interpretations:[{id:'active',assumptions:{pending:'ACTIVE_POLICY'}},{id:'creation',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[],questions:[{id:'pending',answers:{active:'ACTIVE_POLICY',creation:'CREATION_POLICY'}}],outcome_groups:[],
  planning:{status:'OPTIMAL_WITHIN_CATALOGUE',minimum_question_ids:['pending'],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[],subsets_examined:2,subset_budget:255,baselines:{original_order:['pending'],fixed_relevant:['pending'],greedy_new_pairs:['pending']}},observable_fields:[],limitation:'Reference only.'}
 let attempts=0
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async (url:string,init?:RequestInit)=>{
  if(url.includes('/semantic-reviews')&&init?.method==='POST'&&++attempts===1)
   return {ok:false,status:409,json:async()=>({code:'STALE_REVISION',message:'Revision changed'})}
  return {ok:true,json:async()=>url.includes('/semantic-reviews')?{records:[]}:catalogue}
 }))
 render(<ClarificationPanel path="/changes/change/mcap?revision=1" title="Outcome sensitivity" changeId="change" revision={1}/> )
 fireEvent.click(screen.getByRole('button',{name:'Compare interpretations'}))
 const panel=await screen.findByRole('region',{name:'Counterfactual and human review'})
 fireEvent.change(within(panel).getByLabelText('Original interpretation'),{target:{value:'active'}})
 fireEvent.change(within(panel).getByLabelText('Question'),{target:{value:'pending'}})
 const rationale=within(panel).getByLabelText('Rationale') as HTMLTextAreaElement
 fireEvent.change(rationale,{target:{value:'Needs review'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(within(panel).getByRole('alert').textContent).toContain('Revision changed'))
 expect(rationale.value).toBe('Needs review')
 expect(within(panel).getByRole('button',{name:'Record feedback'}).hasAttribute('disabled')).toBe(false)
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(within(panel).getByText('Advisory feedback recorded for revision 1.')).toBeTruthy())
 expect(attempts).toBe(2)
})

it('holds feedback fields while a request is pending and records the next rationale intact',async()=>{
 const catalogue={kind:'EXPERIMENTAL_MCAP',domain:'SYNTHETIC_REFUND',release_authority:false,candidate_executed:false,
  catalogue_identity:'a'.repeat(64),interpretations:[{id:'active',assumptions:{pending:'ACTIVE_POLICY'}},{id:'creation',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[{case_id:'PENDING',classification:'INTERPRETATION_DEPENDENT',outcomes:{active:[true,'OK'],creation:[false,'LIMIT']}}],
  questions:[{id:'pending',answers:{active:'ACTIVE_POLICY',creation:'CREATION_POLICY'}}],outcome_groups:[],
  planning:{status:'OPTIMAL_WITHIN_CATALOGUE',minimum_question_ids:['pending'],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[],subsets_examined:2,subset_budget:255,baselines:{original_order:['pending'],fixed_relevant:['pending'],greedy_new_pairs:['pending']}},observable_fields:['accepted'],limitation:'Reference only.'}
 let releaseFirst:()=>void=()=>{}
 const pending=new Promise<void>(resolve=>{releaseFirst=resolve})
 const posted:string[]=[]
 const fetchMock=vi.fn().mockImplementation(async (url:string,init?:RequestInit)=>{
  if(url.includes('/semantic-reviews')&&init?.method==='POST'){
   posted.push(JSON.parse(init.body as string).rationale)
   if(posted.length===1)await pending
  }
  return {ok:true,json:async()=>url.includes('/semantic-reviews')?{records:[]}:catalogue}
 })
 vi.stubGlobal('fetch',fetchMock)
 render(<ClarificationPanel path="/changes/change/mcap?revision=1" title="Outcome sensitivity" changeId="change" revision={1}/> )
 fireEvent.click(screen.getByRole('button',{name:'Compare interpretations'}))
 const panel=await screen.findByRole('region',{name:'Counterfactual and human review'})
 expect(within(panel).getByRole('button',{name:'Record feedback'}).hasAttribute('disabled')).toBe(true)
 fireEvent.change(within(panel).getByLabelText('Original interpretation'),{target:{value:'active'}})
 fireEvent.change(within(panel).getByLabelText('Question'),{target:{value:'pending'}})
 const rationale=within(panel).getByLabelText('Rationale') as HTMLTextAreaElement
 fireEvent.change(rationale,{target:{value:'First uncertainty'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(within(panel).getByRole('button',{name:'Recording feedback…'}).hasAttribute('disabled')).toBe(true))
 expect(rationale.disabled).toBe(true)
 await act(async()=>{releaseFirst()})
 await waitFor(()=>expect(within(panel).getByText('Advisory feedback recorded for revision 1.')).toBeTruthy())
 expect(rationale.disabled).toBe(false)
 fireEvent.change(rationale,{target:{value:'Second agreement'}})
 fireEvent.change(within(panel).getByLabelText('Response'),{target:{value:'AGREE'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(posted).toEqual(['First uncertainty','Second agreement']))
 await waitFor(()=>expect(within(panel).getByText('Advisory feedback recorded for revision 1.')).toBeTruthy())
 fireEvent.change(rationale,{target:{value:'Third disagreement'}})
 fireEvent.change(within(panel).getByLabelText('Response'),{target:{value:'DISAGREE'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(posted).toEqual(['First uncertainty','Second agreement','Third disagreement']))
})

it('requires a separate explicit click to associate matching feedback with an approved clause',async()=>{
 const catalogue={kind:'EXPERIMENTAL_MCAP',domain:'SYNTHETIC_REFUND',release_authority:false,candidate_executed:false,
  catalogue_identity:'a'.repeat(64),interpretations:[{id:'refund:active:preserve',assumptions:{pending:'ACTIVE_POLICY'}},{id:'refund:creation:preserve',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[{case_id:'PENDING',classification:'INTERPRETATION_DEPENDENT',outcomes:{'refund:active:preserve':[true,'OK'],'refund:creation:preserve':[false,'LIMIT']}}],
  questions:[{id:'pending',answers:{'refund:active:preserve':'ACTIVE_POLICY','refund:creation:preserve':'CREATION_POLICY'}}],outcome_groups:[],
  planning:{status:'OPTIMAL_WITHIN_CATALOGUE',minimum_question_ids:['pending'],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[],subsets_examined:2,subset_budget:255,baselines:{original_order:['pending'],fixed_relevant:['pending'],greedy_new_pairs:['pending']}},observable_fields:['accepted'],limitation:'Reference only.'}
 const feedback=[{id:'f'.repeat(32),revision:1,interpretation_id:'refund:active:preserve',question_id:'pending',answer:'ACTIVE_POLICY',stance:'AGREE',rationale:'Reviewed.',principal:'local-operator',created_at:'now'}]
 const change={revision:1,state:'APPROVED',approval:{contract_hash:'contract',approval_event_id:'event'},contract:{clauses:[{subject:'pending',rule:'ACTIVE_POLICY'}]}}
 const fetchMock=vi.fn().mockImplementation(async (url:string,options?:RequestInit)=>({ok:true,json:async()=>options?.method==='POST'?{id:'link'}:url.includes('/semantic-reviews')?{records:feedback}:url.includes('/intent-contract-links')?{records:[]}:url.endsWith('/changes/change')?change:catalogue}))
 vi.stubGlobal('fetch',fetchMock)
 render(<ClarificationPanel path="/changes/change/mcap?revision=1" title="Outcome sensitivity" changeId="change" revision={1}/> )
 fireEvent.click(screen.getByRole('button',{name:'Compare interpretations'}))
 const panel=await screen.findByRole('region',{name:'Counterfactual and human review'})
 fireEvent.click(within(panel).getByRole('button',{name:'Inspect contract associations'}))
 await waitFor(()=>expect(within(panel).getByRole('button',{name:'Confirm contract association'})).toBeTruthy())
 expect(fetchMock.mock.calls.some(call=>call[1]?.method==='POST')).toBe(false)
 fireEvent.click(within(panel).getByRole('button',{name:'Confirm contract association'}))
 await waitFor(()=>expect(fetchMock.mock.calls.some(call=>call[1]?.method==='POST')).toBe(true))
 const body=JSON.parse(fetchMock.mock.calls.find(call=>call[1]?.method==='POST')?.[1]?.body as string)
 expect(body).toMatchObject({revision:1,feedback_id:'f'.repeat(32),contract_hash:'contract',relation:'CONFIRM'})
})

it('loads reference outcomes on request and preserves uncertainty and authority labels',async()=>{
 const response={kind:'EXPERIMENTAL_MCAP',domain:'SYNTHETIC_REFUND',release_authority:false,candidate_executed:false,
  catalogue_identity:'abc123',interpretations:[{id:'active',assumptions:{pending:'ACTIVE_POLICY'}},{id:'creation',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[{case_id:'PENDING_AT_ACTIVATION',classification:'INTERPRETATION_DEPENDENT',outcomes:{active:[false,'APPROVAL_LIMIT'],creation:[true,'APPROVED']}},
         {case_id:'UNOBSERVED',classification:'INSUFFICIENT_INFORMATION',outcomes:{active:null,creation:[true,'APPROVED']}}],
  questions:[{id:'pending',answers:{active:'ACTIVE_POLICY',creation:'CREATION_POLICY'}}],outcome_groups:[],
  planning:{status:'INCOMPLETE_OBSERVATIONS',minimum_question_ids:null,tied_minimum_set_count:null,relevant_pair_count:0,unresolved_pairs:[],subsets_examined:0,subset_budget:255,baselines:{original_order:null,fixed_relevant:null,greedy_new_pairs:null}},
  observable_fields:['accepted','reason'],limitation:'Finite reference examples only.'}
 const fetchMock=vi.fn().mockResolvedValue({ok:true,json:async()=>response})
 vi.stubGlobal('fetch',fetchMock)
 render(<ClarificationPanel path="/changes/change/mcap?revision=3" title="Outcome sensitivity and clarification"/>)
 const panel=screen.getByRole('region',{name:'Outcome sensitivity and clarification'})
 expect(within(panel).getByText('No comparison has been requested for this revision.')).toBeTruthy()
 expect(fetchMock).not.toHaveBeenCalled()
 fireEvent.click(within(panel).getByRole('button',{name:'Compare interpretations'}))
 await waitFor(()=>expect(fetchMock).toHaveBeenCalledTimes(1))
 expect(fetchMock.mock.calls[0][0]).toBe('/api/changes/change/mcap?revision=3')
 expect(within(panel).getByText('Observation missing')).toBeTruthy()
 expect(within(panel).getByText('Denied · APPROVAL_LIMIT')).toBeTruthy()
 expect(within(panel).getAllByText('Allowed · APPROVED').length).toBe(2)
 expect(within(panel).getByText('The declared budget or available observations did not establish a sufficient set.')).toBeTruthy()
 expect(within(panel).getByText('Advisory only')).toBeTruthy()
 expect(within(panel).getByText(/No candidate executed/)).toBeTruthy()
 const tableRegion=within(panel).getByRole('region',{name:'Interpretation outcome comparison'})
 expect(tableRegion.getAttribute('tabindex')).toBe('0')
 expect(within(panel).getByText(/Scroll the comparison within this panel/)).toBeTruthy()
})

it('reports an API error without showing a fabricated clarification result',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:503,json:async()=>({code:'UNAVAILABLE',message:'Reference unavailable'})}))
 render(<ClarificationPanel path="/platform/research-cases/mcap-subscription" title="Subscription interpretation sensitivity"/>)
 const panel=screen.getByRole('region',{name:'Subscription interpretation sensitivity'})
 fireEvent.click(within(panel).getByRole('button',{name:'Compare interpretations'}))
 await waitFor(()=>expect(within(panel).getByRole('alert').textContent).toContain('Reference unavailable'))
 expect(within(panel).queryByText(/Minimum within this catalogue/)).toBeNull()
})

it('does not call a partial clarification set sufficient',async()=>{
 const response={release_authority:false,candidate_executed:false,catalogue_identity:'hash',
  interpretations:[{id:'a',assumptions:{pending:'ACTIVE_POLICY'}},{id:'b',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[{case_id:'CASE',classification:'INTERPRETATION_DEPENDENT',outcomes:{a:[true,'APPROVED'],b:[false,'APPROVAL_LIMIT']}}],
  questions:[],outcome_groups:[],observable_fields:['accepted','reason'],limitation:'Finite only.',
  planning:{status:'UNRESOLVED_DISTINCTION',minimum_question_ids:[],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[['a','b']],subsets_examined:1,subset_budget:255,baselines:{original_order:[],fixed_relevant:[],greedy_new_pairs:[]}}}
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>response}))
 render(<ClarificationPanel path="/changes/one/mcap?revision=1" title="Outcome sensitivity and clarification"/>)
 const panel=screen.getByRole('region',{name:'Outcome sensitivity and clarification'})
 fireEvent.click(within(panel).getByRole('button',{name:'Compare interpretations'}))
 await waitFor(()=>expect(within(panel).getByText(/No sufficient question set exists/)).toBeTruthy())
 expect(within(panel).queryByText(/Minimum within this catalogue/)).toBeNull()
})

it('shows a reference-only counterfactual and records revision-bound advisory feedback',async()=>{
 const catalogue={kind:'EXPERIMENTAL_MCAP',domain:'SYNTHETIC_REFUND',release_authority:false,candidate_executed:false,
  catalogue_identity:'a'.repeat(64),interpretations:[{id:'refund:active:preserve',assumptions:{pending:'ACTIVE_POLICY'}},{id:'refund:creation:preserve',assumptions:{pending:'CREATION_POLICY'}}],
  cases:[{case_id:'PENDING',classification:'INTERPRETATION_DEPENDENT',outcomes:{'refund:active:preserve':[false,'LIMIT'],'refund:creation:preserve':[true,'APPROVED']}}],
  questions:[{id:'pending',answers:{'refund:active:preserve':'ACTIVE_POLICY','refund:creation:preserve':'CREATION_POLICY'}}],
  outcome_groups:[],planning:{status:'OPTIMAL_WITHIN_CATALOGUE',minimum_question_ids:['pending'],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[],subsets_examined:2,subset_budget:255,baselines:{original_order:['pending'],fixed_relevant:['pending'],greedy_new_pairs:['pending']}},
  observable_fields:['accepted','reason'],limitation:'Finite reference examples only.'}
 const fetchMock=vi.fn().mockImplementation(async (url:string,init?:RequestInit)=>({ok:true,json:async()=>{
  if(url.includes('/counterfactual'))return {changed_assumption:'pending',original_interpretation:'refund:active:preserve',alternative_interpretation:'refund:creation:preserve',cases:[{case_id:'PENDING',classification:'INTERPRETATION_DEPENDENT',original_expectation:[false,'LIMIT'],alternative_expectation:[true,'APPROVED']}],limitation:'Reference expectations only.'}
  if(url.includes('/semantic-reviews')&&init?.method==='POST')return {id:'feedback-1'}
  if(url.includes('/semantic-reviews'))return {records:[{id:'feedback-1',revision:2,interpretation_id:'refund:active:preserve',question_id:'pending',answer:'ACTIVE_POLICY',stance:'UNCERTAIN',rationale:'Needs owner review',principal:'local-operator'}]}
  return catalogue}}))
 vi.stubGlobal('fetch',fetchMock)
 render(<ClarificationPanel path="/changes/change/mcap?revision=2" title="Outcome sensitivity" changeId="change" revision={2}/> )
 fireEvent.click(screen.getByRole('button',{name:'Compare interpretations'}))
 const panel=await screen.findByRole('region',{name:'Counterfactual and human review'})
 const selects=within(panel).getAllByRole('combobox')
 fireEvent.change(selects[0],{target:{value:'refund:active:preserve'}})
 fireEvent.change(selects[1],{target:{value:'refund:creation:preserve'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Compare expectations'}))
 await waitFor(()=>expect(within(panel).getByText('Reference expectations only.')).toBeTruthy())
 fireEvent.change(selects[2],{target:{value:'pending'}})
 fireEvent.change(within(panel).getByPlaceholderText('Explain your review of this interpretation'),{target:{value:'Needs owner review'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Record feedback'}))
 await waitFor(()=>expect(fetchMock.mock.calls.some(call=>call[1]?.method==='POST')).toBe(true))
 const posted=fetchMock.mock.calls.find(call=>call[1]?.method==='POST')
 expect(JSON.parse(posted?.[1]?.body as string).revision).toBe(2)
 expect(JSON.parse(posted?.[1]?.body as string).catalogue_identity).toBe('a'.repeat(64))
 await waitFor(()=>expect(within(panel).getByText(/Needs owner review/)).toBeTruthy())
 expect(within(panel).getByText(/Feedback does not approve a contract/)).toBeTruthy()
})

it('compares subscription reference interpretations without offering approval feedback',async()=>{
 const catalogue={kind:'EXPERIMENTAL_MCAP',domain:'EXPERIMENTAL_SUBSCRIPTION_REFERENCE_ONLY',release_authority:false,candidate_executed:false,catalogue_identity:'h',
  interpretations:[{id:'subscription:ACTIVE_POLICY',assumptions:{existing:'ACTIVE_POLICY'}},{id:'subscription:CREATION_POLICY',assumptions:{existing:'CREATION_POLICY'}}],
  cases:[{case_id:'EDGE',classification:'INTERPRETATION_DEPENDENT',outcomes:{'subscription:ACTIVE_POLICY':['DENY'],'subscription:CREATION_POLICY':['ALLOW']}}],questions:[],outcome_groups:[],
  planning:{status:'UNRESOLVED_DISTINCTION',minimum_question_ids:[],tied_minimum_set_count:1,relevant_pair_count:1,unresolved_pairs:[['a','b']],subsets_examined:1,subset_budget:255,baselines:{original_order:[],fixed_relevant:[],greedy_new_pairs:[]}},observable_fields:['decision'],limitation:'Reference only.'}
 const fetchMock=vi.fn().mockImplementation(async (url:string)=>({ok:true,json:async()=>url.includes('/counterfactual')?{changed_assumption:'existing',cases:[{case_id:'EDGE',classification:'INTERPRETATION_DEPENDENT',original_expectation:['DENY'],alternative_expectation:['ALLOW']}],limitation:'Reference only.'}:catalogue}))
 vi.stubGlobal('fetch',fetchMock)
 render(<ClarificationPanel path="/platform/research-cases/mcap-subscription" title="Subscription interpretation sensitivity"/>)
 fireEvent.click(screen.getByRole('button',{name:'Compare interpretations'}))
 const panel=await screen.findByRole('region',{name:'Counterfactual and human review'})
 const selects=within(panel).getAllByRole('combobox')
 fireEvent.change(selects[0],{target:{value:'subscription:ACTIVE_POLICY'}})
 fireEvent.change(selects[1],{target:{value:'subscription:CREATION_POLICY'}})
 fireEvent.click(within(panel).getByRole('button',{name:'Compare expectations'}))
 await waitFor(()=>expect(fetchMock.mock.calls.some(call=>String(call[0]).includes('/mcap-subscription/counterfactual?'))).toBe(true))
 expect(within(panel).queryByRole('button',{name:'Record feedback'})).toBeNull()
})
