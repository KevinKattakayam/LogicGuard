"""Manually reasoned local adapter and independent target regressions."""
from hashlib import sha256
from pathlib import Path
from threading import Event
import httpx
import pytest
from backend.app.contracts.models import TransitionContract,TypedOperation
from backend.app.planner.synthesis import synthesize
from backend.app.verification.engine import execute as native_execute
from backend.app.experimental.external_adapter.adapter import (
    AdapterConfig,AdapterFailure,InProcessClient,LocalRestAdapter)
from backend.app.experimental.external_adapter.target import create_app
from backend.app.experimental.external_adapter.runner import run_plan,replay


def fixture():
    contract=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    config=AdapterConfig(contract_hash=contract.authority_hash(),target_build_sha256=sha256(
        Path('backend/app/experimental/external_adapter/target.py').read_bytes()).hexdigest())
    return contract,config


def plan_for(contract,name):
    return next(p for p in synthesize(contract) if p.obligation_id.endswith(':'+name))


def adapter_for(contract,config,fault=None,client=None,cancel=None):
    return LocalRestAdapter(contract,config,client or InProcessClient(create_app(contract,fault=fault)),cancel=cancel)


def test_correct_target_portability_on_all_original_directed_plans():
    contract,config=fixture();adapter=adapter_for(contract,config)
    for plan in synthesize(contract):
        native=native_execute(contract,plan)
        external=run_plan(contract,plan,adapter)
        assert native.status=='COMPLETE' and not native.discrepancies
        assert external.status=='MATCH' and external.expected==external.actual==native.actual
        assert not external.signed_release_authority


@pytest.mark.parametrize('fault,obligation,reason',[
    ('stale_pending','pending','APPROVAL_LIMIT'),
    ('duplicate_retry','retry','ALREADY_PAID'),
    ('aggregate_bypass','aggregate','AGGREGATE_CAP'),
    ('reopen_rejected','rejected','INVALID_STATE'),
])
def test_distinct_faults_have_reference_effects_and_fresh_reset_replay(fault,obligation,reason):
    contract,config=fixture();plan=plan_for(contract,obligation)
    target=adapter_for(contract,config,fault=fault)
    result=run_plan(contract,plan,target)
    assert result.status=='DISCREPANCY' and result.expected[result.first_discrepancy_index].reason==reason
    assert result.expected[result.first_discrepancy_index]!=result.actual[result.first_discrepancy_index]
    assert replay(contract,plan,target,result).status=='CONFIRMED'


class BrokenClient:
    def __init__(self,wrapped,mode):self.wrapped,self.mode,self.final_reads=wrapped,mode,0
    def request(self,method,path,**kwargs):
        if self.mode=='timeout':raise TimeoutError('synthetic timeout')
        if self.mode=='redirect':return httpx.Response(302,headers={'location':'https://example.invalid'})
        if self.mode=='stale_reset' and path.endswith('/reset'):
            return httpx.Response(200,json={'fixture_id':'empty-v1','target_version':'independent-memory-rest-v1'})
        response=self.wrapped.request(method,path,**kwargs)
        if self.mode=='reset' and path.endswith('/reset'):
            return httpx.Response(200,json={'fixture_id':'wrong','target_version':'independent-memory-rest-v1'})
        if self.mode=='oversize' and path.startswith('/v1/operations/'):
            return httpx.Response(200,content=b'x'*65537)
        if self.mode=='missing_field' and path.startswith('/v1/operations/'):
            data=response.json();data.pop('policy_trace');return httpx.Response(200,json=data)
        if self.mode=='missing_final' and path=='/v1/state':
            data=response.json();data.pop('settlements');return httpx.Response(200,json=data)
        if self.mode in ('alter_final','alter_final_once') and path=='/v1/state':
            data=response.json()
            if not data['refunds']:return response
            self.final_reads+=1
            if self.mode=='alter_final_once' and self.final_reads>1:return response
            data['settlements'].append({'refund':'r1','owner':'a1','minor':1})
            return httpx.Response(200,json=data)
        return response


