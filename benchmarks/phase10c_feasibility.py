"""Bounded development-only feasibility evidence; not Phase 10D comparison."""
import json,platform,resource,time
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.concurrent.scenarios import compile_scenarios,compile_executable_obligations
from backend.app.experimental.concurrent.conflicts import conflicts,assess_conflict
from backend.app.experimental.concurrent.execute import execute_scenario
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.replay_v2 import replay_scenario


def variant(base,pending,approved):
    old=base.old_policy.model_copy(update={'approval_limit_minor':200,'aggregate_cap_minor':200})
    new=base.new_policy.model_copy(update={'approval_limit_minor':70,'aggregate_cap_minor':150})
    clauses=tuple(x.model_copy(update={'rule':pending if x.subject=='pending' else
        approved if x.subject=='approved' else x.rule}) for x in base.clauses)
    c=base.model_copy(update={'old_policy':old,'new_policy':new,'clauses':clauses})
    return c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})


def increasing(base):
    old=base.old_policy.model_copy(update={'approval_limit_minor':200,'aggregate_cap_minor':150})
    new=base.new_policy.model_copy(update={'approval_limit_minor':250,'aggregate_cap_minor':200})
    c=base.model_copy(update={'old_policy':old,'new_policy':new})
    return c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})


def run():
    overall_start=time.perf_counter()
    base=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    cases=(('checked_in',base),('decreased_preserve',variant(base,'ACTIVE_POLICY','PRESERVE_APPROVAL')),
           ('increased_preserve',increasing(base)),
           ('creation_recheck',variant(base,'CREATION_POLICY','RECHECK_ON_PAYMENT')))
    rows=[]
    for label,contract in cases:
        start=time.perf_counter();scenarios=compile_scenarios(contract)
        obligations=compile_executable_obligations(contract);planning=time.perf_counter()-start
        for scenario,obligation in zip(scenarios,obligations,strict=True):
            name=scenario.obligation_id.split(':')[-1]
            row={'configuration':label,'contract_hash':contract.authority_hash(),'obligation':name,
                 'applicability':scenario.status,'reason':scenario.reason,'constraint':scenario.constraint,
                 'derived_obligation_status':obligation.applicability,
                 'dependency_scopes':obligation.dependency_scopes,
                 'planning_seconds_amortized':planning/len(scenarios),
                 'potential_conflicts':len(conflicts(contract,*scenario.probes)) if len(scenario.probes)==2 else None}
            if scenario.status=='READY':
                start=time.perf_counter();h=execute_scenario(contract,scenario,run_id=f'{label}-{name}')
                row['candidate_seconds']=time.perf_counter()-start
                start=time.perf_counter();result=check_history(contract,h)
                row['checking_seconds']=time.perf_counter()-start
                row.update(correct_control=result.status,checker_states=result.states_explored,
                    conflict_stage=assess_conflict(contract,scenario,h,result).status,
                    candidate_operations=len(scenario.setup)+3,
                    correct_events=[(x.operation.operation_id,x.invocation.event_index,
                        x.completion.event_index,x.completion.local.reason if x.completion.local else None)
                        for x in h.operations],
                    actual_overlap=max(x.invocation.event_index for x in h.operations)<min(
                        x.completion.event_index for x in h.operations))
                if name in ('capacity_competition','same_refund_retry'):
                    fault='split_cap' if name=='capacity_competition' else 'split_retry'
                    start=time.perf_counter();mutant=execute_scenario(contract,scenario,fault=fault,
                                                              run_id=f'{label}-{name}-fault')
                    row['mutant_candidate_seconds']=time.perf_counter()-start
                    row['mutant_status']=check_history(contract,mutant).status
                    row['mutant_conflict_stage']=assess_conflict(contract,scenario,mutant,
                                                              check_history(contract,mutant)).status
                    row['mutant_candidate_operations']=len(scenario.setup)+3
                    row['mutant_events']=[(x.operation.operation_id,x.invocation.event_index,
                        x.completion.event_index,x.completion.local.reason if x.completion.local else None)
                        for x in mutant.operations]
                    row['mutant_final_ledger']=mutant.final_state.observation.ledger
                    start=time.perf_counter()
                    serial=execute_scenario(contract,scenario,fault=fault,overlap=False,
                                            run_id=f'{label}-{name}-serial')
                    row['serial_candidate_seconds']=time.perf_counter()-start
                    row['serial_candidate_operations']=len(scenario.setup)+3
                    row['mutant_serial_status']=check_history(contract,serial).status
                    start=time.perf_counter();replay=replay_scenario(contract,scenario,mutant,fault=fault)
                    row['replay_seconds']=time.perf_counter()-start
                    row['replay_status']=replay.status
                    row['replay_candidate_operations']=2*(len(scenario.setup)+3)
            rows.append(row)
    return {'schema_version':1,'phase':'10C development feasibility','rows':rows,
        'total_seconds':time.perf_counter()-overall_start,
        'environment':{'python':platform.python_version(),'platform':platform.platform(),
                       'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        'limitations':'three author-selected configurations, two injected mechanisms; no matched-budget strategy comparison'}


if __name__=='__main__':
    path=Path('benchmarks/raw/phase10c_feasibility.json')
    path.write_text(json.dumps(run(),indent=2,sort_keys=True)+'\n')
    print(path)
