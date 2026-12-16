"""Fresh-fixture comparison, replay, and local re-execution validation."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from .models import PolicyHistorySpec, PolicyHistory, TemporalRun
from .reference import MultiPolicyReference
from .target import MultiPolicyTarget, MODES


def candidate_identity(spec: PolicyHistorySpec, mode: str) -> str:
    if mode not in MODES:raise ValueError('unsupported target mode')
    source = sha256(Path(__file__).with_name('target.py').read_bytes()).hexdigest()
    return sha256(json.dumps((spec.content_hash(),source,mode),
        separators=(',',':')).encode()).hexdigest()


def _execute(engine, history):
    observations=[]
    for step in history.steps:
        observations.append(engine(step))
    return tuple(observations)


def run(spec: PolicyHistorySpec, history: PolicyHistory, mode: str = 'correct') -> TemporalRun:
    if history.spec_hash != spec.content_hash() or history.fixture_id != spec.fixture_id:
        raise ValueError('policy history or fixture identity mismatch')
    identity=candidate_identity(spec,mode)
    started=perf_counter();expected=();actual=();again=();error=None
    try:
        expected=_execute(MultiPolicyReference(spec).apply,history)
        actual=_execute(MultiPolicyTarget(spec,mode).execute,history)
        first=next((i for i,(a,b) in enumerate(zip(expected,actual)) if a!=b),None)
        if len(expected)!=len(actual):raise ValueError('incomplete target history')
        if first is not None:
            # Application-level deterministic replay from an independent empty fixture.
            again=(_execute(MultiPolicyTarget(spec,mode).execute,history),)
            if again[0]!=actual:
                error='UNSTABLE_REPLAY'
        status='UNRESOLVED' if error else ('DISCREPANCY' if first is not None else 'MATCH')
    except (ValueError,TypeError) as exc:
        first=None;status='UNRESOLVED';error=type(exc).__name__+':'+str(exc)
    return TemporalRun(spec_hash=spec.content_hash(),history_hash=history.content_hash(),
        fixture_id=history.fixture_id,candidate_identity=identity,mode=mode,status=status,
        first_discrepancy=first,expected=expected,actual=actual,replay=again,
        unresolved_reason=error,candidate_steps=len(actual),reference_steps=len(expected),
        replay_steps=sum(len(x) for x in again),seconds=perf_counter()-started)


def verify_local_record(spec: PolicyHistorySpec, history: PolicyHistory, recorded: TemporalRun) -> None:
    """Re-execute against current measured local source; never certify imported evidence."""
    if recorded.signed_release_authority or recorded.spec_hash!=spec.content_hash() or \
       recorded.history_hash!=history.content_hash() or recorded.fixture_id!=history.fixture_id or \
       recorded.candidate_identity!=candidate_identity(spec,recorded.mode):
        raise ValueError('experimental evidence identity mismatch')
    if recorded.status=='DISCREPANCY' and (len(recorded.replay)!=1 or
        recorded.replay[0]!=recorded.actual):
        raise ValueError('discrepancy lacks same-effect replay')
    fresh=run(spec,history,recorded.mode)
    if fresh.model_dump(exclude={'seconds'}) != recorded.model_dump(exclude={'seconds'}):
        raise ValueError('experimental evidence does not match independent local re-execution')
