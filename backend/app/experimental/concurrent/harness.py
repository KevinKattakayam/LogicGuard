"""Bounded local SQLite experiment. Fault controls are Python-only, never API routes."""
import sqlite3
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.app.contracts.models import (TransitionContract, TypedOperation, Observation,
    WorkflowState, Status, PolicyProvenance)
from backend.app.demo.service import RefundService
from .models import (LogicalClient, OperationInvocation, OperationCompletion,
    ConcurrentOperation, OperationHistory, ExecutionSchedule, SynchronizationEvent)
from .models import PolicyActivationEvent
from .synthesis import Scenario


def execute_capacity_history(contract: TransitionContract, scenario: Scenario, *,
                             mutant: bool = False, run_id: str = 'run', timeout: float = 4.0,
                             overlap: bool = True, reverse: bool = False) -> OperationHistory:
    if scenario.competing is None or len(scenario.setup) + 3 > contract.max_actions:
        raise ValueError('scenario is not executable within approved bounds')
    if not 0 < timeout <= 10:
        raise ValueError('timeout outside controlled bound')
    with TemporaryDirectory(prefix='logicguard-concurrent-') as directory:
        path = str(Path(directory) / 'refund.sqlite3')
        service = RefundService(contract, path)
        setup_observations = tuple(service.execute(item) for item in scenario.setup)
        sequence_lock = threading.RLock()
        index = 0
        sync = []
        barrier = threading.Barrier(2, timeout=timeout / 2)
        results = [None, None]

        def event():
            nonlocal index
            with sequence_lock:
                index += 1
                return index

        def client(i: int):
            op = scenario.competing[i]
            ident = f'client-{i}'
            invocation = OperationInvocation(event_index=event(), operation_id=op.operation_id, client_id=ident)
            try:
                if mutant:
                    observation = _split_capacity_payment(path, op, barrier, event, sync, sequence_lock,
                        contract.change.activation_id, contract.new_policy.aggregate_cap_minor, overlap)
                else:
                    with sequence_lock:
                        sync.append(SynchronizationEvent(event_index=event(), label='ready', client_id=ident))
                    if overlap:
                        barrier.wait()
                    observation = service.execute(op)
                completion = OperationCompletion(event_index=event(), operation_id=op.operation_id,
                                                 status='RETURNED', observation=observation)
            except Exception as exc:
                completion = OperationCompletion(event_index=event(), operation_id=op.operation_id,
                                                 status='FAILED', error=type(exc).__name__)
            results[i] = ConcurrentOperation(client=LogicalClient(client_id=ident), operation=op,
                                              invocation=invocation, completion=completion)

        threads = [threading.Thread(target=client, args=(i,), daemon=True) for i in range(2)]
        order = tuple(reversed(threads)) if reverse else tuple(threads)
        for thread in order:
            thread.start()
            if not overlap:
                thread.join(timeout)
        if overlap:
            for thread in order:
                thread.join(timeout)
        if any(thread.is_alive() for thread in threads):
            barrier.abort()
            for thread in threads:
                thread.join(1)
            if any(thread.is_alive() for thread in threads):
                raise TimeoutError('controlled candidate worker did not stop')
        final_op = TypedOperation(kind='OBSERVE', operation_id='final-observe',
                                  account_id='account-a', refund_id='compete-0')
        final = service.execute(final_op)
        service.db.close()
        return OperationHistory(history_id=run_id,
            candidate_identity='test-only-split-capacity-v1' if mutant else 'refund-service-v1',
            contract_hash=contract.authority_hash(),
            fixture_id=contract.fixture_id,
            schedule=ExecutionSchedule(schedule_id=f'{run_id}-{"barrier" if overlap else "serial"}', client_ids=('client-0', 'client-1'),
                synchronization=tuple(sorted(sync, key=lambda x: x.event_index)), controlled=True),
            setup=scenario.setup, setup_observations=setup_observations,
            operations=tuple(results), final_operation=final_op, final_observation=final,
            activation=PolicyActivationEvent(operation_id='activate',
                from_version=contract.old_policy.version, to_version=contract.new_policy.version,
                activation_id=contract.change.activation_id))


def _split_capacity_payment(path, op, barrier, event, sync, sequence_lock, activation_id, cap, overlap):
    """Injected race: read/check before the write transaction on independent connections."""
    connection = sqlite3.connect(path, timeout=2, isolation_level=None)
    try:
        row = connection.execute('SELECT account,amount,status,creation_policy,approval_policy FROM refunds WHERE id=?',
                                 (op.refund_id,)).fetchone()
        active = connection.execute("SELECT value FROM meta WHERE key='active'").fetchone()[0]
        # The caller's approved contract is stored in the service, not in SQLite. The
        # mutation under test intentionally omits the second capacity check at write.
        if row is None or row[2] != 'APPROVED':
            raise ValueError('invalid mutant setup')
        spent = connection.execute('SELECT COALESCE(SUM(amount),0) FROM payouts WHERE account=?',
                                   (row[0],)).fetchone()[0]
        if spent + row[1] > cap:
            return _snapshot(connection, op, active, activation_id,
                             accepted=False, reason='AGGREGATE_CAP')
        with sequence_lock:
            sync.append(SynchronizationEvent(event_index=event(), label='preflight-read',
                                             client_id=op.operation_id))
        if overlap:
            barrier.wait()
        connection.execute('BEGIN IMMEDIATE')
        try:
            connection.execute('INSERT INTO payouts VALUES(?,?,?)', (op.refund_id, row[0], row[1]))
            connection.execute("UPDATE refunds SET status='PAID',payout_policy=? WHERE id=?", (active, op.refund_id))
            connection.execute('INSERT INTO used_ops VALUES(?)', (op.operation_id,))
            connection.execute("UPDATE meta SET value=CAST(CAST(value AS INTEGER)+1 AS TEXT) WHERE key='count'")
            observation = _snapshot(connection, op, active, activation_id)
            connection.execute('COMMIT')
        except Exception:
            connection.execute('ROLLBACK')
            raise
        return observation
    finally:
        connection.close()


def _snapshot(db, op, active, activation_id, *, accepted=True, reason='PAID'):
    records = tuple(WorkflowState(refund_id=r[0], account_id=r[1], amount_minor=r[2],
        status=Status(r[3]), creation_policy=r[4], approval_policy=r[5], payout_policy=r[6])
        for r in db.execute('SELECT id,account,amount,status,creation_policy,approval_policy,payout_policy FROM refunds ORDER BY id'))
    ledger = tuple(tuple(r) for r in db.execute('SELECT refund_id,account,amount FROM payouts ORDER BY refund_id'))
    rec = next(r for r in records if r.refund_id == op.refund_id)
    provenance = PolicyProvenance(creation_policy=rec.creation_policy,
        approval_policy=rec.approval_policy, payout_policy=rec.payout_policy,
        retry_policy=active if op.kind == 'RETRY' else None,
        activation_id=activation_id, operation_id=op.operation_id,
        account_id=op.account_id, refund_id=op.refund_id)
    return Observation(operation_id=op.operation_id, accepted=accepted, reason=reason,
                       active_policy=active, records=records, ledger=ledger, provenance=provenance)
