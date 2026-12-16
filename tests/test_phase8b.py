"""Final release-boundary races."""
import pytest
from backend.app.orchestration.store import Store
from backend.app.assurance.scopes import ENHANCED, decide_scoped
from benchmarks.run import fixture


def test_completion_and_cancellation_have_one_serialized_winner(tmp_path):
    store=Store(str(tmp_path/'race.db'))
    cancelled=store.create_run('change',1,'correct')
    assert store.mark_running_if_queued(cancelled)
    store.request_cancel(cancelled)
    assert not store.finish_if_active(cancelled,state='COMPLETED',stage='COMPLETED',
        decision='PASS',bundle_json='forbidden',attestation_json='forbidden')
    row=store.get_run(cancelled)
    assert row['state']=='CANCELLED' and row['decision'] is None
    assert row['bundle_json'] is None and row['attestation_json'] is None
    completed=store.create_run('change',1,'correct')
    assert store.mark_running_if_queued(completed)
    assert store.finish_if_active(completed,state='COMPLETED',stage='COMPLETED',
        decision='PASS',bundle_json='complete')
    with pytest.raises(ValueError,match='no longer cancellable'):
        store.request_cancel(completed)
    assert store.get_run(completed)['decision']=='PASS'


def test_queued_cancellation_never_starts_worker(tmp_path):
    store=Store(str(tmp_path/'queued.db'))
    run=store.create_run('change',1,'correct')
    store.request_cancel(run)
    assert not store.mark_running_if_queued(run)
    assert not store.finish_if_active(run)
    row=store.get_run(run)
    assert row['state']=='CANCELLED' and row['bundle_json'] is None


def test_confirmed_compound_violation_precedes_missing_other_interaction():
    contract=fixture('phase8b-precedence',1000000,500000,2500000,1200000)
    report,_=decide_scoped(contract,'approval_bypasses_cap',scope_id=ENHANCED,
                           interaction_trace_budget=1)
    assert report.decision=='BLOCK'
    assert report.blocking and report.unresolved
