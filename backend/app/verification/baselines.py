"""Comparable trace-set baselines; all use the same differential executor."""
import random
from backend.app.contracts.models import TypedOperation
from backend.app.planner.synthesis import Plan, make_plan


def all_interior_cuts(contract, plan: Plan) -> tuple[Plan, ...]:
    base = [op for op in plan.operations if op.kind != "ACTIVATE"]
    out = []
    for cut in range(1, len(base)):
        specs = [(x.kind, x.refund_id, x.account_id, x.amount_minor, x.actor_role) for x in base]
        specs.insert(cut, ("ACTIVATE", "sys", "a1", None, None))
        out.append(make_plan(contract, plan.obligation_id.rsplit(":",1)[-1], specs, cut, "all interior cuts of directed base trace"))
    return tuple(out)


def fixed_policy_traces(contract, plan: Plan) -> tuple[tuple[TypedOperation, ...], ...]:
    base = tuple(x for x in plan.operations if x.kind != "ACTIVATE")
    return base, base  # caller chooses fixed old or fixed new fixture


def seeded_random_cuts(contract, plans: tuple[Plan, ...], seed: int, count: int) -> tuple[Plan, ...]:
    pool = tuple(p for plan in plans for p in all_interior_cuts(contract, plan))
    randomizer = random.Random(seed)
    return tuple(randomizer.choice(pool) for _ in range(count)) if pool else ()
