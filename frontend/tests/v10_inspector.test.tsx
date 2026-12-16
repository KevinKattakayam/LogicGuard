import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {EvidenceInspector} from '../src/v10_inspector'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

function signedFile(body:unknown){const file=new File([JSON.stringify(body)],'attestation.json',{type:'application/json'})
 return Object.assign(file,{text:async()=>JSON.stringify(body)})}

it('requires a signed file and reports independently supplied bindings without release authority',async()=>{
 const fetcher=vi.fn().mockResolvedValue({ok:true,json:async()=>({kind:'INSPECTION_ONLY_SIGNED_EVIDENCE',release_authority:false,
  trusted_release_eligible:false,schema_valid:true,content_valid:true,signature_valid:true,configured_key_trusted:true,
  expected_signer_match:true,expected_contract_match:false,expected_candidate_match:true,expected_scope_match:true,
  missing_independent_expectations:[],all_supplied_bindings_match:false,stored_decision:'PASS',limitation:'Inspection only.'})})
 vi.stubGlobal('fetch',fetcher)
 render(<EvidenceInspector/>)
 const button=screen.getByRole('button',{name:'Inspect signed evidence'}) as HTMLButtonElement
 expect(button.disabled).toBe(true)
 fireEvent.change(screen.getByLabelText('Signed JSON attestation'),{target:{files:[signedFile({schema_version:1})]}})
 await waitFor(()=>expect(button.disabled).toBe(false))
 fireEvent.change(screen.getByLabelText('Expected contract hash'),{target:{value:'independent-contract'}})
 fireEvent.click(button)
 expect(await screen.findByText('Identity review incomplete or mismatched')).toBeTruthy()
 expect(screen.getByText(/trusted-release eligibility from this inspection:/).textContent).toContain('no')
 const payload=JSON.parse(fetcher.mock.calls[0][1].body)
 expect(payload.expected_contract_hash).toBe('independent-contract')
 expect(payload.expected_signer_key_id).toBeNull()
 fireEvent.change(screen.getByLabelText('Expected contract hash'),{target:{value:'new-expectation'}})
 expect(screen.queryByRole('region',{name:'Evidence inspection result'})).toBeNull()
})

it('rejects malformed local JSON before sending an inspection request',async()=>{
 const fetcher=vi.fn();vi.stubGlobal('fetch',fetcher)
 render(<EvidenceInspector/>)
 const file=Object.assign(new File(['{'],'bad.json'),{text:async()=>'{'})
 fireEvent.change(screen.getByLabelText('Signed JSON attestation'),{target:{files:[file]}})
 expect(await screen.findByRole('alert')).toBeTruthy()
 expect((screen.getByRole('button',{name:'Inspect signed evidence'}) as HTMLButtonElement).disabled).toBe(true)
 expect(fetcher).not.toHaveBeenCalled()
})
