"""Persistent application orchestration around the existing intent and gate engines."""
import json
import os
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from threading import RLock
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from backend.app.contracts.models import (PolicySnapshot,TransitionContract,TransitionClause,
    ProtectedInvariant,PolicyChange,ContractApproval)
from backend.app.intent.models import ChangeRequest,RequirementSource,IntentAnalysisResult,ApprovalRecord,DistinguishingExperiment
from backend.app.intent.disambiguation import DisambiguationResult
from backend.app.intent.workflow import IntentWorkflow
from backend.app.intent.approval import ApprovedIntent,verify_approval
from backend.app.assurance.gate import decide
from backend.app.assurance.bundle import export_bundle,load_bundle,_plain
from backend.app.intent.provider import APIProvider
from .store import Store
from backend.app.security.manifest import ROOT,build_manifest,validate_manifest
from backend.app.security.attestation import sign_completed

DEMO_CANDIDATES={'correct','stale_pending','retry_reset','stale_cap',
                 'approval_bypasses_cap','cross_account_cap','recheck_creation_policy'}

def restore_workflow(row):
    request=ChangeRequest.model_validate_json(row['request_json'])
    workflow=IntentWorkflow(request)
    workflow.state=row['state']
    if row['analysis_json']:
        workflow.analysis=IntentAnalysisResult.model_validate_json(row['analysis_json'])
    if row['experiments_json']:
        d=json.loads(row['experiments_json'])
        workflow.experiments=DisambiguationResult(d['status'],tuple(DistinguishingExperiment.model_validate_json(json.dumps(e))
            for e in d['experiments']),tuple(tuple(p) for p in d['unresolved_pairs']),d['reference_executions'],
            d['candidate_traces'],d['reason'])
    if row['selection_json']:workflow.selection=json.loads(row['selection_json'])
    if row['approval_json']:
        record=ApprovalRecord.model_validate_json(row['approval_json'])
        contract=TransitionContract.model_validate_json(row['contract_json'])
        workflow.approved=ApprovedIntent(contract,record)
    return workflow



