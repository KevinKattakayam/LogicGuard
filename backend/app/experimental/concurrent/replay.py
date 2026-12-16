"""Application-level barrier replay from a fresh synthetic SQLite fixture."""
from backend.app.contracts.models import TransitionContract
from .models import OperationHistory, ScheduleReplayRecord
from .synthesis import Scenario
from .harness import execute_capacity_history
from .checker import check_history


def replay_capacity_history(contract: TransitionContract, scenario: Scenario,
                            original: OperationHistory, *, mutant: bool) -> ScheduleReplayRecord:
    replay = execute_capacity_history(contract, scenario, mutant=mutant,
                                      run_id=f'{original.history_id}-replay')
    if original.candidate_identity != replay.candidate_identity:
        return ScheduleReplayRecord(original_history_id=original.history_id,
            replay_history_id=replay.history_id, reason='candidate identity differs on replay')
    first = check_history(contract, original)
    second = check_history(contract, replay)
    first_sync = tuple(x.label for x in original.schedule.synchronization)
    second_sync = tuple(x.label for x in replay.schedule.synchronization)
    same_effects = original.final_observation.ledger == replay.final_observation.ledger
    same_responses = sorted((x.completion.observation.accepted, x.completion.observation.reason)
                            for x in original.operations) == sorted(
                            (x.completion.observation.accepted, x.completion.observation.reason)
                            for x in replay.operations)
    reproduced = first.status == second.status and same_effects and same_responses
    return ScheduleReplayRecord(original_history_id=original.history_id,
        replay_history_id=replay.history_id, controlled_sync_reproduced=first_sync == second_sync,
        result_reproduced=reproduced,
        reason='fresh-fixture application barrier and business effects reproduced' if reproduced else
               'result, response, or ledger differed on fresh-fixture replay')
