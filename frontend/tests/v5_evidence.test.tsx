import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {VersionEvidenceReview} from '../src/v5_evidence'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('keeps prior-revision evidence separate and refuses semantic comparison across contracts',async()=>{
 const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{calls.push(path)
  const data=path.endsWith('/evidence-applicability')?{release_authority:false,current_revision:2,current_contract_hash:'new-contract',
   limitation:'Prior evidence is not reusable.',runs:[
    {run_id:'new-run',run_revision:2,state:'BOUND_TO_CURRENT_APPROVED_REVISION',reason:'Exact revision and contract match.',scope_id:'BASE_TRANSITION_V1',gate_decision:'HOLD',contract_hash:'new-contract',candidate_manifest_hash:'new-build',identity_state:'AVAILABLE'},
    {run_id:'old-run',run_revision:1,state:'BOUND_TO_PREVIOUS_REVISION',reason:'Prior revision.',scope_id:'BASE_TRANSITION_V1',gate_decision:'PASS',contract_hash:'old-contract',candidate_manifest_hash:'old-build',identity_state:'AVAILABLE'}]}:
   path.endsWith('/review-plan')?{release_authority:false,gate_decision:'HOLD',limitation:'Advisory only.',items:[{priority:2,kind:'REVIEW_REQUIRED_SUBCASE',obligation:'pending',subcase:'above',expected_evidence:'complete observations',recorded_evidence:[],reason:'No retained trace.',supported_action:'Inspect budget.',prerequisites:['approved revision'],revision:2}]}:
   {release_authority:false,semantic_subcase_comparable:false,comparison_reason:'Contract identity differs.',subcase_differences:[],limitation:'No new verdict.',left:{run_id:'new-run',revision:2,contract_hash:'new-contract',scope_id:'BASE_TRANSITION_V1',gate_decision:'HOLD',required_denominator:2,status_counts:{NOT_EVALUATED:1},recorded_observation_rows:0,confirmed_replay_count:0,candidate_manifest_hash:'new-build'},right:{run_id:'old-run',revision:1,contract_hash:'old-contract',scope_id:'BASE_TRANSITION_V1',gate_decision:'PASS',required_denominator:2,status_counts:{SATISFIED:2},recorded_observation_rows:2,confirmed_replay_count:0,candidate_manifest_hash:'old-build'}}
  return {ok:true,json:async()=>data}
 }))
 render(<VersionEvidenceReview changeId="change" runId="new-run"/>)
 const region=screen.getByRole('region',{name:'Version-specific evidence review'})
 expect(await within(region).findByText(/Selected run: bound to current approved revision/)).toBeTruthy()
 expect(within(region).getByText(/No retained trace/)).toBeTruthy()
 fireEvent.change(within(region).getByLabelText('Compare selected run with'),{target:{value:'old-run'}})
 fireEvent.click(within(region).getByRole('button',{name:'Compare recorded evidence'}))
 expect(await within(region).findByText(/Subcase meanings cannot be equated/)).toBeTruthy()
 expect(within(region).queryByText(/recorded subcase differences/)).toBeNull()
 expect(calls).toContain('/api/runs/new-run/compare/old-run')
})
