"""Bounded integrated measurements on a previously locally approved change."""
import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from backend.app.orchestration.service import Orchestrator
from backend.app.security.attestation import load_private, load_public, verify_envelope
from backend.app.assurance.scopes import ENHANCED


def wait(engine, ident):
    start=time.perf_counter()
    for _ in range(500):
        row=engine.get_run(ident)
        if row['state'] in ('COMPLETED','CANCELLED','FAILED'):
            return row,time.perf_counter()-start
        time.sleep(.02)
    raise RuntimeError('bounded run polling expired')


def measure(engine,change_id,candidate,public,*,interaction_trace_budget=3):
    started=engine.start_run(change_id,1,candidate,100,1000,candidate!='correct',
                             'local-operator',ENHANCED,interaction_trace_budget,100)
    row,wall=wait(engine,started['id'])
    raw=engine.store.get_run(started['id'])
    bundle=json.loads(raw['bundle_json']) if raw['bundle_json'] else None
    interaction=(bundle or {}).get('interaction') or {}
    base=(bundle or {}).get('gate') or {}
    entries=interaction.get('entries',[])
    reduction=sum((e.get('reduction') or {}).get('additional_executions',0) for e in entries)
    diagnosis=sum((e.get('diagnosis') or {}).get('additional_executions',0) for e in entries)
    for item in (bundle or {}).get('reductions',[]):
        reduction+=(item or {}).get('additional_executions',0)
    for item in (bundle or {}).get('diagnoses',[]):
        diagnosis+=(item or {}).get('additional_executions',0)
    verify_seconds=None
    if raw['attestation_json']:
        envelope=json.loads(raw['attestation_json'])
        start=time.perf_counter()
        verify_envelope(envelope,public,expected_contract=bundle['contract_hash'],
                        expected_candidate=json.loads(raw['manifest_json'])['content_hash'],
                        expected_scope=ENHANCED)
        verify_seconds=time.perf_counter()-start
    metrics=row.get('metrics') or {}
    return {'candidate':candidate,'interaction_trace_budget':interaction_trace_budget,
        'decision':row['decision'],'state':row['state'],'wall_seconds':wall,
        'base_satisfied':len(base.get('satisfied',[])),
        'base_unresolved':len(base.get('unresolved',[])),
        'interaction_satisfied':sum(e['status']=='SATISFIED' for e in entries),
        'interaction_unresolved':sum(e['status']=='UNRESOLVED' for e in entries),
        'interaction_violated':sum(e['status']=='VIOLATED' for e in entries),
        'initial_traces':len((bundle or {}).get('executions',[]))+interaction.get('executed_traces',0),
        'initial_operations':sum(e['result']['operations_executed'] for e in (bundle or {}).get('executions',[]))+
            interaction.get('business_operations',0),
        'reference_executions':len((bundle or {}).get('executions',[]))+
            interaction.get('executed_traces',0)+sum(e['obligation']['plan'] is not None for e in entries),
        'reference_operation_applications':sum(e['result']['operations_executed'] for e in (bundle or {}).get('executions',[]))+
            interaction.get('reference_executions',0),
        'candidate_executions':len((bundle or {}).get('executions',[]))+interaction.get('executed_traces',0),
        'replay_executions':base.get('replay_executions',0)+interaction.get('replay_executions',0),
        'reduction_executions':reduction,'diagnosis_executions':diagnosis,
        'worker_startup_seconds':metrics.get('worker_startup_seconds'),
        'worker_wall_seconds':metrics.get('worker_wall_seconds'),
        'verification_seconds':metrics.get('verification_seconds'),
        'evidence_serialization_seconds':metrics.get('evidence_serialization_seconds'),
        'sign_seconds':metrics.get('sign_seconds'),
        'signature_verification_seconds':verify_seconds,
        'evidence_bytes':metrics.get('bundle_bytes'),
        'attestation_bytes':metrics.get('attestation_bytes')}


def main():
    db=Path('/tmp/logicguard-phase8a-browser.db')
    conn=sqlite3.connect(db)
    approved=conn.execute("SELECT id FROM changes WHERE state='APPROVED' ORDER BY rowid DESC LIMIT 1").fetchone()
    if approved is None:raise RuntimeError('approved browser fixture required')
    change_id=approved[0]
    engine=Orchestrator(str(db),signing_key=load_private(Path('/tmp/logicguard-phase8a-browser-private.pem')))
    public=load_public(Path('/tmp/logicguard-phase8a-browser-public.pem'))
    try:
        rows=[measure(engine,change_id,'correct',public),
              measure(engine,change_id,'stale_pending',public),
              measure(engine,change_id,'approval_bypasses_cap',public),
              measure(engine,change_id,'correct',public,interaction_trace_budget=0)]
        pending=engine.create(SimpleNamespace(title='Unreviewed control',
            requirement='Reduce approval limit from 10000 to 5000',old_limit_minor=1000000,
            new_limit_minor=500000,old_cap_minor=2000000,new_cap_minor=1200000,
            max_actions=40,max_records=12))
        rows.append(measure(engine,pending['id'],'correct',public))
        engine.test_worker_delay=2
        cancelled=engine.start_run(change_id,1,'correct',100,1000,False,
                                   'local-operator',ENHANCED,3,100)
        engine.cancel_run(cancelled['id'],'local-operator')
        cancelled_row,cancel_wall=wait(engine,cancelled['id'])
        rows.append({'candidate':'correct','scenario':'cancelled','state':cancelled_row['state'],
                     'decision':cancelled_row['decision'],'wall_seconds':cancel_wall,
                     'evidence_bytes':0,'attestation_bytes':0})
        environment={'python':__import__('platform').python_version(),
                     'sqlite':sqlite3.sqlite_version,'platform':__import__('platform').platform(),
                     'memory_gib':7.4,'worker_mode':'host-user subprocess',
                     'measurements':'single bounded local runs; initial operations exclude replay, reduction and diagnosis'}
        out={'schema_version':1,'environment':environment,'rows':rows,
             'limitations':['single runs, not statistical performance claims',
                 'reference execution count includes interaction planner witness checks; reference operation applications are separate',
                 'worker wall includes verification, serialization and process overhead']}
        Path('benchmarks/raw/phase8a_validation.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
        print(json.dumps([{'candidate':r['candidate'],'decision':r['decision'],
                           'wall_seconds':r['wall_seconds']} for r in rows]))
    finally:engine.shutdown()


if __name__=='__main__':main()
