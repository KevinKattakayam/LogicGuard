"""Manually reasoned policy-history and local evidence integrity cases."""
import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from backend.app.contracts.models import ContractApproval, TransitionClause
from backend.app.experimental.multi_policy.models import (PolicyHistorySpec, PolicyHistory,
    HistoryStep, PolicyActivationEvent, UnresolvedPolicyInterpretation)
from backend.app.experimental.multi_policy.scenarios import make_spec,plans,_history
from backend.app.experimental.multi_policy.runner import run,verify_local_record
from backend.app.experimental.multi_policy.target import MODES


@pytest.mark.parametrize('config',('A','B'))
def test_correct_controls_and_manually_derived_rollback_effects(config):
    spec=make_spec(config);pool=plans(spec)
    results={name:run(spec,h) for name,h in pool.items()}
    assert all(r.status=='MATCH' and not r.signed_release_authority for r in results.values())
    pending=results['rollback_pending'].expected[-1]
    assert (pending.reason,pending.records[0].creation_policy,pending.records[0].approval_policy)==(
        'APPROVED','v1','v1')
    assert pending.records[0].approval_activation=='e3'
    cap=results['rollback_cap'].expected[-1]
    assert cap.reason=='AGGREGATE_CAP'
    assert sum(x.amount_minor for x in cap.ledger)==spec.base_contract.old_policy.aggregate_cap_minor
    assert cap.records[-1].status=='APPROVED'
    retry=results['rollback_retry'].expected[-1]
    assert retry.reason=='ALREADY_PAID' and len(retry.ledger)==1
    chain=results['three_chain'].expected[-1]
    assert chain.records[0].creation_policy=='v2' and chain.records[0].approval_policy=='v2'
    assert chain.records[0].payout_policy=='v3' and chain.active_policy=='v3'
    prior=results['rollback_provenance'].expected[-1]
    assert prior.active_policy=='v1' and prior.records[0].payout_policy=='v2'
    assert prior.ledger[0].payout_policy=='v2'
    assert len(prior.activation_history)==2 and prior.activation_history[-1].kind=='ROLLBACK'


@pytest.mark.parametrize('config',('A','B'))
def test_distinct_authored_faults_and_two_version_controls(config):
    spec=make_spec(config);pool=plans(spec)
    expected={'stale_after_rollback':'rollback_pending',
              'ledger_loss_rollback':'rollback_cap',
              'retry_epoch_reset':'rollback_retry',
              'rewrite_provenance_rollback':'rollback_provenance',
              'stale_pending_v2':'two_pending'}
    for mode,name in expected.items():
        result=run(spec,pool[name],mode)
        assert result.status=='DISCREPANCY' and result.first_discrepancy is not None
        assert len(result.replay)==1 and result.replay[0]==result.actual
        verify_local_record(spec,pool[name],result)
    for mode in MODES[1:-1]:
        for name in ('two_pending','two_retry'):
            assert run(spec,pool[name],mode).status=='MATCH'


def test_account_ownership_and_isolation_survive_rollback():
    spec=make_spec('A');base=plans(spec)['rollback_cap']
    steps=[]
    for step in base.steps:
        if step.operation and step.operation.refund_id=='p':
            step=step.model_copy(update={'operation':step.operation.model_copy(update={'account_id':'a2'})})
        steps.append(step)
    independent=base.model_copy(update={'history_id':'cross-account','steps':tuple(steps)})
    result=run(spec,independent)
    assert result.status=='MATCH' and result.expected[-1].reason=='PAID'
    assert sum(x.amount_minor for x in result.expected[-1].ledger if x.account_id=='a1')==300
    assert sum(x.amount_minor for x in result.expected[-1].ledger if x.account_id=='a2')==1
    retry=plans(spec)['rollback_retry'];steps=list(retry.steps)
    last=steps[-1]
    steps[-1]=last.model_copy(update={'operation':last.operation.model_copy(update={'account_id':'a2'})})
    wrong_owner=retry.model_copy(update={'history_id':'wrong-owner','steps':tuple(steps)})
    assert run(spec,wrong_owner).expected[-1].reason=='ACCOUNT_MISMATCH'


def test_terminal_state_and_rollback_does_not_reverse_it():
    spec=make_spec('A')
    history=_history(spec,'terminal',[
        ('CREATE','r','a1',1),('REJECT','r','a1',None,'approver'),
        ('ACTIVATE','v1','v2'),('ROLLBACK','v2','v1'),
        ('APPROVE','r','a1',None,'approver')])
    result=run(spec,history)
    assert result.status=='MATCH' and result.expected[-1].reason=='INVALID_STATE'
    assert result.expected[-1].records[0].status=='REJECTED'


def _with_rules(spec,**rules):
    base=spec.base_contract
    clauses=tuple(TransitionClause(subject=c.subject,rule=rules.get(c.subject,c.rule)) for c in base.clauses)
    base=base.model_copy(update={'clauses':clauses,'approval':ContractApproval(status='DRAFT')})
    base=base.model_copy(update={'approval':ContractApproval(status='APPROVED',
        approver_id='author-experimental',approved_hash=base.authority_hash())})
    return PolicyHistorySpec(base_contract=base,third_policy=spec.third_policy,edges=spec.edges)


