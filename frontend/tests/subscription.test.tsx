import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {SubscriptionComparison} from '../src/research'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('rejects unsupported inputs before a request and keeps reference results non-authoritative',async()=>{
 const fetchMock=vi.fn().mockResolvedValue({ok:true,json:async()=>({schema_version:1,scope:'EXPERIMENTAL_SUBSCRIPTION_REFERENCE_V1',release_authority:false,candidate_executed:false,previous_policy:{version:'previous',grace_days:7},proposed_policy:{version:'proposed',grace_days:2},previous_policy_identity:'old-hash',proposed_policy_identity:'new-hash',case_count:1,reference_operation_count:6,cases:[{case_id:'EXISTING_OUTSIDE_NEW_GRACE',interpretation:'ACTIVE_POLICY',operations:[{kind:'CREATE',day:0},{kind:'ACTIVATE',day:11},{kind:'CHECK',day:13}],previous:{steps:[],final:{decision:'ALLOW',reason:'ENTITLED'}},proposed:{steps:[],final:{decision:'DENY',reason:'GRACE_ENDED'}},classification:'CHANGED'}],limitations:['Reference only; no candidate']})})
 vi.stubGlobal('fetch',fetchMock)
 render(<SubscriptionComparison/>)
 const region=screen.getByRole('region',{name:'Experimental subscription policy comparison'})
 fireEvent.change(within(region).getByLabelText('Proposed grace days'),{target:{value:'31'}})
 fireEvent.click(within(region).getByRole('button',{name:'Compare reference outcomes'}))
 expect(within(region).getByRole('alert').textContent).toContain('0 through 30')
 expect(fetchMock).not.toHaveBeenCalled()
 fireEvent.change(within(region).getByLabelText('Proposed grace days'),{target:{value:'2'}})
 fireEvent.click(within(region).getByRole('button',{name:'Compare reference outcomes'}))
 await waitFor(()=>expect(fetchMock).toHaveBeenCalledTimes(1))
 expect(String(fetchMock.mock.calls[0][0])).toContain('existing_rule=ACTIVE_POLICY')
 expect(within(region).getByText('Reference only; no candidate')).toBeTruthy()
 expect(within(region).getByText('No release authority')).toBeTruthy()
 const row=within(region).getAllByRole('row')[1]
 expect(within(row).getAllByRole('cell').map(x=>x.textContent)).toEqual(['ALLOW · ENTITLED','DENY · GRACE_ENDED','changed'])
})
