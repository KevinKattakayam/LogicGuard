import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,render,screen,within} from '@testing-library/react'
import {PolicyImpactExplorer,ReleaseReview} from '../src/v3_review'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

function respond(value:unknown){
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>value})))
}

it('links validated policy differences to supported obligations without claiming verification',async()=>{
 respond({schema_version:1,kind:'POLICY_IMPACT_REVIEW',change_id:'change',revision:1,
  differences:[{field:'approval_limit_minor',old:1000000,new:430000,direction:'DECREASE',
   obligations:['pending'],relationship:'SUPPORTED_CONTRACT_FIELD'}],
  protected_rules:['NO_DUPLICATE_PAYOUT'],approval_state:'NEEDS_CLARIFICATION',approved_contract_hash:null,
  analysis_mode:'offline',limitation:'Experiments are reference simulations, not candidate verification.'})
 render(<PolicyImpactExplorer changeId="change"/>)
 const region=screen.getByRole('region',{name:'Business policy impact'})
 expect(await within(region).findByText(/₹10,000.00 → ₹4,300.00/)).toBeTruthy()
 expect(within(region).getByText(/Related obligations: pending/)).toBeTruthy()
 expect(within(region).getByText(/Interpretations remain proposed/)).toBeTruthy()
})

it('shows a copied HOLD verdict, missing subcase and unsigned export',async()=>{
 respond({schema_version:1,kind:'UNSIGNED_REVIEW_SUMMARY',release_authority:false,run_id:'run',change_id:'change',revision:2,
  business_change:'Lower approval limit',old_policy_version:'old',new_policy_version:'new',
  approval_state:'APPROVED',approved_contract_hash:'contract',approval_binding_matches:true,
  scope_id:'BASE_TRANSITION_V1',candidate_manifest_hash:'candidate',lifecycle:'COMPLETED',
  gate_decision:'HOLD',gate_reason_codes:['REQUIRED_EVIDENCE_INCOMPLETE'],
  coverage:[{source:'BASE',obligation:'pending',subcase:'above',status:'NOT_EVALUATED',
   reason:'no retained subcase record',trace_ids:[],finding_fingerprints:[]}],
  gaps:[{code:'REQUIRED_EVIDENCE_GAP',obligation:'pending',subcase:'above',
   explanation:'no retained subcase record',next_step:'Inspect the linked trace.'}],
  confirmed_findings:[],has_signed_attestation:false,has_evidence_bundle:false,
  limitation:'This is not a new gate decision.'})
 render(<ReleaseReview runId="run"/>)
 const region=screen.getByRole('region',{name:'Unified release review'})
 expect(await within(region).findByText('HOLD')).toBeTruthy()
 expect(within(region).getByText(/1 incomplete or unevaluated/)).toBeTruthy()
 expect(within(region).getAllByText(/no retained subcase record/).length).toBeGreaterThan(0)
 expect(within(region).getByRole('link',{name:'Download unsigned review JSON'}).getAttribute('href'))
  .toBe('/api/runs/run/review/export')
})

it('reports an incomplete review payload instead of crashing the workspace',async()=>{
 respond({gate_decision:'PASS'})
 render(<ReleaseReview runId="run"/>)
 expect(await screen.findByRole('alert')).toHaveProperty('textContent','Review unavailable: Error: Incomplete review response')
})

it('does not call an unfinished run a contract mismatch',async()=>{
 respond({schema_version:1,kind:'UNSIGNED_REVIEW_SUMMARY',release_authority:false,run_id:'run',change_id:'change',revision:2,
  business_change:'Change',old_policy_version:'old',new_policy_version:'new',approval_state:'APPROVED',
  approved_contract_hash:'contract',approval_binding_matches:false,scope_id:'BASE_TRANSITION_V1',
  candidate_manifest_hash:null,lifecycle:'RUNNING',gate_decision:null,gate_reason_codes:[],coverage:[],
  gaps:[],confirmed_findings:[],has_signed_attestation:false,has_evidence_bundle:false,limitation:'Bounded review.'})
 render(<ReleaseReview runId="run"/>)
 expect(await screen.findByText('Contract binding awaits a completed gate report.')).toBeTruthy()
 expect(screen.queryByText('Approval binding missing or does not match this run.')).toBeNull()
})