def test_creation_policy_and_payment_recheck_are_explicit_contract_variants():
    spec=_with_rules(make_spec('A'),pending='CREATION_POLICY')
    h=_history(spec,'creation-basis',[
        ('CREATE','r','a1',61),('ACTIVATE','v1','v2'),
        ('APPROVE','r','a1',None,'approver')])
    r=run(spec,h)
    assert r.status=='MATCH' and r.expected[-1].reason=='APPROVED'
    assert r.expected[-1].records[0].approval_policy=='v1'
    spec=_with_rules(make_spec('A'),approved='RECHECK_ON_PAYMENT')
    h=_history(spec,'payment-recheck',[
        ('CREATE','r','a1',61),('APPROVE','r','a1',None,'approver'),
        ('ACTIVATE','v1','v2'),('DISBURSE','r','a1',None)])
    r=run(spec,h)
    assert r.status=='MATCH' and r.expected[-1].reason=='PAYMENT_RECHECK'
    assert not r.expected[-1].ledger


def test_unknown_or_ambiguous_policy_meaning_is_not_positive_evidence():
    spec=make_spec('A');pool=plans(spec)
    ambiguous=UnresolvedPolicyInterpretation(requirement_id='roll-back-code',
        question='Should a code rollback reverse settled payments?',
        missing_semantics=('code rollback','compensation'))
    assert ambiguous.status=='REQUIRES_CLARIFICATION' and not ambiguous.signed_release_authority
    h=pool['two_pending'];steps=list(h.steps)
    steps[1]=steps[1].model_copy(update={'activation':PolicyActivationEvent(
        event_id='e2',from_policy='v1',to_policy='v3',kind='ACTIVATE')})
    unsupported=h.model_copy(update={'steps':tuple(steps)})
    r=run(spec,unsupported)
    assert r.status=='UNRESOLVED' and 'unsupported policy transition' in r.unresolved_reason
    with pytest.raises(ValueError,match='identity mismatch'):
        run(spec,h.model_copy(update={'fixture_id':'other'}))


def test_structural_validation_and_evidence_tampering():
    spec=make_spec('A');pool=plans(spec)
    original=pool['rollback_retry'];record=run(spec,original,'retry_epoch_reset')
    verify_local_record(spec,original,record)
    mutations=(
        record.model_copy(update={'candidate_identity':'0'*64}),
        record.model_copy(update={'spec_hash':'0'*64}),
        record.model_copy(update={'history_hash':'0'*64}),
        record.model_copy(update={'fixture_id':'other'}),
        record.model_copy(update={'replay':()}),
        record.model_copy(update={'actual':record.actual[:-1]}),
        record.model_copy(update={'expected':record.expected[:-1]}),
        record.model_copy(update={'actual':record.actual[:4]+(
            record.actual[4].model_copy(update={'activation_history':()}),)+record.actual[5:]}),
        record.model_copy(update={'actual':record.actual[:4]+(
            record.actual[4].model_copy(update={'activation_history':tuple(reversed(
                record.actual[4].activation_history))}),)+record.actual[5:]}),
    )
    for bad in mutations:
        with pytest.raises(ValueError):verify_local_record(spec,original,bad)
    reordered=original.model_copy(update={'steps':tuple(reversed(original.steps))})
    with pytest.raises(ValueError):verify_local_record(spec,reordered,record)
    missing_version=original.model_copy(update={'steps':tuple(s for s in original.steps if
        not (s.activation and s.activation.to_policy=='v2'))})
    with pytest.raises(ValueError):verify_local_record(spec,missing_version,record)
    altered_policy=spec.model_copy(update={'third_policy':spec.third_policy.model_copy(
        update={'aggregate_cap_minor':spec.third_policy.aggregate_cap_minor+1})})
    with pytest.raises(ValueError):verify_local_record(altered_policy,original,record)
    dup=list(original.steps);dup[-1]=dup[-1].model_copy(update={'step_id':dup[0].step_id})
    with pytest.raises(ValidationError):PolicyHistory(history_id='duplicate',
        spec_hash=spec.content_hash(),steps=tuple(dup))


def test_frozen_raw_result_is_unsigned_and_has_preserved_negative_comparisons():
    data=json.loads(Path('benchmarks/raw/phase14_multiversion_initial.json').read_text())
    assert data['signed_release_authority'] is False and len(data['rows'])==120
    primary=[x for x in data['rows'] if x['ceiling']=='primary']
    fixed=[x for x in primary if x['method']=='fixed']
    directed=[x for x in primary if x['method']=='directed']
    assert sum(x['detected'] is not None for x in fixed)==10
    assert sum(x['detected'] is not None for x in directed)==8
    assert not any(x['detected'] is not None for x in primary if x['mode']=='correct')


def test_raw_artifact_can_be_reexecuted_from_json_strict_models():
    from benchmarks.phase14_verify import verify
    summary=verify()
    assert summary['rows']==120 and summary['reexecuted_histories']>0


def test_artifact_verifier_rejects_removed_budget_evidence(tmp_path):
    from benchmarks.phase14_verify import verify
    data=json.loads(Path('benchmarks/raw/phase14_multiversion_initial.json').read_text())
    row=next(r for r in data['rows'] if r['ceiling']=='primary' and r['method']=='exhaustive')
    assert row['skipped']
    row['skipped']=[]
    altered=tmp_path/'altered.json';altered.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='schedule|budget|matrix'):
        verify(altered)
