import {afterEach,expect,it} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {ResearchLab} from '../src/research'
import type {CapabilityCatalog,ExternalCase,FourWorldExamples,MatchedResearch} from '../src/research'

afterEach(cleanup)

it('keeps repeated external observations separate from independent findings and release authority',()=>{
 const catalog={schema_version:1,authoritative:[{id:'BASE_TRANSITION_V1',title:'Base',phase:'V1',access:'AUTHORITATIVE_RUN',summary:'',finding:'',limitation:'',document:'',release_authority:true}],experimental:[],historical:[],unsupported:[],experimental_evidence_release_eligible:false,imported_evidence_release_eligible:false} as CapabilityCatalog
 const externalCase={case_id:'OSCAR_E1_R1_FRESH_ORDER',title:'Repeated cancellation',status:'COMPLETED_UNSIGNED_RESEARCH',release_authority:false,origin:'Owner-run authentic source',execution:{history_records:40,agreeing_replay_pairs:20,manifested_execution_json_files:48,validation_errors:0},semantic_observation:{history:'H3',revision:'A',aggregate_sequence_observed:[7,4,1],aggregate_sequence_expected:[7,4,4],finding_records:2,distinct_scenario_findings:1,classification:'REPRODUCED_AUTHOR_DERIVED_SEMANTIC_VIOLATION_CANDIDATE'},controls:[{history:'H3',result:'B, C0 and C preserved four units for order B'}],limitations:['No LogicGuard detection result'],local_digest_checks:{execution_summary:true},local_digest_note:'Hashes are not attestation'} as ExternalCase
 render(<ResearchLab catalog={catalog} externalCase={externalCase} fourWorld={null} matched={null} loading={false} onInteraction={()=>{}}/>)
 const section=screen.getByRole('region',{name:'Oscar external research case'})
 expect(within(section).getByText(/1 candidate finding · 2 repeat observations/)).toBeTruthy()
 expect(within(section).getByText('No release authority')).toBeTruthy()
 const rows=within(section).getAllByRole('row')
 expect(within(rows[3]).getAllByRole('cell').map(x=>x.textContent)).toEqual(['After second cancellation','4','1'])
 expect(within(section).getByText(/No LogicGuard detection result/)).toBeTruthy()
 fireEvent.click(within(section).getByText('Control outcomes by revision'))
 expect(within(section).getByText(/B, C0 and C preserved four units for order B/)).toBeTruthy()
})

it('shows independent property disagreement even when updated reference and target agree',()=>{
 const catalog={schema_version:1,authoritative:[],experimental:[],historical:[],unsupported:[],experimental_evidence_release_eligible:false,imported_evidence_release_eligible:false} as CapabilityCatalog
 const observation={accepted:true,reason:'APPROVED',records:[{refund_id:'r1',status:'APPROVED'}],ledger:[]}
 const violated={status:'VIOLATED',source_clause:'REJECTED_TERMINAL',violations:['REJECTED_TERMINAL']}
 const satisfied={status:'SATISFIED',source_clause:'REJECTED_TERMINAL',violations:[]}
 const fourWorld={schema_version:1,release_authority:false,origin:'Synthetic retained',source_artifact:'raw.json',source_sha256:'abc',limitation:'Author-derived',cases:[{case_id:'refund_shared',configuration:'refund_dev',findings:['SHARED_SEMANTIC_VIOLATION'],coverage:{change_exercised:true},operations:[{kind:'REJECT',operation_id:'o1',amount_minor:null},{kind:'ACTIVATE',operation_id:'o2',amount_minor:null},{kind:'APPROVE',operation_id:'o3',amount_minor:null}],worlds:{previous_reference:{final_observation:observation,property:satisfied},previous_target:{final_observation:observation,property:satisfied},updated_reference:{final_observation:observation,property:violated},updated_target:{final_observation:observation,property:violated}}}]} as FourWorldExamples
 render(<ResearchLab catalog={catalog} externalCase={null} fourWorld={fourWorld} matched={null} loading={false} onInteraction={()=>{}}/>)
 const section=screen.getByRole('region',{name:'Four-world relational research'})
 const rows=within(section).getAllByRole('row')
 expect(rows).toHaveLength(5)
 expect(within(rows[3]).getByText(/VIOLATED · REJECTED_TERMINAL/)).toBeTruthy()
 expect(within(rows[4]).getByText(/VIOLATED · REJECTED_TERMINAL/)).toBeTruthy()
 expect(within(section).getByText(/New-policy final decisions agree/)).toBeTruthy()
 expect(within(section).getByText(/agreement alone does not establish correct business behavior/)).toBeTruthy()
 expect(within(section).getByText('No release authority')).toBeTruthy()
})

it('keeps audited unresolved controls separate from accepted controls and changes budget rows',()=>{
 const catalog={schema_version:1,authoritative:[],experimental:[],historical:[],unsupported:[],experimental_evidence_release_eligible:false,imported_evidence_release_eligible:false} as CapabilityCatalog
 const selector={positive_seed_runs:8,positive_finding_recognized:6,control_seed_runs:4,control_change_recognized:4,histories:20,candidate_operations:164,reference_operations:164}
 const matched={schema_version:1,release_authority:false,origin:'Same-author synthetic cases',protocol_sha256:'p',primary_sha256:'a',comparison_sha256:'b',supplement_sha256:'c',target_fault_rows:16,correct_target_rows:24,selection:{delta_directed:{'1':{...selector,positive_finding_recognized:4,histories:12},'3':selector,'6':{...selector,positive_finding_recognized:8,histories:23}},seeded_random:{'1':{...selector,positive_seed_runs:24,positive_finding_recognized:2,control_seed_runs:12,control_change_recognized:2,histories:36},'3':{...selector,positive_seed_runs:24,positive_finding_recognized:10,control_seed_runs:12,control_change_recognized:6,histories:92},'6':{...selector,positive_seed_runs:24,positive_finding_recognized:24,control_seed_runs:12,control_change_recognized:12,histories:128}}},oracles:{oracle_audited_relational:{true_positives:16,false_negatives:0,positive_unresolved:0,true_negatives:12,false_positives:0,negative_unresolved:12}},response_ablation:{all_final_states_equal_without_response:true,old_final_response:{accepted:false,reason:'INVALID_STATE'},updated_final_response:{accepted:true,reason:'COMPLETED'},property_v2_updated_target:{status:'SATISFIED'},strict_v3:{status:'VIOLATED',violations:['COMPLETE_UNAUTHORIZED_RESPONSE']},idempotent_alternative_v3:{status:'SATISFIED'},fresh_replay_confirmed:true},specification_mutation_budget_3:{fixed:{seed_runs:6,distinguished:4,unresolved_within_budget:2,reference_operations:76,information_condition:['EQUAL_INFORMATION']}},limitations:['Author-created labels']} as MatchedResearch
 render(<ResearchLab catalog={catalog} externalCase={null} fourWorld={null} matched={matched} loading={false} onInteraction={()=>{}}/>)
 const region=screen.getByRole('region',{name:'Matched synthetic comparison'})
 expect(within(region).getByText('12/24')).toBeTruthy()
 expect(within(region).getByText(/zero false positives on these authored cases does not mean all correct controls were accepted/)).toBeTruthy()
 const select=within(region).getByLabelText('History budget') as HTMLSelectElement
 expect(select.value).toBe('3')
 fireEvent.change(select,{target:{value:'6'}})
 expect(within(region).getByText('8/8 case runs')).toBeTruthy()
 expect(within(region).getByText('24/24 seed-runs')).toBeTruthy()
})
