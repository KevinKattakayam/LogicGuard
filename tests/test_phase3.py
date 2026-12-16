import json
from pathlib import Path
from dataclasses import replace
import pytest
from benchmarks.run import fixture
from backend.app.contracts.models import ContractApproval
from backend.app.planner.synthesis import synthesize, make_plan
from backend.app.contracts.models import TypedOperation, Status
from backend.app.reference.model import ReferenceModel
from backend.app.verification.engine import compare
from backend.app.assurance.minimize import _plan
from backend.app.assurance.replay import confirm
from backend.app.assurance.minimize import minimize
from backend.app.assurance.diagnosis import diagnose
from backend.app.assurance.gate import decide
from backend.app.assurance.bundle import export_bundle, load_bundle
from backend.app.verification.engine import execute, semantic_fingerprint


def c():
    return fixture('phase3-test',1000000,500000,2000000,1200000)


def pending(contract):
    return next(p for p in synthesize(contract) if p.obligation_id.endswith(':pending') and
                execute(contract,p,'stale_pending').discrepancies)


def padded(contract):
    return make_plan(contract,'pending',[
        ('CREATE','other','a2',1,None),('CREATE','r1','a1',500001,None),
        ('ACTIVATE','sys','a1',None,None),('APPROVE','r1','a1',None,'approver')],2,'irrelevant other account')


def test_fingerprint_stability_and_difference():
    contract=c()
    original=execute(contract,padded(contract),'stale_pending').discrepancies[0]
    reduced=execute(contract,pending(contract),'stale_pending').discrepancies[0]
    assert original.fingerprint==reduced.fingerprint
    retry=next(p for p in synthesize(contract) if p.obligation_id.endswith(':retry'))
    assert execute(contract,retry,'retry_reset').discrepancies[0].fingerprint!=original.fingerprint
    changed=make_plan(contract,'pending',[
        ('CREATE','r1','a1',500002,None),('ACTIVATE','sys','a1',None,None),
        ('APPROVE','r1','a1',None,'approver')],1,'different monetary value')
    assert execute(contract,changed,'stale_pending').discrepancies[0].fingerprint!=reduced.fingerprint


def test_replay_confirmation_and_budget(monkeypatch):
    contract=c(); plan=pending(contract)
    report=confirm(contract,plan,'stale_pending')
    assert report.status=='CONFIRMED' and len(report.attempts)==2
    assert confirm(contract,plan,'stale_pending',execution_budget=1).status=='BUDGET_EXHAUSTED'
    assert confirm(contract,plan,'correct',original=execute(contract,plan)).status=='NOT_REPRODUCED'
    import backend.app.assurance.replay as module
    real=module.execute
    calls=iter((real(contract,plan,'stale_pending'),real(contract,plan,None)))
    monkeypatch.setattr(module,'execute',lambda *args:next(calls))
    assert module.confirm(contract,plan,'stale_pending',original=real(contract,plan,'stale_pending')).status=='UNSTABLE'
    monkeypatch.setattr(module,'execute',real)
    incompatible=replace(plan,obligation_id='wrong:pending')
    assert confirm(contract,incompatible,'stale_pending').status=='INCOMPATIBLE'


def test_reduction_preserves_temporal_violation_and_budget():
    contract=c(); plan=padded(contract)
    replay=confirm(contract,plan,'stale_pending')
    report=minimize(contract,plan,'stale_pending',replay)
    assert report.status=='REDUCED' and report.original_length==4 and report.reduced_length==3
    assert report.reduced.operations[report.reduced.activation_index].kind=='ACTIVATE'
    assert 0<report.reduced.activation_index<report.reduced_length-1
    assert report.final_replay.status=='CONFIRMED'
    assert report.final_replay.target_fingerprint==replay.target_fingerprint
    limited=minimize(contract,plan,'stale_pending',replay,attempt_budget=0)
    assert limited.budget_exhausted and limited.reduced_length==4
    with pytest.raises(ValueError):
        minimize(contract,plan,'correct',replay)
    assert _plan(plan,tuple(o for o in plan.operations if o.kind!='ACTIVATE')) is None