class Orchestrator:
    def __init__(self,db_path: str,*,enable_live=False,max_concurrent=2,signing_key=None,
                 test_worker_delay=0,test_worker_crash=False,worker_timeout=60):
        if not 0<worker_timeout<=300 or not 1<=max_concurrent<=4:
            raise ValueError('worker bounds out of range')
        self.store=Store(db_path)
        self.enable_live=enable_live
        self.pool=ThreadPoolExecutor(max_workers=max_concurrent,thread_name_prefix='logicguard-run')
        self.slots=BoundedSemaphore(max_concurrent)
        self.signing_key=signing_key
        self.test_worker_delay=test_worker_delay
        self.test_worker_crash=test_worker_crash
        self.worker_timeout=worker_timeout
        self.processes={}
        self.process_lock=RLock()

    def _draft(self,ident,revision,payload):
        old=PolicySnapshot(version=f'{ident}-r{revision}-old',approval_limit_minor=payload.old_limit_minor,
            aggregate_cap_minor=payload.old_cap_minor)
        new=PolicySnapshot(version=f'{ident}-r{revision}-new',approval_limit_minor=payload.new_limit_minor,
            aggregate_cap_minor=payload.new_cap_minor)
        rules=(('pending','ACTIVE_POLICY'),('approved','PRESERVE_APPROVAL'),
               ('completed','SETTLED_AND_IDEMPOTENT'),('rejected','TERMINAL'),('aggregate','ACTIVE_CAP_NEW_PAYOUTS'))
        contract=TransitionContract(contract_id=f'{ident}-r{revision}',old_policy=old,new_policy=new,
            change=PolicyChange(from_version=old.version,to_version=new.version,activation_id=f'{ident}-r{revision}-activation'),
            clauses=tuple(TransitionClause(subject=s,rule=r) for s,r in rules),
            invariants=tuple(ProtectedInvariant(rule_id=i) for i in
                ('NO_DUPLICATE_PAYOUT','REJECTED_TERMINAL','SETTLED_PRESERVED','ACTIVE_CAP')),
            approval=ContractApproval(status='DRAFT'),fixture_id=f'{ident}-r{revision}-empty',
            max_actions=payload.max_actions,max_records=payload.max_records)
        source=RequirementSource.from_text(f'{ident}-source','requirement',f'r{revision}',payload.requirement)
        return ChangeRequest(request_id=f'{ident}-r{revision}',sources=(source,),draft_contract=contract)

    def create(self,payload):
        ident=uuid4().hex
        request=self._draft(ident,1,payload)
        self.store.create_change(payload.title,request.model_dump_json(),ident,1)
        return self.get_change(ident)

    def revise(self,ident,payload,expected_revision):
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        if row['revision']!=expected_revision:raise ValueError('stale revision')
        rev=expected_revision+1
        request=self._draft(ident,rev,payload)
        self.store.create_change(payload.title,request.model_dump_json(),ident,rev)
        return self.get_change(ident)

    def get_change(self,ident,revision=None):
        row=self.store.get_change(ident,revision)
        if row is None:raise KeyError('change not found')
        return self._present(row)

    def _present(self,row):
        request=ChangeRequest.model_validate_json(row['request_json'])
        return {'id':row['id'],'revision':row['revision'],'title':row['title'],'state':row['state'],
            'request':request.model_dump(mode='json'),
            'analysis':json.loads(row['analysis_json']) if row['analysis_json'] else None,
            'experiments':json.loads(row['experiments_json']) if row['experiments_json'] else None,
            'selection':json.loads(row['selection_json']) if row['selection_json'] else None,
            'approval':json.loads(row['approval_json']) if row['approval_json'] else None,
            'contract':json.loads(row['contract_json']) if row['contract_json'] else None,
            'created_at':row['created_at']}

    def list_changes(self):return [self._present(r) for r in self.store.list_changes()]

    def list_revisions(self,ident):
        rows=self.store.list_revisions(ident)
        if not rows:raise KeyError('change not found')
        return [self._present(r) for r in rows]

    def _workflow(self,row):
        return restore_workflow(row)

    def analyze(self,ident,mode='offline'):
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        if row['state']=='APPROVED':raise ValueError('approved revision is immutable; create a new revision')
        workflow=self._workflow(row)
        if mode=='live':
            if not self.enable_live:raise PermissionError('live provider unavailable')
            result=workflow.analyze(APIProvider(allow_live=True))
        elif mode=='offline':result=workflow.analyze()
        else:raise ValueError('unsupported analysis mode')
        self.store.update_change(ident,row['revision'],analysis_json=result.model_dump_json(),
                                 experiments_json=None,selection_json=None,state=workflow.state)
        return self.get_change(ident)

    def experiments(self,ident):
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        if row['state']=='APPROVED':raise ValueError('approved revision is immutable; create a new revision')
        workflow=self._workflow(row)
        result=workflow.distinguishing_experiments()
        self.store.update_change(ident,row['revision'],experiments_json=json.dumps(_plain(result)))
        return self.get_change(ident)

    def select(self,ident,selection):
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        if row['state']=='APPROVED':raise ValueError('approved revision is immutable; create a new revision')
        workflow=self._workflow(row)
        workflow.select(selection)
        self.store.update_change(ident,row['revision'],selection_json=json.dumps(selection,sort_keys=True),state=workflow.state)
        return self.get_change(ident)

    def approve(self,ident,reviewer,event):
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        workflow=self._workflow(row)
        approved=workflow.approve(reviewer,event)
        self.store.update_change(ident,row['revision'],approval_json=approved.record.model_dump_json(),
            contract_json=approved.contract.model_dump_json(),state='APPROVED')
        return self.get_change(ident)

    def start_run(self,ident,revision,candidate,trace_budget,operation_budget,demo=False,principal='local-operator',
                  scope_id='BASE_TRANSITION_V1',interaction_trace_budget=3,interaction_operation_budget=100):
        from backend.app.assurance.scopes import SCOPES
        if scope_id not in SCOPES:raise ValueError('unsupported assurance scope')
        if not 0<=interaction_trace_budget<=3 or not 0<=interaction_operation_budget<=100:
            raise ValueError('interaction budget out of bounds')
        row=self.store.get_change(ident)
        if row is None:raise KeyError('change not found')
        if row['revision']!=revision:raise ValueError('stale revision')
        if candidate not in DEMO_CANDIDATES or (candidate!='correct' and not demo):
            raise PermissionError('candidate not on controlled demonstration allowlist')
        if not (1<=trace_budget<=100 and 1<=operation_budget<=1000):raise ValueError('execution budget out of bounds')
        if not self.slots.acquire(blocking=False):raise RuntimeError('concurrent run limit reached')
        try:
            manifest=build_manifest(candidate)
            run_id=self.store.create_run(ident,revision,candidate,principal,json.dumps(manifest,sort_keys=True),scope_id)
            self.pool.submit(self._run,run_id,row,manifest,trace_budget,operation_budget,
                             scope_id,interaction_trace_budget,interaction_operation_budget)
        except Exception:
            self.slots.release()
            raise
        return self.get_run(run_id)

    def _run(self,run_id,row,manifest,trace_budget,operation_budget,scope_id,
             interaction_trace_budget,interaction_operation_budget):
        try:
            if not self.store.mark_running_if_queued(run_id):
                self.store.finish_if_active(run_id)
                return
            with TemporaryDirectory(prefix='logicguard-worker-') as temporary:
                input_path=Path(temporary)/'input.json';output_path=Path(temporary)/'output.json'
                input_path.write_text(json.dumps({'row':row,'manifest':manifest,
                    'trace_budget':trace_budget,'operation_budget':operation_budget,
                    'scope_id':scope_id,'interaction_trace_budget':interaction_trace_budget,
                    'interaction_operation_budget':interaction_operation_budget,
                    'test_delay':self.test_worker_delay,'test_crash':self.test_worker_crash},sort_keys=True))
                environment={'PATH':os.environ.get('PATH','/usr/bin:/bin'),
                             'PYTHONPATH':str(ROOT),'PYTHONIOENCODING':'utf-8'}
                launch_wall=time.time();launch_tick=time.perf_counter()
                process=subprocess.Popen([sys.executable,'-m','backend.app.orchestration.worker',
                    str(input_path),str(output_path)],cwd=ROOT,env=environment,
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                with self.process_lock:self.processes[run_id]=process
                if self.store.get_run(run_id)['state']=='CANCELLATION_REQUESTED':
                    process.terminate()
                try:_,stderr=process.communicate(timeout=self.worker_timeout)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:process.communicate(timeout=3)
                    except subprocess.TimeoutExpired:process.kill();process.communicate(timeout=3)
                    self.store.finish_if_active(run_id,state='FAILED',stage='TIMEOUT',error_code='WORKER_TIMEOUT',
                                                finished_at=datetime.now(timezone.utc).isoformat())
                    return
                finally:
                    with self.process_lock:self.processes.pop(run_id,None)
                if self.store.get_run(run_id)['state']=='CANCELLATION_REQUESTED':
                    self.store.finish_if_active(run_id)
                    return
                if process.returncode!=0 or not output_path.is_file():
                    self.store.finish_if_active(run_id,state='FAILED',stage='FAILED',error_code='WORKER_FAILURE',
                                                finished_at=datetime.now(timezone.utc).isoformat())
                    return
                worker_done=time.perf_counter()
                if output_path.stat().st_size>5_000_000:raise ValueError('worker output limit exceeded')
                result=json.loads(output_path.read_text())
                validate_manifest(manifest)
                bundle=result['bundle']
                attestation=None
                sign_seconds=0.0
                if bundle and self.signing_key:
                    sign_start=time.perf_counter()
                    attestation=sign_completed(bundle,manifest,run_id,'local-operator',self.signing_key)
                    sign_seconds=time.perf_counter()-sign_start
                metrics={'worker_startup_seconds':max(0.0,result['worker_boot_wall']-launch_wall),
                         'worker_wall_seconds':worker_done-launch_tick,
                         'sign_seconds':sign_seconds,
                         'bundle_bytes':len(bundle.encode()) if bundle else 0,
                         'attestation_bytes':len(json.dumps(attestation).encode()) if attestation else 0}
                metrics.update(result.get('timings',{}))
                completed=self.store.finish_if_active(run_id,state='COMPLETED',stage='COMPLETED',
                    decision=result['decision'],report_json=json.dumps(result['report'],sort_keys=True),
                    bundle_json=bundle,attestation_json=json.dumps(attestation,sort_keys=True) if attestation else None,
                    metrics_json=json.dumps(metrics,sort_keys=True),
                    finished_at=result['finished_at'])
                self.store.audit('system','RUN_COMPLETED' if completed else 'RUN_CANCELLED',run_id,
                                 {'decision':result['decision'] if completed else None})
        except Exception:
            self.store.finish_if_active(run_id,state='FAILED',stage='FAILED',error_code='EXECUTION_ERROR',
                                        finished_at=datetime.now(timezone.utc).isoformat())
        finally:
            self.slots.release()

    def cancel_run(self,run_id,principal):
        self.store.request_cancel(run_id)
        self.store.audit(principal,'RUN_CANCELLATION_REQUESTED',run_id)
        with self.process_lock:
            process=self.processes.get(run_id)
            if process and process.poll() is None:process.terminate()
        return self.get_run(run_id)

    def get_run(self,ident,include_bundle=False):
        row=self.store.get_run(ident)
        if row is None:raise KeyError('run not found')
        result={k:row[k] for k in ('id','change_id','revision','candidate','scope_id','state','stage','decision','error_code','started_at','finished_at')}
        result['report']=json.loads(row['report_json']) if row['report_json'] else None
        result['has_bundle']=bool(row['bundle_json'])
        result['has_attestation']=bool(row['attestation_json'])
        result['manifest']=json.loads(row['manifest_json']) if row['manifest_json'] else None
        result['execution_id']=row['execution_id']
        result['metrics']=json.loads(row['metrics_json']) if row['metrics_json'] else None
        if include_bundle and row['bundle_json']:result['bundle']=json.loads(row['bundle_json'])
        return result

    def list_runs(self,change_id=None):return [self.get_run(r['id']) for r in self.store.list_runs(change_id)]

    def bundle(self,ident):
        row=self.store.get_run(ident)
        if row is None:raise KeyError('run not found')
        if not row['bundle_json']:raise ValueError('no approved evidence bundle for run')
        return row['bundle_json']

    def attestation(self,ident):
        row=self.store.get_run(ident)
        if row is None:raise KeyError('run not found')
        if row['state']!='COMPLETED' or not row['attestation_json']:
            raise ValueError('run has no signed attestation')
        return row['attestation_json']

    def shutdown(self):
        with self.process_lock:
            processes=list(self.processes.values())
        for process in processes:
            if process.poll() is None:process.terminate()
        for process in processes:
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
        self.pool.shutdown(wait=True,cancel_futures=True)
