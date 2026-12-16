"""Frozen author-created interaction evaluation; does not overwrite history."""
import argparse
import json
import random
from pathlib import Path
from time import perf_counter
from benchmarks.run import fixture, fixed_plan
from backend.app.planner.synthesis import synthesize
from backend.app.planner.interactions import synthesize_interactions
from backend.app.verification.baselines import all_interior_cuts
from backend.app.verification.engine import execute
from backend.app.reference.model import ReferenceModel

CONFIGS = (
    ('interaction_dev_drop',1000000,500000,2500000,1200000,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
    ('interaction_dev_increase',500000,850000,900000,1400000,'CREATION_POLICY','RECHECK_ON_PAYMENT'),
    ('interaction_hold_drop',730017,410009,1830047,820031,'CREATION_POLICY','PRESERVE_APPROVAL'),
    ('interaction_hold_increase',410009,750019,900011,1370027,'ACTIVE_POLICY','RECHECK_ON_PAYMENT'),
)
SUPPLEMENTAL = ('supplemental_recheck_drop',1000000,500000,2000000,1200000,'ACTIVE_POLICY','RECHECK_ON_PAYMENT')
FAULTS = ('correct','approval_bypasses_cap','cross_account_cap','recheck_creation_policy')
METHODS = ('fixed','all_interior_cuts','seeded_random','ctdws','interaction_unprioritized','interaction_directed')


def applicable(contract, fault):
    if fault=='correct': return False, 'correct negative control'
    if fault=='approval_bypasses_cap':
        return (contract.rule('approved')=='PRESERVE_APPROVAL',
                'requires an old approval preserved across activation')
    if fault=='cross_account_cap': return True, 'account-specific active cap remains mandatory'
    if fault=='recheck_creation_policy':
        result=(contract.rule('approved')=='RECHECK_ON_PAYMENT' and
                contract.old_policy.approval_limit_minor>contract.new_policy.approval_limit_minor and
                contract.new_policy.approval_limit_minor+1<=contract.new_policy.aggregate_cap_minor)
        return result,'requires an old-approved amount above new limit and within new cap'
    raise ValueError(fault)


def valid_cut(contract, plan):
    oracle=ReferenceModel(contract)
    try:
        observations=tuple(oracle.apply(op) for op in plan.operations)
    except ValueError:
        return False
    return (all(x.accepted for x in observations[:plan.activation_index+1]) and
            any(op.kind!='ACTIVATE' for op in plan.operations[:plan.activation_index]) and
            any(op.kind!='ACTIVATE' for op in plan.operations[plan.activation_index+1:]))


def pool(contract, method, seed):
    base=synthesize(contract)
    compounds=tuple(x.plan for x in synthesize_interactions(contract) if x.plan)
    all_base=base+compounds
    if method=='ctdws': return base
    if method=='interaction_unprioritized': return all_base
    if method=='interaction_directed': return compounds+base
    if method=='fixed': return tuple(fixed_plan(contract,p,new) for p in all_base for new in (False,True))
    groups=tuple(tuple(p for p in all_interior_cuts(contract,base_plan) if valid_cut(contract,p))
                 for base_plan in all_base)
    cuts=tuple(group[i] for i in range(max(map(len,groups),default=0))
               for group in groups if i<len(group))
    if method=='all_interior_cuts': return cuts
    if method=='seeded_random':
        rng=random.Random(seed)
        return tuple(rng.choice(cuts) for _ in range(80)) if cuts else ()
    raise ValueError(method)


def run(regime='matched', seed=17):
    if regime not in ('matched','sensitivity'): raise ValueError(regime)
    trace_budget,operation_budget=(24,160) if regime=='matched' else (80,600)
    rows=[]
    for config in CONFIGS+(SUPPLEMENTAL,):
        contract=fixture(*config)
        interaction_obligations=synthesize_interactions(contract)
        interaction_by_trace={x.plan.trace_id:x for x in interaction_obligations if x.plan}
        ready_interactions=sum(x.status=='READY' for x in interaction_obligations)
        for fault in FAULTS:
            applies,why=applicable(contract,fault)
            for method in METHODS:
                start=perf_counter();plans=pool(contract,method,seed)
                traces=ops=detected=invalid=0
                detected_ids=[];executed=[];interactions_exercised=set();interactions_satisfied=set();interactions_violated=set()
                for plan in plans:
                    if traces>=trace_budget: break
                    if ops+len(plan.operations)>operation_budget: continue
                    result=execute(contract,plan,None if fault=='correct' else fault)
                    traces+=1;ops+=result.operations_executed
                    if result.status!='COMPLETE': invalid+=1
                    if result.discrepancies:
                        detected=1;detected_ids.append(plan.trace_id)
                    compound=interaction_by_trace.get(plan.trace_id)
                    if (compound and result.status=='COMPLETE' and result.expected and
                        result.expected[-1].reason==compound.expected_probe):
                        interactions_exercised.add(compound.id)
                        (interactions_violated if result.discrepancies else interactions_satisfied).add(compound.id)
                    executed.append(plan.trace_id)
                rows.append({'config':config[0], 'fixture_group':'supplemental' if config==SUPPLEMENTAL else
                    'held_out' if config[0].startswith('interaction_hold') else 'development',
                    'fault':fault,'applicable':applies,'applicability_reason':why,'method':method,'regime':regime,
                    'seed':seed,'trace_budget':trace_budget,'operation_budget':operation_budget,
                    'planned_traces':len(plans),'executed_traces':traces,'business_operations':ops,
                    'reference_executions':ops,'candidate_executions':ops,'detected':detected,
                    'interaction_ready':ready_interactions,
                    'interaction_exercised':len(interactions_exercised),
                    'interaction_satisfied':len(interactions_satisfied),
                    'interaction_violated':len(interactions_violated),
                    'interaction_unresolved':ready_interactions-len(interactions_exercised),
                    'interaction_constructive_reference_steps':sum(x.reference_executions for x in interaction_obligations),
                    'search_states_explored':0,
                    'correct_control_discrepancy':int(fault=='correct' and detected>0),
                    'invalid_executions':invalid,'budget_exhausted':len(plans)>traces,
                    'unresolved_applicable':int(applies and not detected),
                    'detected_trace_ids':detected_ids,'executed_trace_ids':executed,
                    'seconds':round(perf_counter()-start,6)})
    return rows


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--regime',choices=('matched','sensitivity'),default='matched')
    parser.add_argument('--seeds',type=int,nargs='+',default=[17,23,41])
    parser.add_argument('--output',type=Path,default=Path('benchmarks/raw/phase7_matched.json'))
    args=parser.parse_args()
    if len(args.seeds)>5 or any(x<0 for x in args.seeds): parser.error('one to five nonnegative seeds required')
    rows=[r for seed in args.seeds for r in run(args.regime,seed)]
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps({'schema_version':1,'protocol':'benchmarks/PHASE7_PROTOCOL.md',
        'regime':args.regime,'seeds':args.seeds,'rows':rows},indent=2,sort_keys=True)+'\n')
    for method in METHODS:
        subset=[r for r in rows if r['method']==method and r['fixture_group']!='supplemental']
        applicable_rows=[r for r in subset if r['applicable']]
        print(method,'detected',sum(r['detected'] for r in applicable_rows),'/',len(applicable_rows),
              'controls',sum(r['correct_control_discrepancy'] for r in subset),
              'traces',sum(r['executed_traces'] for r in subset),
              'ops',sum(r['business_operations'] for r in subset),
              'seconds',round(sum(r['seconds'] for r in subset),3))


if __name__=='__main__': main()