def test_diagnosis_compatible_and_incompatible():
    contract=c();plan=pending(contract);confirmation=confirm(contract,plan,'stale_pending')
    d=diagnose(contract,plan,confirmation,'stale_pending')
    assert 'candidate_implementation_association' in d.supported
    assert 'activation_boundary_association' in d.supported
    assert d.additional_executions==3
    limited=diagnose(contract,plan,confirmation,'stale_pending',compatibility={'E':False},execution_budget=1)
    assert limited.status=='PARTIAL'
    assert any(x.world=='E' and x.status=='INCOMPATIBLE' for x in limited.experiments)
    assert 'candidate_implementation_association' in limited.unresolved
    both=diagnose(contract,plan,confirmation,'stale_pending',old_id='stale_pending')
    assert 'both_implementations_fail' in both.supported


def test_gate_safety_properties():
    contract=c()
    good,_=decide(contract,'correct')
    bad,_=decide(contract,'stale_pending')
    missing,_=decide(contract,'correct',trace_budget=1)
    assert good.decision=='PASS' and len(good.satisfied)==14
    assert bad.decision=='BLOCK' and bad.blocking
    assert missing.decision=='HOLD' and missing.unresolved
    assert decide(contract,'stale_pending',trace_budget=1)[0].decision=='BLOCK'
    assert decide(contract,'correct',supplied_candidate_id='other')[0].decision=='HOLD'
    assert decide(contract,'correct',supplied_contract_hash='stale')[0].decision=='HOLD'
    assert decide(contract,'correct',operation_budget=0)[0].decision=='HOLD'
    altered=contract.model_copy(update={'approval':ContractApproval(status='DRAFT')})
    assert decide(altered,'correct')[0].decision=='HOLD'
    one=fixture('one',1,1,10,10)
    report,_=decide(one,'correct')
    assert report.decision=='PASS' and any(x.subcase=='below' and x.reason.startswith('no positive') for x in report.inapplicable)
    assert not any(x.subcase=='below' for x in good.inapplicable)


def test_provenance_only_and_misleading_provenance_detected():
    contract=c();plan=pending(contract);run=execute(contract,plan)
    index=len(plan.operations)-1
    missing=run.actual[index].model_copy(update={'provenance':None})
    discrepancy=compare(run.expected[index],missing,plan,index,contract)
    assert discrepancy.affected_fields==('provenance',)
    misleading=run.actual[index].model_copy(update={'provenance':run.actual[0].provenance})
    assert compare(run.expected[index],misleading,plan,index,contract).fingerprint!=discrepancy.fingerprint


def test_manually_derived_oracle_outcomes():
    contract=c();oracle=ReferenceModel(contract)
    def op(kind,i,amount=None,role=None,refund='r1'):
        return TypedOperation(kind=kind,operation_id=str(i),account_id='a1',refund_id=refund,
                              amount_minor=amount,actor_role=role)
    assert oracle.apply(op('CREATE',1,800000)).records[0].status==Status.PENDING
    assert oracle.apply(op('ACTIVATE',2)).active_policy==contract.new_policy.version
    denied=oracle.apply(op('APPROVE',3,role='approver'))
    assert denied.reason=='APPROVAL_LIMIT' and denied.ledger==()
    oracle2=ReferenceModel(contract)
    oracle2.apply(op('CREATE',1,800000))
    assert oracle2.apply(op('APPROVE',2,role='approver')).reason=='APPROVED'
    oracle2.apply(op('ACTIVATE',3))
    paid=oracle2.apply(op('DISBURSE',4))
    assert paid.reason=='PAID' and paid.ledger==( ('r1','a1',800000), )


def test_bundle_integrity_and_stale_pass(tmp_path):
    contract=c();gate,records=decide(contract,'correct')
    path=tmp_path/'bundle.json'
    export_bundle(contract,gate,records,path)
    assert load_bundle(path)['gate']['decision']=='PASS'
    data=json.loads(path.read_text());data['candidate_id']='forged';path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='hash'):
        load_bundle(path)
    data['schema_version']=2;path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='schema'):
        load_bundle(path)
    data['schema_version']=1;data['candidate_id']='correct';data['gate']['satisfied']=[]
    from backend.app.assurance.bundle import _canonical
    from hashlib import sha256
    data['content_hash']=sha256(_canonical({k:v for k,v in data.items() if k!='content_hash'})).hexdigest()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='coverage'):
        load_bundle(path)
