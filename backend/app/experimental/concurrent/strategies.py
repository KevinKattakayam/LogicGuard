"""Comparable bounded schedule selectors; no detection benchmark in Phase 10C."""
from dataclasses import dataclass
from random import Random
from .conflicts import conflicts


@dataclass(frozen=True)
class ScheduleChoice:
    overlap: bool
    reverse: bool
    reason: str


SERIAL_A=ScheduleChoice(False,False,'serial client 0 then 1 control')
SERIAL_B=ScheduleChoice(False,True,'serial client 1 then 0 control')
OVERLAP=ScheduleChoice(True,False,'two-client controlled overlap at relevant boundary')


def select_schedules(contract,scenario,strategy,*,seed=0,max_histories=3):
    if scenario.status!='READY' or not 1<=max_histories<=36:
        raise ValueError('non-executable scenario or schedule budget')
    if strategy=='sequential_ctdws':
        raise NotImplementedError('sequential CTDWS uses the separate independent-connection adapter')
    pool=(SERIAL_A,SERIAL_B,OVERLAP)
    if strategy=='seeded_random':
        rng=Random(seed)
        return tuple(rng.choice(pool) for _ in range(max_histories))
    if strategy=='bounded_exhaustive':
        return pool[:max_histories]
    if strategy=='contract_directed':
        relevant=bool(conflicts(contract,*scenario.probes)) or 'independent_accounts' in scenario.obligation_id
        if not relevant:raise ValueError('supported dependency unresolved')
        return (OVERLAP,)
    if strategy=='contract_directed_no_priority':
        return pool[:max_histories]
    raise ValueError('unknown strategy')