@pytest.mark.parametrize('mode,expected',[
    ('timeout','UNRESOLVED_TRANSPORT_FAILURE'),
    ('redirect','UNRESOLVED_TRANSPORT_FAILURE'),
    ('reset','UNRESOLVED_RESET_FAILURE'),
    ('oversize','UNRESOLVED_INVALID_TARGET_RESPONSE'),
    ('missing_field','UNRESOLVED_INVALID_TARGET_RESPONSE'),
    ('missing_final','UNRESOLVED_UNSUPPORTED_OBSERVATION'),
])
def test_adapter_failures_never_become_business_discrepancies(mode,expected):
    contract,config=fixture();client=BrokenClient(InProcessClient(create_app(contract)),mode)
    result=run_plan(contract,plan_for(contract,'pending'),adapter_for(contract,config,client=client))
    assert result.status==expected
    assert result.first_discrepancy_index is None
    assert not result.signed_release_authority


def test_cancellation_and_unsupported_operation_are_unresolved():
    contract,config=fixture();cancel=Event();cancel.set()
    result=run_plan(contract,plan_for(contract,'pending'),adapter_for(contract,config,cancel=cancel))
    assert result.status=='UNRESOLVED_INCOMPLETE_CANCELLED'
    other=adapter_for(contract,config)
    unsupported=TypedOperation.model_construct(kind='TRANSFER',operation_id='x',refund_id='r',account_id='a')
    with pytest.raises(AdapterFailure,match='operation absent') as error:other.apply(unsupported)
    assert error.value.code=='UNSUPPORTED_OPERATION'


def test_configuration_rejects_remote_targets_and_arbitrary_mapping():
    contract,config=fixture()
    values=config.model_dump()
    with pytest.raises(ValueError):AdapterConfig.model_validate(values|{'mode':'LOOPBACK_HTTP','base_url':'https://example.com'})
    with pytest.raises(ValueError):AdapterConfig.model_validate(values|{'operation_paths':(('CREATE','/delete-all'),)})
    with pytest.raises(AdapterFailure):LocalRestAdapter(contract,config.model_copy(update={'contract_hash':'0'*64}),
                                                        InProcessClient(create_app(contract)))


def test_oversized_operation_never_reaches_target():
    contract,config=fixture();client=InProcessClient(create_app(contract))
    adapter=adapter_for(contract,config,client=client)
    operation=TypedOperation(kind='CREATE',operation_id='x',refund_id='r'*17000,account_id='a',amount_minor=1)
    with pytest.raises(AdapterFailure,match='request exceeds') as error:adapter.apply(operation)
    assert error.value.code=='MAPPING_FAILURE' and client.requests==0


def test_correct_operation_responses_cannot_hide_wrong_quiescent_ledger():
    contract,config=fixture()
    client=BrokenClient(InProcessClient(create_app(contract)),'alter_final')
    result=run_plan(contract,plan_for(contract,'pending'),adapter_for(contract,config,client=client))
    assert result.status=='DISCREPANCY'
    assert result.affected_fields==('quiescent_final_state',)
    assert result.expected==result.actual
    assert replay(contract,plan_for(contract,'pending'),adapter_for(contract,config,client=client),result).status=='CONFIRMED'


def test_later_final_state_glitch_is_not_false_replay_confirmation():
    contract,config=fixture()
    client=BrokenClient(InProcessClient(create_app(contract)),'alter_final_once')
    adapter=adapter_for(contract,config,client=client)
    plan=plan_for(contract,'pending')
    original=run_plan(contract,plan,adapter)
    assert original.status=='DISCREPANCY' and original.affected_fields==('quiescent_final_state',)
    assert replay(contract,plan,adapter,original).status=='NOT_REPRODUCED'


def test_acknowledged_but_stale_reset_is_unresolved_not_a_business_defect():
    contract,config=fixture();client=InProcessClient(create_app(contract))
    assert run_plan(contract,plan_for(contract,'pending'),adapter_for(contract,config,client=client)).status=='MATCH'
    stale=adapter_for(contract,config,client=BrokenClient(client,'stale_reset'))
    result=run_plan(contract,plan_for(contract,'pending'),stale)
    assert result.status=='UNRESOLVED_RESET_FAILURE'
    assert result.first_discrepancy_index is None
