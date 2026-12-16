"""Reproducible local/CI verification. Exit: PASS 0, HOLD 2, BLOCK 3, infrastructure 4, untrusted 5."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import diagnose as validate_contract
from backend.app.assurance.gate import decide
from backend.app.assurance.scopes import BASE, ENHANCED, SCOPES, decide_scoped
from backend.app.assurance.bundle import export_bundle, _plain
from backend.app.intent.approval import verify_approval
from backend.app.orchestration.service import restore_workflow
from backend.app.security.manifest import build_manifest, validate_manifest
from backend.app.security.attestation import load_private, load_public, sign_completed, verify_envelope

EXIT={'PASS':0,'HOLD':2,'BLOCK':3}

class InsufficientEvidence(ValueError):
    """Required approval or identity evidence does not satisfy the requested scope."""


def approved_from_db(path:Path,change_id:str):
    db=sqlite3.connect(f'file:{path}?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    row=db.execute('SELECT * FROM changes WHERE id=? ORDER BY revision DESC LIMIT 1',(change_id,)).fetchone()
    if row is None:raise ValueError('change request not found')
    workflow=restore_workflow(dict(row))
    if workflow.state!='APPROVED':raise InsufficientEvidence('latest revision is not approved')
    try:verify_approval(workflow.request,workflow.approved)
    except (ValueError,PermissionError) as exc:raise InsufficientEvidence('invalid contract approval') from exc
    audit=db.execute("SELECT principal,detail_json FROM audit_events WHERE kind='CONTRACT_APPROVED' AND object_id=? ORDER BY rowid DESC LIMIT 1",(change_id,)).fetchone()
    if audit is None or audit['principal']!=workflow.approved.record.reviewer_id or \
       json.loads(audit['detail_json']).get('contract_hash')!=workflow.approved.contract.authority_hash():
        raise InsufficientEvidence('authenticated approval audit binding unavailable')
    return workflow


def main(argv=None):
    parser=argparse.ArgumentParser()
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--contract',type=Path)
    source.add_argument('--db',type=Path)
    parser.add_argument('--change-id')
    parser.add_argument('--candidate',default='correct',choices=['correct','stale_pending','retry_reset','stale_cap',
        'approval_bypasses_cap','cross_account_cap','recheck_creation_policy'])
    parser.add_argument('--scope',choices=tuple(SCOPES),default=BASE)
    parser.add_argument('--interaction-trace-budget',type=int,default=3)
    parser.add_argument('--interaction-operation-budget',type=int,default=100)
    parser.add_argument('--expected-build')
    parser.add_argument('--expected-scope',choices=tuple(SCOPES))
    parser.add_argument('--demo-fault',action='store_true')
    parser.add_argument('--trace-budget',type=int,default=100)
    parser.add_argument('--operation-budget',type=int,default=1000)
    parser.add_argument('--output-dir',type=Path,default=Path('logicguard-ci-output'))
    parser.add_argument('--require-trusted',action='store_true')
    parser.add_argument('--signing-key',type=Path)
    parser.add_argument('--trusted-public-key',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.candidate!='correct' and not args.demo_fault:raise ValueError('controlled faults require --demo-fault')
        if not 1<=args.trace_budget<=100 or not 1<=args.operation_budget<=1000:raise ValueError('budget out of bounds')
        workflow=None
        if args.db:
            if not args.change_id:raise ValueError('--change-id is required with --db')
            workflow=approved_from_db(args.db,args.change_id)
            contract=workflow.approved.contract
        else:
            contract=TransitionContract.model_validate_json(args.contract.read_text())
            if validate_contract(contract):raise ValueError('invalid approved contract')
        manifest=build_manifest(args.candidate)
        if not 0<=args.interaction_trace_budget<=3 or not 0<=args.interaction_operation_budget<=100:
            raise ValueError('interaction budget out of bounds')
        if args.expected_scope and args.expected_scope!=args.scope:
            raise InsufficientEvidence('scope identity mismatch')
        scoped=None
        if args.scope==BASE:
            report,records=decide(contract,args.candidate,trace_budget=args.trace_budget,operation_budget=args.operation_budget)
        else:
            scoped,records=decide_scoped(contract,args.candidate,scope_id=args.scope,
                trace_budget=args.trace_budget,operation_budget=args.operation_budget,
                interaction_trace_budget=args.interaction_trace_budget,
                interaction_operation_budget=args.interaction_operation_budget)
            report=scoped.base
        validate_manifest(manifest)
        if args.expected_build and args.expected_build!=manifest['content_hash']:
            raise InsufficientEvidence('candidate build identity mismatch')
        args.output_dir.mkdir(parents=True,exist_ok=True)
        evidence_path=args.output_dir/'evidence.json'
        context={'request':workflow.request,'analysis':workflow.analysis,'experiments':workflow.experiments,
                 'approval':workflow.approved.record,'provider_error':None} if workflow else None
        export_bundle(contract,report,records,evidence_path,intent_context=context,
                      scoped_report=scoped,candidate_manifest=manifest if scoped else None)
        (args.output_dir/'candidate-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        attestation=None
        if args.signing_key and workflow:
            private=load_private(args.signing_key)
            attestation=sign_completed(evidence_path.read_text(),manifest,'ci-local-execution',workflow.approved.record.reviewer_id,private)
            (args.output_dir/'attestation.json').write_text(json.dumps(attestation,indent=2,sort_keys=True)+'\n')
        trusted=False
        if attestation and args.trusted_public_key:
            result=verify_envelope(attestation,load_public(args.trusted_public_key),
                                   expected_contract=contract.authority_hash(),expected_candidate=manifest['content_hash'],
                                   expected_scope=args.scope)
            trusted=result['trusted_release_eligible']
        decision=scoped.decision if scoped else report.decision
        reasons=scoped.reason_codes if scoped else report.reason_codes
        summary={'decision':decision,'reason_codes':reasons,'scope_id':args.scope,'contract_hash':contract.authority_hash(),
                 'candidate_manifest_digest':manifest['content_hash'],'authenticated_approval':workflow is not None,
                 'signed':attestation is not None,'trusted_release_eligible':trusted,
                 'executed_traces':report.executed_traces,'unresolved':len(report.unresolved),
                 'interaction':({'decision':scoped.interaction.decision,
                    'executed_traces':scoped.interaction.executed_traces,
                    'unresolved':len(scoped.interaction.unresolved),
                    'blocking':len(scoped.interaction.blocking)} if scoped and scoped.interaction else None)}
        (args.output_dir/'summary.json').write_text(json.dumps(_plain(summary),indent=2,sort_keys=True)+'\n')
        (args.output_dir/'summary.md').write_text(f"# LogicGuard CI assurance\n\nScope: `{args.scope}`. Decision: **{decision}**\n\nContract: `{contract.authority_hash()}`\n\nCandidate manifest: `{manifest['content_hash']}`\n\nExecuted base traces: {report.executed_traces}; unresolved base subcases: {len(report.unresolved)}.\n\nSigned: {attestation is not None}; trusted release eligible: {trusted}.\n")
        print(json.dumps(_plain(summary),sort_keys=True))
        if args.require_trusted and not trusted:return 5
        return EXIT[decision]
    except InsufficientEvidence as exc:
        args.output_dir.mkdir(parents=True,exist_ok=True)
        summary={'decision':'HOLD','reason_codes':['REQUIRED_IDENTITY_OR_APPROVAL_EVIDENCE_INSUFFICIENT'],
                 'scope_id':args.scope,'detail':str(exc)[:200],'signed':False,
                 'trusted_release_eligible':False}
        (args.output_dir/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
        print(json.dumps(summary,sort_keys=True))
        return 2
    except (ValueError,PermissionError,OSError,sqlite3.Error,KeyError) as exc:
        print(json.dumps({'error':type(exc).__name__,'message':str(exc)[:200]}),file=sys.stderr)
        return 4

if __name__=='__main__':raise SystemExit(main())
