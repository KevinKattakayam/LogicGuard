"""Manually reasoned oracle and interaction regressions."""
from benchmarks.run import fixture
from backend.app.contracts.models import TypedOperation, Status
from backend.app.reference.model import ReferenceModel
from backend.app.assurance.gate import decide
from backend.app.assurance.replay import confirm
from backend.app.assurance.minimize import minimize
from backend.app.planner.synthesis import synthesize
from backend.app.planner.synthesis import make_plan
from backend.app.planner.interactions import dependency_graph, synthesize_interactions
from backend.app.verification.engine import execute
from backend.app.verification.interactions import evaluate_interactions
from pydantic import ValidationError
import pytest


def test_cap_increase_reaches_a_real_one_minor_unit_violation():
    # Old cap 900, new cap 1400. A pre-activation 900 payout leaves 500.
    # The first additional 501 minor units must be denied by ACTIVE_CAP.
    contract = fixture('manual-cap-increase', 500, 850, 900, 1400)
    plans = [p for p in synthesize(contract) if p.obligation_id.endswith(':aggregate')]
    assert plans
    result = execute(contract, plans[0])
    assert result.status == 'COMPLETE'
    assert result.expected[-1].reason == 'AGGREGATE_CAP'
    assert sum(row[2] for row in result.expected[-1].ledger) <= 1400
    assert decide(contract, 'correct')[0].decision == 'PASS'


def test_manually_reasoned_historical_cap_and_provenance():
    # New cap 1200 is below the 1300 already paid under old cap 2000.
    # History stays settled; a further payout is denied even though approved.
    c=fixture('manual-historical',1000,500,2000,1200)
    model=ReferenceModel(c)
    def apply(kind,i,refund='r1',account='a1',amount=None,role=None):
        return model.apply(TypedOperation(kind=kind,operation_id=str(i),refund_id=refund,
            account_id=account,amount_minor=amount,actor_role=role))
    apply('CREATE',1,amount=1000);apply('APPROVE',2,role='approver');apply('DISBURSE',3)
    apply('CREATE',4,'r2',amount=300);apply('APPROVE',5,'r2',role='approver');apply('DISBURSE',6,'r2')
    apply('CREATE',7,'r3',amount=1);apply('APPROVE',8,'r3',role='approver')
    apply('ACTIVATE',9,'sys')
    denied=apply('DISBURSE',10,'r3')
    assert denied.reason=='AGGREGATE_CAP'
    assert denied.ledger==( ('r1','a1',1000),('r2','a1',300) )
    assert [r.status for r in denied.records]==[Status.PAID,Status.PAID,Status.APPROVED]
    assert denied.provenance.approval_policy==c.old_policy.version
    assert denied.provenance.payout_policy is None


@pytest.mark.parametrize('pending,approved,amount,approval,payment,governing',[
    ('ACTIVE_POLICY','PRESERVE_APPROVAL',800,'APPROVAL_LIMIT','INVALID_STATE','old'),
    ('CREATION_POLICY','PRESERVE_APPROVAL',800,'APPROVED','PAID','old'),
])
def test_manually_reasoned_pending_interpretations(pending,approved,amount,approval,payment,governing):
    c=fixture('manual-pending-'+pending,1000,500,2000,1200,pending=pending,approved=approved)
    m=ReferenceModel(c)
    def op(kind,i,amt=None):
        return TypedOperation(kind=kind,operation_id=str(i),account_id='a1',refund_id='r1',
                              amount_minor=amt,actor_role='approver' if kind=='APPROVE' else None)
    assert m.apply(op('CREATE',1,amount)).reason=='CREATED'
    assert m.apply(op('ACTIVATE',2)).reason=='ACTIVATED'
    a=m.apply(op('APPROVE',3));assert a.reason==approval
    p=m.apply(op('DISBURSE',4));assert p.reason==payment
    if approval=='APPROVED':
        assert a.provenance.approval_policy==c.old_policy.version
        assert p.provenance.payout_policy==c.new_policy.version


