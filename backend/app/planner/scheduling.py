"""Deterministic greedy new-obligation coverage ordering."""
from backend.app.planner.synthesis import Plan


def schedule(plans: tuple[Plan, ...], prioritized: bool = True) -> tuple[tuple[Plan, str], ...]:
    if not prioritized:
        return tuple((p, "generator order") for p in plans)
    remaining = set(p.obligation_id for p in plans)
    chosen = []
    pool = list(plans)
    while pool:
        pool.sort(key=lambda p: (-(p.obligation_id in remaining), len(p.operations), p.trace_id))
        plan = pool.pop(0)
        reason = "new mandatory obligation at lowest operation cost" if plan.obligation_id in remaining else "deterministic fallback"
        chosen.append((plan, reason))
        # This tracks scheduling novelty only. Execution coverage is recorded separately.
        remaining.discard(plan.obligation_id)
    return tuple(chosen)
