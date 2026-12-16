import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {TrustGraphView} from '../src/v10_trust_graph'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('shows selected source-backed links and unresolved identities without a second verdict',async()=>{
 const result={kind:'ADVISORY_ASSURANCE_TRUST_GRAPH',release_authority:false,run_id:'run-1',revision:1,current_revision:2,stored_gate_decision:'HOLD',
  nodes:[{id:'feedback:f1',kind:'HUMAN_FEEDBACK',state:'RECORDED',source_record:'semantic_review:f1',label:'AGREE'},
         {id:'contract:c1',kind:'APPROVED_CONTRACT',state:'BOUND',source_record:'change:x:r1',label:'c1'}],
  edges:[{from:'feedback:f1',to:'contract:c1',relationship:'EXPLICITLY_ASSOCIATED',state:'HISTORICAL',source_record:'intent_contract_link:l1',reason:'Operator confirmed earlier revision.'}],
  issues:[{code:'EVIDENCE_ARTIFACT_UNAVAILABLE',source_record:'run:run-1',reason:'No bundle retained.'}],limitation:'Advisory only.'}
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>result}))
 render(<TrustGraphView runId="run-1"/>)
 expect(await screen.findByText(/Revision 1 · historical evidence/)).toBeTruthy()
 expect(screen.getByText(/stored gate HOLD/)).toBeTruthy()
 fireEvent.change(screen.getByLabelText('Inspect retained record'),{target:{value:'feedback:f1'}})
 expect(screen.getByRole('region',{name:'Selected assurance record'})).toBeTruthy()
 expect(screen.getByText(/Operator confirmed earlier revision/)).toBeTruthy()
 expect(screen.getByText(/source intent_contract_link:l1/)).toBeTruthy()
 expect(screen.getByText(/1 missing, conflicting or incomplete relationship/)).toBeTruthy()
})

it('rejects a response that attempts to promote the advisory graph',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>({kind:'ADVISORY_ASSURANCE_TRUST_GRAPH',release_authority:true,nodes:[],edges:[],issues:[]})}))
 render(<TrustGraphView runId="run-1"/>)
 await waitFor(()=>expect(screen.getByRole('alert').textContent).toContain('Incomplete trust graph response'))
})