def test_manually_reasoned_recheck_increase_accounts_and_terminal_states():
    c=fixture('manual-other',500,1000,900,1400,approved='RECHECK_ON_PAYMENT')
    m=ReferenceModel(c)
    i=0
    def act(kind,refund='r1',account='a1',amount=None,role=None):
        nonlocal i;i+=1
        return m.apply(TypedOperation(kind=kind,operation_id=str(i),refund_id=refund,
            account_id=account,amount_minor=amount,actor_role=role))
    act('CREATE',amount=500)
    assert act('APPROVE',account='a2',role='approver').reason=='ACCOUNT_MISMATCH'
    assert act('APPROVE',role='unauthorized').reason=='UNAUTHORIZED'
    assert act('APPROVE',role='approver').reason=='APPROVED'
    act('ACTIVATE','sys')
    assert act('DISBURSE').reason=='PAID'  # 500 is within new 1000 and new cap
    assert act('RETRY').reason=='ALREADY_PAID'
    act('CREATE','r2','a2',500)
    assert act('APPROVE','r2','a2',role='approver').reason=='APPROVED'
    assert act('DISBURSE','r2','a2').reason=='PAID'  # separate account cap
    act('CREATE','r3','a1',1)
    assert act('REJECT','r3','a1',role='approver').reason=='REJECTED'
    assert act('APPROVE','r3','a1',role='approver').reason=='INVALID_STATE'
    with pytest.raises(ValidationError):
        TypedOperation(kind='REOPEN',operation_id='bad',account_id='a1',refund_id='r3')


def test_interaction_dependency_coverage_and_distinct_mutants():
    c=fixture('interaction-unit',1000000,500000,2500000,1200000)
    graph=dependency_graph(c)
    assert ('prior_approval','aggregate','old approval and active cap share a payout decision') in graph
    obligations=synthesize_interactions(c)
    assert [x.status for x in obligations]==['READY','READY','INAPPLICABLE']
    assert all(x.plan and 0<x.plan.activation_index<len(x.plan.operations)-1 for x in obligations[:2])
    assert evaluate_interactions(c,'correct').decision=='PASS'
    for fault,target in (('approval_bypasses_cap','approval_cap'),('cross_account_cap','account_cap')):
        result=evaluate_interactions(c,fault)
        assert result.decision=='BLOCK'
        assert any(x.obligation.id.endswith(target) and x.status=='VIOLATED' and x.replay.status=='CONFIRMED'
                   for x in result.entries)
    # Existing base coverage does not imply compound interaction coverage.
    assert decide(c,'approval_bypasses_cap')[0].decision=='PASS'
    limited=evaluate_interactions(c,'correct',trace_budget=0)
    assert limited.decision=='HOLD' and limited.unresolved


def test_recheck_mutant_and_compound_reduction():
    recheck=fixture('recheck-unit',1000000,500000,2000000,1200000,approved='RECHECK_ON_PAYMENT')
    assert evaluate_interactions(recheck,'recheck_creation_policy').decision=='BLOCK'
    preserved=fixture('reduce-compound',1000000,500000,2500000,1200000)
    plan=next(x.plan for x in synthesize_interactions(preserved) if x.id.endswith('approval_cap'))
    original=execute(preserved,plan,'approval_bypasses_cap')
    confirmation=confirm(preserved,plan,'approval_bypasses_cap',original)
    reduction=minimize(preserved,plan,'approval_bypasses_cap',confirmation)
    assert confirmation.status=='CONFIRMED'
    assert reduction.final_replay.status=='CONFIRMED'
    assert reduction.final_replay.target_fingerprint==confirmation.target_fingerprint
    assert 0<reduction.reduced.activation_index<len(reduction.reduced.operations)-1
    # Every historical payout contributing to the target fingerprint remains.
    assert sum(x.kind=='DISBURSE' for x in reduction.reduced.operations[:reduction.reduced.activation_index])>=1


def test_runtime_dependency_version_changes_manifest(monkeypatch):
    import backend.app.security.manifest as manifest
    original=manifest.build_manifest('correct')['content_hash']
    real=manifest.metadata.version
    monkeypatch.setattr(manifest.metadata,'version',lambda name: '999.0' if name=='pydantic' else real(name))
    assert manifest.build_manifest('correct')['content_hash']!=original


