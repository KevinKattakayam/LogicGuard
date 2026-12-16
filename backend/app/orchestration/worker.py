"""Allowlisted, bounded local verification subprocess. This is not a sandbox."""
import json
import os
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime, timezone
from backend.app.assurance.bundle import export_bundle, _plain
from backend.app.assurance.gate import decide
from backend.app.assurance.scopes import BASE, decide_scoped
from backend.app.intent.approval import verify_approval
from backend.app.security.manifest import validate_manifest
from .service import restore_workflow


def execute_job(config: dict) -> dict:
    verification_start=time.perf_counter()
    if config.get('test_crash'):raise RuntimeError('controlled worker crash')
    delay=config.get('test_delay',0)
    if delay:
        if not isinstance(delay,(int,float)) or not 0<=delay<=5:raise ValueError('invalid test delay')
        time.sleep(delay)
    manifest = config['manifest']
    validate_manifest(manifest)
    workflow = restore_workflow(config['row'])
    candidate = manifest['candidate_name']
    scope_id = config.get('scope_id', BASE)
    if workflow.state == 'APPROVED':
        verify_approval(workflow.request, workflow.approved)
        scoped = None
        if scope_id == BASE:
            report, records = decide(workflow.approved.contract, candidate,
                                     trace_budget=config['trace_budget'],
                                     operation_budget=config['operation_budget'])
        else:
            scoped, records = decide_scoped(workflow.approved.contract, candidate,
                scope_id=scope_id, trace_budget=config['trace_budget'],
                operation_budget=config['operation_budget'],
                interaction_trace_budget=config['interaction_trace_budget'],
                interaction_operation_budget=config['interaction_operation_budget'])
            report = scoped.base
        contract = workflow.approved.contract
        context = {'request': workflow.request, 'analysis': workflow.analysis,
                   'experiments': workflow.experiments, 'approval': workflow.approved.record,
                   'provider_error': None}
    else:
        scoped = None
        report = workflow.verify(candidate)
        records = ()
        contract = workflow.request.draft_contract
        context = None
    bundle = None
    verification_seconds=time.perf_counter()-verification_start
    serialization_start=time.perf_counter()
    if context is not None:
        with NamedTemporaryFile(suffix='.json') as temp:
            export_bundle(contract, report, records, Path(temp.name), intent_context=context,
                          scoped_report=scoped, candidate_manifest=manifest if scoped else None)
            bundle = Path(temp.name).read_text()
    serialization_seconds=time.perf_counter()-serialization_start
    validate_manifest(manifest)
    presented = _plain(report)
    if scoped is not None:
        presented.update({'decision':scoped.decision,'reason_codes':scoped.reason_codes,
                          'scope_id':scoped.scope_id,'scope_version':scoped.scope_version,
                          'interaction':_plain(scoped.interaction),
                          'blocking':_plain(scoped.blocking), 'unresolved_interaction':_plain(scoped.unresolved)})
    elif scope_id != BASE:
        presented.update({'decision':'HOLD','scope_id':scope_id,
                          'scope':'enhanced requested; approved contract unavailable',
                          'reason_codes':tuple(sorted(set(presented.get('reason_codes',())) |
                                                       {'REQUIRED_ENHANCED_APPROVAL_MISSING'})),
                          'interaction':None})
    return {'decision': scoped.decision if scoped else ('HOLD' if scope_id != BASE else report.decision),
            'report': presented, 'bundle': bundle,
            'timings':{'verification_seconds':verification_seconds,
                       'evidence_serialization_seconds':serialization_seconds},
            'finished_at': datetime.now(timezone.utc).isoformat()}


def main():
    boot_wall=time.time()
    if len(sys.argv) != 3:
        raise SystemExit(2)
    input_path, output_path = (Path(x) for x in sys.argv[1:])
    config = json.loads(input_path.read_text())
    result = execute_job(config)
    result['worker_boot_wall']=boot_wall
    temp_path = output_path.with_suffix('.pending')
    temp_path.write_text(json.dumps(result, sort_keys=True))
    os.replace(temp_path, output_path)


if __name__ == '__main__':
    main()
