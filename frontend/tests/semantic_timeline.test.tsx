import {afterEach,expect,it} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {SemanticEvidenceTimeline} from '../src/semantic_timeline'
import type {Details,Finding,Operation} from '../src/types'

afterEach(cleanup)

const operations:Operation[]=[
 {kind:'CREATE',operation_id:'o1',account_id:'a1',refund_id:'r1',amount_minor:430001,actor_role:null},
 {kind:'APPROVE',operation_id:'o2',account_id:'a1',refund_id:'r1',amount_minor:null,actor_role:'approver'},
]
const created={accepted:true,reason:'CREATED',records:[{account_id:'a1',refund_id:'r1',status:'PENDING'}],ledger:[],provenance:{}}
const denied={accepted:false,reason:'APPROVAL_LIMIT',records:[{account_id:'a1',refund_id:'r1',status:'PENDING'}],ledger:[],provenance:{}}
const finding:Finding={obligation_id:'pending',rule_ids:['pending'],operations,activation_index:1,
 reproduction_status:'CONFIRMED',candidate_id:'candidate',contract_hash:'contract',fixture_id:'fixture',
 discrepancy:{fingerprint:'fingerprint',classification:'SEMANTIC_DISCREPANCY',operation_index:1,
  affected_fields:['records'],expected:denied,actual:created}}
const details:Details={schema_version:1,content_hash:'hash',contract_hash:'contract',candidate_id:'candidate',
 approval:null,findings:[],reductions:[],diagnoses:[],executions:[{plan:{operations,activation_index:1,
  trace_id:'trace',obligation_id:'pending'},result:{expected:[created,denied],actual:[created,null],
   status:'INCOMPLETE',discrepancies:[]}}]}

it('shows recorded before and after state and calls a missing step observation missing',()=>{
 render(<SemanticEvidenceTimeline finding={finding} details={details}/>)
 fireEvent.click(screen.getByText('Step-by-step state and decisions'))
 expect(screen.getByText('Initial fixture state not repeated')).toBeTruthy()
 expect(screen.getAllByText(/a1\/r1: PENDING · 0 ledger entries/).length).toBeGreaterThan(1)
 expect(screen.getByText('Denied · APPROVAL_LIMIT')).toBeTruthy()
 expect(screen.getAllByText('Observation missing').length).toBeGreaterThan(0)
})

it('does not attach step evidence from another typed trace',()=>{
 const changed:Finding={...finding,operations:[{...operations[0],amount_minor:430002},operations[1]]}
 render(<SemanticEvidenceTimeline finding={changed} details={details}/>)
 expect(screen.getByText(/Step observations are unavailable for this finding/)).toBeTruthy()
})
