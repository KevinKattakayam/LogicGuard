"""Separate Phase 3 evaluation; never overwrites Phase 2 historical raw results."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from benchmarks.run import CONFIGS, fixture, benchmark
from backend.app.planner.synthesis import synthesize, make_plan
from backend.app.verification.engine import execute
from backend.app.assurance.replay import confirm
from backend.app.assurance.minimize import minimize
from backend.app.assurance.diagnosis import diagnose
from backend.app.assurance.gate import decide
from backend.app.assurance.bundle import export_bundle, load_bundle

CASES=(("stale_pending","pending"),("revoke_approval","prior_approval"),
       ("retry_reset","retry"),("reopen_rejected","rejected"),("stale_cap","aggregate"))


def padded(contract,plan):
    specs=[("CREATE","irrelevant","a2",1,None)]
    specs += [(o.kind,o.refund_id,o.account_id,o.amount_minor,o.actor_role) for o in plan.operations]
    return make_plan(contract,plan.obligation_id.rsplit(':',1)[-1],specs,plan.activation_index+1,"padding for reduction evaluation")


def run():
    contract=fixture(*CONFIGS[0])
    plans=synthesize(contract)
    reductions=[]; diagnoses=[]
    for fault,name in CASES:
        plan=next(p for p in plans if p.obligation_id.endswith(':'+name) and execute(contract,p,fault).discrepancies)
        original=padded(contract,plan)
        confirmation=confirm(contract,original,fault)
        reduction=minimize(contract,original,fault,confirmation,attempt_budget=100)
        single=minimize(contract,original,fault,confirmation,attempt_budget=100,chunk_deletion=False)
        reductions.append({"fault":fault,"original_length":reduction.original_length,
            "reduced_length":reduction.reduced_length,"status":reduction.status,
            "same_fingerprint":reduction.final_replay is not None and reduction.final_replay.target_fingerprint==confirmation.target_fingerprint,
            "replay_status":reduction.final_replay.status if reduction.final_replay else None,
            "attempts":reduction.attempts,"additional_executions":reduction.additional_executions,
            "seconds":round(reduction.seconds,6),"budget_exhausted":reduction.budget_exhausted,
            "single_deletion_baseline":{"reduced_length":single.reduced_length,"status":single.status,
                "attempts":single.attempts,"additional_executions":single.additional_executions,
                "seconds":round(single.seconds,6),"replay_status":single.final_replay.status if single.final_replay else None}})
        adaptive=diagnose(contract,plan,confirm(contract,plan,fault),fault,execution_budget=3)
        exhaustive=diagnose(contract,plan,confirm(contract,plan,fault),fault,
                             execution_budget=5,include_old_fixed=True)
        diagnoses.append({"fault":fault,"adaptive_supported":adaptive.supported,
            "adaptive_unresolved":adaptive.unresolved,"adaptive_executions":adaptive.additional_executions,
            "adaptive_operations":adaptive.operations,"adaptive_seconds":round(adaptive.seconds,6),
            "exhaustive_supported":exhaustive.supported,"exhaustive_unresolved":exhaustive.unresolved,
            "exhaustive_executions":exhaustive.additional_executions,
            "exhaustive_operations":exhaustive.operations,
            "exhaustive_seconds":round(exhaustive.seconds,6)})
    gates=[]
    for label,candidate,kwargs in (("correct","correct",{}),("fault","stale_pending",{}),
            ("missing","correct",{"trace_budget":1}),("budget","correct",{"operation_budget":0}),
            ("stale_identity","correct",{"supplied_candidate_id":"other"})):
        report,records=decide(contract,candidate,**kwargs)
        gates.append({"case":label,"expected":{"correct":"PASS","fault":"BLOCK"}.get(label,"HOLD"),
            "actual":report.decision,"satisfied":len(report.satisfied),"unresolved":len(report.unresolved),
            "blocking":len(report.blocking),"executions":report.executed_traces,"replays":report.replay_executions})
    draft=contract.model_copy(update={"approval":contract.approval.model_copy(update={"status":"DRAFT"})})
    gates.append({"case":"unapproved","expected":"HOLD","actual":decide(draft,'correct')[0].decision})
    path=Path('/tmp/logicguard-phase3-evaluation-bundle.json')
    good,records=decide(contract,'correct')
    export_bundle(contract,good,records,path)
    gates.append({"case":"bundle_valid","expected":"PASS","actual":load_bundle(path)["gate"]["decision"]})
    tampered=json.loads(path.read_text());tampered['candidate_id']='tampered';path.write_text(json.dumps(tampered))
    try:
        load_bundle(path)
        result="PASS"
    except ValueError:
        result="HOLD"
    gates.append({"case":"bundle_tampered","expected":"HOLD","actual":result})
    sensitivity=[]
    for seed in (17,23):
        rows=benchmark(trace_budget=40,operation_budget=400,seed=seed)
        sensitivity.extend(rows)
    return {"schema_version":1,"reduction":reductions,"diagnosis":diagnoses,"gates":gates,
            "sensitivity":{"trace_budget":40,"operation_budget":400,"seeds":[17,23],"rows":sensitivity}}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=Path('benchmarks/raw/phase3.json'))
    args=parser.parse_args()
    result=run();args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print('reductions',[(r['fault'],r['original_length'],r['reduced_length'],r['status']) for r in result['reduction']])
    print('gates',[(r['case'],r['actual']) for r in result['gates']])
    for method in sorted({r['method'] for r in result['sensitivity']['rows']}):
        rows=[r for r in result['sensitivity']['rows'] if r['method']==method]
        print('sensitivity',method,sum(r['detected'] for r in rows if r['applicable_fault']),'/',sum(r['applicable_fault'] for r in rows),
              'traces',sum(r['executed_traces'] for r in rows),'ops',sum(r['business_operations'] for r in rows))

if __name__=='__main__':
    main()
