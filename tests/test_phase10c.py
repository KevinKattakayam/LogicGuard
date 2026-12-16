"""Author-reasoned semantic dependencies and real controlled SQLite overlap."""
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.concurrent.conflicts import conflicts,accesses,assess_conflict
from backend.app.experimental.concurrent.scenarios import compile_scenarios,compile_executable_obligations
from backend.app.experimental.concurrent.execute import execute_scenario
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.independent import enumerate_short_history
from backend.app.experimental.concurrent.replay_v2 import replay_scenario
from backend.app.experimental.concurrent.strategies import select_schedules


def contract():return TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())


def variant(*,pending='ACTIVE_POLICY',approved='PRESERVE_APPROVAL'):
    c=contract()
    old=c.old_policy.model_copy(update={'approval_limit_minor':200,'aggregate_cap_minor':200})
    new=c.new_policy.model_copy(update={'approval_limit_minor':70,'aggregate_cap_minor':150})
    clauses=tuple(x.model_copy(update={'rule':pending if x.subject=='pending' else
        approved if x.subject=='approved' else x.rule}) for x in c.clauses)
    c=c.model_copy(update={'old_policy':old,'new_policy':new,'clauses':clauses})
    return c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})


def increasing():
    c=contract();old=c.old_policy.model_copy(update={'approval_limit_minor':200,'aggregate_cap_minor':150})
    new=c.new_policy.model_copy(update={'approval_limit_minor':250,'aggregate_cap_minor':200})
    c=c.model_copy(update={'old_policy':old,'new_policy':new})
    return c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})


def test_conflicts_follow_instantiated_state_and_global_policy():
    c=variant();scenarios={x.obligation_id.split(':')[-1]:x for x in compile_scenarios(c)}
    cap=scenarios['capacity_competition']
    same=conflicts(c,*cap.probes)
    assert any(x.state_scope=='ledger' and x.state_identity=='account-a' for x in same)
    approval=scenarios['approval_activation']
    assert any(x.state_scope=='policy' for x in conflicts(c,*approval.probes))
    independent=scenarios['independent_accounts']
    assert not conflicts(c,*independent.probes)
    assert any(x.scope=='policy' and x.mode=='READ' for x in accesses(c,independent.probes[0]))


def test_reachable_scenarios_across_approved_interpretations():
    for c in (contract(),variant(),increasing(),variant(pending='CREATION_POLICY',approved='RECHECK_ON_PAYMENT')):
        scenarios={x.obligation_id.split(':')[-1]:x for x in compile_scenarios(c)}
        compiled={x.obligation_id.split(':')[-1]:x for x in compile_executable_obligations(c)}
        assert len(scenarios)==6
        assert all(compiled[name].applicability==scenario.status for name,scenario in scenarios.items())
        assert scenarios['payment_ledger_mutation'].status=='INAPPLICABLE'
        for name,scenario in scenarios.items():
            if scenario.status!='READY':continue
            result=check_history(c,execute_scenario(c,scenario,run_id=name))
            assert result.status=='VALID_EXPLANATION_FOUND',(name,result)
            assert result.status==enumerate_short_history(c,execute_scenario(c,scenario,run_id=name+'-independent')).status
        assert scenarios['capacity_competition'].status=='READY'
        assert scenarios['same_refund_retry'].status=='READY'
        assert scenarios['independent_accounts'].status=='READY'
    assert {x.obligation_id.split(':')[-1]:x.status for x in compile_scenarios(contract())}['payment_activation']=='UNRESOLVED'


def test_distinct_faults_need_overlap_and_replay_same_effects():
    c=variant();scenarios={x.obligation_id.split(':')[-1]:x for x in compile_scenarios(c)}
    for name,fault in (('capacity_competition','split_cap'),('same_refund_retry','split_retry')):
        scenario=scenarios[name]
        serial=execute_scenario(c,scenario,fault=fault,overlap=False,run_id=name+'-serial')
        assert check_history(c,serial).status=='VALID_EXPLANATION_FOUND'
        concurrent=execute_scenario(c,scenario,fault=fault,run_id=name+'-overlap')
        assert max(x.invocation.event_index for x in concurrent.operations)<min(
            x.completion.event_index for x in concurrent.operations)
        assert check_history(c,concurrent).status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
        assert assess_conflict(c,scenario).status=='FEASIBLE'
        assert assess_conflict(c,scenario,concurrent,check_history(c,concurrent)).status=='OBSERVED_VIOLATION'
        assert enumerate_short_history(c,concurrent).status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
        assert replay_scenario(c,scenario,concurrent,fault=fault).status=='CONFIRMED'


def test_budget_and_reachability_fail_conservatively():
    c=contract().model_copy(update={'max_actions':3})
    c=c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})
    scenarios=compile_scenarios(c)
    assert all(x.status!='READY' for x in scenarios)
    original=compile_scenarios(contract())[0]
    forged=original.__class__(original.obligation_id,'READY',original.setup[:1],original.probes,
                              original.constraint,'forged incomplete setup')
    try:execute_scenario(contract(),forged)
    except ValueError:pass
    else:assert False,'unreachable planner state executed as covered'


def test_strategy_interfaces_are_deterministic_and_candidate_blind():
    c=variant();scenario=compile_scenarios(c)[0]
    random_a=select_schedules(c,scenario,'seeded_random',seed=7)
    assert random_a==select_schedules(c,scenario,'seeded_random',seed=7)
    assert len(select_schedules(c,scenario,'bounded_exhaustive'))==3
    assert select_schedules(c,scenario,'contract_directed')[0].overlap
    assert len(select_schedules(c,scenario,'contract_directed_no_priority'))==3
    for choice in random_a:
        h=execute_scenario(c,scenario,overlap=choice.overlap,reverse=choice.reverse)
        assert check_history(c,h).status=='VALID_EXPLANATION_FOUND'
    try:select_schedules(c,scenario,'sequential_ctdws')
    except NotImplementedError:pass
    else:assert False,'missing equivalent adapter silently scored'
