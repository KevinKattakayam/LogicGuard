"""Deterministic local assurance CLI. No LLM or external payment calls."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.contracts.validation import diagnose as validate_contract
from backend.app.planner.synthesis import Plan, synthesize
from backend.app.assurance.gate import decide
from backend.app.assurance.bundle import export_bundle, load_bundle, _plain
from backend.app.assurance.replay import confirm
from backend.app.assurance.minimize import minimize
from backend.app.assurance.diagnosis import diagnose
from backend.app.assurance.finding import build_finding
from backend.app.verification.engine import execute
from backend.app.intent.models import ChangeRequest
from backend.app.intent.workflow import IntentWorkflow
from backend.app.intent.provider import APIProvider

FAULTS=("stale_pending","revoke_approval","retry_reset","reopen_rejected","stale_cap")


def _contract(path):
    return TransitionContract.model_validate_json(Path(path).read_text())


def _source(args):
    if args.bundle:
        data=load_bundle(Path(args.bundle))
        contract=TransitionContract.model_validate_json(json.dumps(data["contract"]))
        candidate=data["candidate_id"]
        entry=next((x for x in data["executions"] if x["result"]["discrepancies"]),None)
        if entry is None:
            raise ValueError("bundle contains no discrepancy witness")
        p=entry["plan"]
        plan=Plan(p["trace_id"],p["obligation_id"],
                  tuple(TypedOperation.model_validate_json(json.dumps(o)) for o in p["operations"]),
                  p["activation_index"],p["reason"],p["status"])
        return contract,candidate,plan
    contract=_contract(args.contract)
    candidate=args.candidate
    if candidate in FAULTS and not args.demo_fault:
        raise ValueError("fault variants require --demo-fault")
    options=[p for p in synthesize(contract) if p.obligation_id.endswith(':'+args.obligation)]
    if not options:
        raise ValueError("no plan for obligation")
    plan=next((p for p in options if execute(contract,p,candidate if candidate!="correct" else None).discrepancies),options[0])
    return contract,candidate,plan


def main(argv=None):
    parser=argparse.ArgumentParser(prog="logicguard")
    sub=parser.add_subparsers(dest="command",required=True)
    v=sub.add_parser("validate");v.add_argument("contract")
    for name in ("intent-analyze","intent-experiments","intent-review"):
        p=sub.add_parser(name);p.add_argument("request");p.add_argument("--json",action="store_true")
        if name=="intent-analyze":
            p.add_argument("--live",action="store_true");p.add_argument("--offline-fallback",action="store_true")
        if name=="intent-review":
            p.add_argument("--pending",required=True,choices=("ACTIVE_POLICY","CREATION_POLICY"))
            p.add_argument("--approved",required=True,choices=("PRESERVE_APPROVAL","RECHECK_ON_PAYMENT"))
            p.add_argument("--reviewer",required=True);p.add_argument("--event",required=True)
            p.add_argument("--candidate",default="correct");p.add_argument("--demo-fault",action="store_true")
            p.add_argument("--output",type=Path)
    for name in ("verify","export"):
        p=sub.add_parser(name);p.add_argument("contract");p.add_argument("--candidate",default="correct");p.add_argument("--demo-fault",action="store_true")
        p.add_argument("--trace-budget",type=int,default=100);p.add_argument("--operation-budget",type=int,default=1000)
        p.add_argument("--output",type=Path);p.add_argument("--json",action="store_true")
    p=sub.add_parser("inspect");p.add_argument("bundle",type=Path);p.add_argument("--json",action="store_true")
    for name in ("finding","replay","minimize","diagnose"):
        p=sub.add_parser(name);p.add_argument("--bundle");p.add_argument("--contract");p.add_argument("--candidate",default="correct")
        p.add_argument("--obligation",default="pending");p.add_argument("--demo-fault",action="store_true")
        p.add_argument("--json",action="store_true")
    args=parser.parse_args(argv)
    try:
        if args.command.startswith('intent-'):
            request=ChangeRequest.model_validate_json(Path(args.request).read_text())
            workflow=IntentWorkflow(request)
            provider=APIProvider(allow_live=True) if args.command=='intent-analyze' and args.live else None
            analysis=workflow.analyze(provider,offline_fallback=args.offline_fallback if args.command=='intent-analyze' else False)
            if args.command=='intent-analyze':
                output=_plain(analysis) if args.json else {'status':workflow.state,'hypotheses':[(h.field,h.value,h.origin) for h in analysis.hypotheses],
                    'ambiguities':[a.ambiguity_id for a in analysis.ambiguities],
                    'conflicts':[c.conflict_id for c in workflow.conflicts()], 'provider_error':workflow.provider_error}
                print(json.dumps(output,indent=2));return 0 if workflow.state=='ANALYZED' else 2
            experiments=workflow.distinguishing_experiments()
            if args.command=='intent-experiments':
                output=_plain(experiments) if args.json else {'status':experiments.status,
                    'experiments':[(e.field,e.activation_index,len(e.operations)) for e in experiments.experiments],
                    'reference_executions':experiments.reference_executions}
                print(json.dumps(output,indent=2));return 0 if experiments.status in ('DISTINGUISHED','NO_AMBIGUITY') else 2
            if args.candidate in FAULTS and not args.demo_fault:
                raise ValueError('fault variants require --demo-fault')
            selected={field:next(h.hypothesis_id for h in analysis.hypotheses if h.field==field and h.value==value)
                      for field,value in (('pending',args.pending),('approved',args.approved))}
            workflow.select(selected)
            approval=workflow.approve(args.reviewer,args.event)
            report=workflow.verify(args.candidate)
            digest=workflow.export(args.output) if args.output else None
            output={'decision':report.decision,'reason_codes':report.reason_codes,
                'contract_hash':approval.record.contract_hash,'reviewer':approval.record.reviewer_id,
                'bundle_hash':digest,'satisfied':len(report.satisfied)}
            print(json.dumps(output,indent=2));return {'PASS':0,'HOLD':2,'BLOCK':3}[report.decision]
        if args.command=="validate":
            errors=validate_contract(_contract(args.contract))
            print(json.dumps([e.model_dump() for e in errors],indent=2))
            return 0 if not errors else 2
        if args.command=="inspect":
            data=load_bundle(args.bundle)
            print(json.dumps(data if args.json else {"decision":data["gate"]["decision"],"content_hash":data["content_hash"],
                "candidate_id":data["candidate_id"],"executions":len(data["executions"])},indent=2))
            return 0
        if args.command in ("verify","export"):
            if args.candidate in FAULTS and not args.demo_fault:
                raise ValueError("fault variants require --demo-fault")
            c=_contract(args.contract)
            report,records=decide(c,args.candidate,trace_budget=args.trace_budget,operation_budget=args.operation_budget)
            if args.command=="export" or args.output:
                if not args.output:
                    raise ValueError("--output required for export")
                digest=export_bundle(c,report,records,args.output)
            else:
                digest=None
            output=_plain(report) if args.json else {"decision":report.decision,"reasons":report.reason_codes,
                "satisfied":len(report.satisfied),"unresolved":len(report.unresolved),
                "blocking":len(report.blocking),"bundle_hash":digest}
            print(json.dumps(output,indent=2))
            return {"PASS":0,"HOLD":2,"BLOCK":3}[report.decision]
        if not args.bundle and not args.contract:
            raise ValueError("--bundle or --contract required")
        c,candidate,plan=_source(args)
        initial=execute(c,plan,None if candidate=="correct" else candidate)
        if args.command=="finding":
            output=_plain(build_finding(c,plan,candidate,confirm(c,plan,candidate,initial))) if initial.discrepancies else {"status":"NO_FINDING"}
        else:
            replay=confirm(c,plan,candidate,initial)
            if args.command=="replay":
                output=_plain(replay)
            elif args.command=="minimize":
                output=_plain(minimize(c,plan,candidate,replay))
            else:
                output=_plain(diagnose(c,plan,replay,candidate))
        if not args.json and isinstance(output,dict):
            if args.command=="finding" and "discrepancy" in output:
                output={"reproduction_status":output["reproduction_status"],
                        "obligation":output["obligation_id"],
                        "fingerprint":output["discrepancy"]["fingerprint"],
                        "affected_fields":output["discrepancy"]["affected_fields"]}
            else:
                output={k:v for k,v in output.items() if k in ("status","reason","fingerprint","original_length","reduced_length","attempts","supported","unresolved","additional_executions")}
        print(json.dumps(output,indent=2,default=str))
        return 0
    except (ValueError,OSError,KeyError,StopIteration) as exc:
        print(json.dumps({"error":str(exc)}))
        return 4

if __name__=="__main__":
    raise SystemExit(main())
