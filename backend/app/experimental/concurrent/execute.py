"""Two-client local execution; controls never exposed through normal API routes."""
import sqlite3,threading
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.app.contracts.models import TypedOperation
from backend.app.demo.service import RefundService
from backend.app.reference.model import ReferenceModel
from .harness import _split_capacity_payment,_snapshot
from .target import IndependentConnectionTarget
from .v2 import (OperationHistoryV2,ConcurrentOperationV2,CompletionV2,LocalResponse,
                 AtomicSnapshot,ClientExecution,QuiescentState)
from .models import LogicalClient,OperationInvocation,SynchronizationEvent


def execute_scenario(contract,scenario,*,fault=None,overlap=True,reverse=False,run_id='controlled',timeout=4.0):
    if scenario.status!='READY' or len(scenario.probes)!=2 or fault not in (None,'split_cap','split_retry'):
        raise ValueError('unsupported bounded scenario or fault')
    if not 0<timeout<=10:raise ValueError('timeout outside bound')
    if fault=='split_cap' and 'capacity_competition' not in scenario.obligation_id:
        raise ValueError('cap fault requires competing-capacity obligation')
    if fault=='split_retry' and 'same_refund_retry' not in scenario.obligation_id:
        raise ValueError('retry fault requires same-refund obligation')
    if len(scenario.setup)+len(scenario.probes)+1>contract.max_actions:
        raise ValueError('scenario exceeds approved action bound')
    oracle=ReferenceModel(contract)
    if not all(oracle.apply(op).accepted for op in scenario.setup):
        raise ValueError('scenario setup is not reference-reachable')
    if any(name in scenario.obligation_id for name in ('capacity_competition','same_refund_retry','independent_accounts')):
        for probe in scenario.probes:
            isolated=ReferenceModel(contract)
            for op in scenario.setup:isolated.apply(op)
            if not isolated.apply(probe).accepted:
                raise ValueError('required probe is not individually eligible from setup')
    with TemporaryDirectory(prefix='logicguard-independent-') as directory:
        path=str(Path(directory)/'refund.sqlite3')
        setup_service=RefundService(contract,path)
        setup_observations=tuple(setup_service.execute(op) for op in scenario.setup)
        target=IndependentConnectionTarget(contract,path)
        lock=threading.RLock();counter=0;sync=[];results=[None,None]
        barrier=threading.Barrier(2,timeout=timeout/2)
        def event():
            nonlocal counter
            with lock:counter+=1;return counter
        def client(i):
            op=scenario.probes[i];ident=f'client-{i}'
            invocation=OperationInvocation(event_index=event(),operation_id=op.operation_id,client_id=ident)
            try:
                if fault=='split_cap':
                    obs=_split_capacity_payment(path,op,barrier,event,sync,lock,
                        contract.change.activation_id,contract.new_policy.aggregate_cap_minor,overlap)
                elif fault=='split_retry':
                    obs=_split_retry(path,op,barrier,event,sync,lock,contract.change.activation_id,
                                     target,overlap)
                else:
                    with lock:sync.append(SynchronizationEvent(event_index=event(),label='ready',client_id=ident))
                    if overlap:barrier.wait()
                    obs=target.execute(op)
                completion=CompletionV2(event_index=event(),operation_id=op.operation_id,status='RETURNED',
                    local=LocalResponse.from_observation(obs),atomic_snapshot=AtomicSnapshot(observation=obs))
            except Exception:
                completion=CompletionV2(event_index=event(),operation_id=op.operation_id,status='FAILED')
            results[i]=ConcurrentOperationV2(client=LogicalClient(client_id=ident),operation=op,
                                              invocation=invocation,completion=completion)
        threads=[threading.Thread(target=client,args=(i,),daemon=True) for i in range(2)]
        ordered=tuple(reversed(threads)) if reverse else tuple(threads)
        for thread in ordered:
            thread.start()
            if not overlap:thread.join(timeout)
        if overlap:
            for thread in ordered:thread.join(timeout)
        if any(thread.is_alive() for thread in threads):
            barrier.abort()
            for thread in threads:thread.join(1)
            if any(thread.is_alive() for thread in threads):raise TimeoutError('client worker did not stop')
        final_op=TypedOperation(kind='OBSERVE',operation_id='scenario-final',
            account_id=scenario.probes[0].account_id,refund_id=scenario.probes[0].refund_id)
        final=target.execute(final_op)
        setup_service.db.close()
        clients_by_operation={op.operation_id:f'client-{i}' for i,op in enumerate(scenario.probes)}
        normalized_sync=tuple(x.model_copy(update={'client_id':clients_by_operation.get(x.client_id,x.client_id)})
                              for x in sorted(sync,key=lambda x:x.event_index))
        return OperationHistoryV2(history_id=run_id,candidate_identity=f'independent-sqlite-{fault or "correct"}',
            contract_hash=contract.authority_hash(),fixture_id=contract.fixture_id,
            clients=(ClientExecution(client_id='client-0',mode='SEQUENTIAL'),
                     ClientExecution(client_id='client-1',mode='SEQUENTIAL')),
            setup=scenario.setup,setup_observations=setup_observations,operations=tuple(results),
            synchronization=normalized_sync,final_operation=final_op,
            final_state=QuiescentState(observation=final,captured_after_event=event()))


def _split_retry(path,op,barrier,event,sync,lock,activation_id,target,overlap):
    connection=sqlite3.connect(path,timeout=2,isolation_level=None)
    try:
        row=connection.execute('SELECT account,amount,status FROM refunds WHERE id=?',(op.refund_id,)).fetchone()
        if row is None:raise ValueError('missing refund')
        if row[2]!='APPROVED':
            connection.close()
            return target.execute(op)
        with lock:sync.append(SynchronizationEvent(event_index=event(),label='retry-preflight',client_id=op.operation_id))
        if overlap:barrier.wait()
        connection.execute('BEGIN IMMEDIATE')
        try:
            if connection.execute('SELECT 1 FROM payouts WHERE refund_id=?',(op.refund_id,)).fetchone():
                connection.execute('UPDATE payouts SET amount=amount+? WHERE refund_id=?',(row[1],op.refund_id))
            else:
                connection.execute('INSERT INTO payouts VALUES(?,?,?)',(op.refund_id,row[0],row[1]))
            active=connection.execute("SELECT value FROM meta WHERE key='active'").fetchone()[0]
            connection.execute("UPDATE refunds SET status='PAID',payout_policy=? WHERE id=?",(active,op.refund_id))
            connection.execute('INSERT INTO used_ops VALUES(?)',(op.operation_id,))
            connection.execute("UPDATE meta SET value=CAST(CAST(value AS INTEGER)+1 AS TEXT) WHERE key='count'")
            obs=_snapshot(connection,op,active,activation_id)
            connection.execute('COMMIT')
            return obs
        except Exception:
            connection.execute('ROLLBACK')
            raise
    finally:
        try:connection.close()
        except Exception:pass
