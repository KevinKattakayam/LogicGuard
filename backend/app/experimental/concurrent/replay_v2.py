"""Fresh-fixture application-barrier replay; not OS schedule replay."""
from dataclasses import dataclass
from .execute import execute_scenario
from .checker import check_history


@dataclass(frozen=True)
class ReplayResult:
    status: str
    original_history_id: str
    replay_history_ids: tuple[str, ...]
    reason: str


def _identity(history,result):
    if history.final_state is None:return None
    return (result.status,tuple(sorted((x.operation.operation_id,x.completion.local.accepted,
        x.completion.local.reason) for x in history.operations)),
        history.final_state.observation.ledger,history.final_state.observation.active_policy)


def replay_scenario(contract,scenario,original,*,fault,repetitions=2):
    if not 1<=repetitions<=3:raise ValueError('replay bound is 1..3')
    expected=check_history(contract,original)
    if expected.status!='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH':
        return ReplayResult('INCOMPLETE',original.history_id,(),
                            'original does not establish a complete invalid history')
    identity=_identity(original,expected)
    ids=[];matched=0
    for i in range(repetitions):
        try:
            replay=execute_scenario(contract,scenario,fault=fault,run_id=f'{original.history_id}-replay-{i}')
            result=check_history(contract,replay)
        except Exception as exc:
            return ReplayResult('INFRASTRUCTURE_ERROR',original.history_id,tuple(ids),type(exc).__name__)
        ids.append(replay.history_id)
        if result.status in ('INCOMPLETE_HISTORY','UNRESOLVED_BUDGET','INFRASTRUCTURE_ERROR'):
            return ReplayResult('INCOMPLETE',original.history_id,tuple(ids),result.status)
        matched+=_identity(replay,result)==identity
    return ReplayResult('CONFIRMED' if matched==repetitions else
        'NOT_REPRODUCED' if matched==0 else 'UNSTABLE',original.history_id,tuple(ids),
        f'{matched}/{repetitions} fresh-fixture replays matched violation identity')