def test_gate_does_not_count_a_labelled_cap_plan_without_crossing(monkeypatch):
    import backend.app.assurance.gate as gate
    c=fixture('false-cap-coverage',500,850,900,1400)
    old=synthesize(c)
    bogus=make_plan(c,'aggregate',[
        ('CREATE','r1','a1',500,None),('APPROVE','r1','a1',None,'approver'),('DISBURSE','r1','a1',None,None),
        ('CREATE','r2','a1',400,None),('APPROVE','r2','a1',None,'approver'),('DISBURSE','r2','a1',None,None),
        ('ACTIVATE','sys','a1',None,None),('CREATE','r3','a1',500,None),
        ('APPROVE','r3','a1',None,'approver'),('DISBURSE','r3','a1',None,None)],6,'old defective crossing construction')
    assert execute(c,bogus).expected[-1].reason=='PAID'
    monkeypatch.setattr(gate,'synthesize',lambda _:tuple(bogus if p.obligation_id.endswith(':aggregate') else p for p in old))
    report,_=gate.decide(c,'correct')
    assert report.decision=='HOLD'
    assert any(e.obligation=='aggregate' and e.subcase=='cap_crossing' for e in report.unresolved)


def test_benchmark_trace_pool_uses_shared_bases_and_seed():
    from benchmarks.phase7 import pool
    from backend.app.verification.baselines import all_interior_cuts
    c=fixture('pool-unit',1000000,500000,2500000,1200000)
    compounds=tuple(x.plan for x in synthesize_interactions(c) if x.plan)
    assert set(p.trace_id for p in compounds).issubset(set(p.trace_id for p in pool(c,'interaction_unprioritized',17)))
    assert pool(c,'seeded_random',17)==pool(c,'seeded_random',17)
    assert all(0<p.activation_index<len(p.operations)-1 for p in pool(c,'all_interior_cuts',17))
    assert not set(p.trace_id for p in compounds).intersection(set(p.trace_id for p in pool(c,'ctdws',17)))


def test_authenticated_experimental_interaction_api(tmp_path):
    import asyncio
    import httpx
    from backend.app.orchestration.api import create_app
    token='phase7-interaction-test-bootstrap-token-0000000000000000'
    async def scenario():
        app=create_app(str(tmp_path/'interaction.db'),demo_mode=True,serve_frontend=False,bootstrap_token=token)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver',timeout=20) as client:
            payload={'title':'Compound cap transition','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000. New payouts use the active cap.',
                     'old_limit_minor':1000000,'new_limit_minor':500000,
                     'old_cap_minor':2500000,'new_cap_minor':1200000}
            assert (await client.post('/api/interactions/evaluate',json={'change_id':'bad','revision':1,'candidate':'correct'})).status_code==401
            login=await client.post('/api/auth/login',json={'token':token})
            client.headers['x-csrf-token']=login.json()['csrf_token']
            change=(await client.post('/api/changes',json=payload)).json();ident=change['id']
            probe={'change_id':ident,'revision':1,'candidate':'approval_bypasses_cap'}
            assert (await client.post('/api/interactions/evaluate',json=probe)).status_code==409
            analysis=(await client.post(f'/api/changes/{ident}/analysis',json={'mode':'offline'})).json()
            assert (await client.post(f'/api/changes/{ident}/experiments')).status_code==200
            chosen={h['field']:h['hypothesis_id'] for h in analysis['analysis']['hypotheses']
                    if h['value'] in ('ACTIVE_POLICY','PRESERVE_APPROVAL')}
            selection=await client.post(f'/api/changes/{ident}/selection',json={'selected':chosen})
            assert selection.status_code==200,selection.text
            assert (await client.post(f'/api/changes/{ident}/approval',json={'event_id':'phase7-review'})).status_code==200
            assert (await client.post(f'/api/changes/{ident}/experiments')).status_code==409
            assert (await client.post(f'/api/changes/{ident}/selection',json={'selected':chosen})).status_code==409
            result=await client.post('/api/interactions/evaluate',json=probe)
            assert result.status_code==200,result.text
            assert result.json()['decision']=='BLOCK'
            assert result.json()['scope'].startswith('experimental')
            assert any(e['status']=='VIOLATED' and e['replay']['status']=='CONFIRMED' for e in result.json()['entries'])
            assert (await client.post('/api/interactions/evaluate',json={**probe,'candidate':'not-allowed'})).status_code==403
        app.state.engine.shutdown()
    asyncio.run(scenario())


def test_revision_update_cannot_modify_historical_approval_row(tmp_path):
    from backend.app.orchestration.store import Store
    store=Store(str(tmp_path/'revision.db'))
    store.create_change('first','{}','change-one',1)
    store.create_change('second','{}','change-one',2)
    with pytest.raises(ValueError,match='stale revision'):
        store.update_change('change-one',1,state='APPROVED')
    assert store.get_change('change-one',1)['state']=='DRAFT'
