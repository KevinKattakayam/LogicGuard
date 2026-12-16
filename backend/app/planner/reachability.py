"""Bounded BFS over the oracle's old-policy state space."""
from collections import deque
from dataclasses import dataclass
from typing import Callable
from backend.app.contracts.models import TransitionContract, TypedOperation, Status
from backend.app.reference.model import ReferenceModel
from .boundaries import boundary_values


@dataclass(frozen=True)
class SearchResult:
    status: str
    prefix: tuple[TypedOperation, ...]
    explored: int
    reason: str


def replay_state(contract: TransitionContract, operations: tuple[TypedOperation, ...]) -> ReferenceModel:
    model = ReferenceModel(contract)
    for op in operations:
        model.apply(op)
    return model


def state_key(model: ReferenceModel):
    # Preserve amounts, owners, statuses, policy provenance, ledger and active policy.
    # Operation IDs are generated fresh for every depth; their exact strings do not
    # affect future normative decisions, but the count does.
    return (model.active.version, model.count,
            tuple((r.refund_id, r.account_id, r.amount_minor, r.status,
                   r.creation_policy, r.approval_policy, r.payout_policy)
                  for r in (model.records[k] for k in sorted(model.records))),
            tuple(model.ledger[k] for k in sorted(model.ledger)))


def find_prefix(contract: TransitionContract, goal: Callable[[ReferenceModel], bool],
                depth: int = 4, max_states: int = 500, amounts: tuple[int, ...] | None = None,
                accounts: tuple[str, ...] = ("a1", "a2")) -> SearchResult:
    amounts = amounts or boundary_values(contract)
    queue = deque([()])
    seen = set()
    explored = 0
    while queue:
        path = queue.popleft()
        model = replay_state(contract, path)
        key = state_key(model)
        if key in seen:
            continue
        seen.add(key)
        explored += 1
        if goal(model):
            return SearchResult("REACHED", path, explored, "goal predicate satisfied")
        if explored >= max_states:
            return SearchResult("UNRESOLVED", (), explored, "state budget exhausted")
        if len(path) >= depth or len(path) >= contract.max_actions - 1:
            continue
        choices = []
        for account in accounts:
            for refund in ("r1", "r2"):
                if refund not in model.records and len(model.records) < contract.max_records:
                    for amount in amounts:
                        choices.append(("CREATE", refund, account, amount, None))
                elif refund in model.records and model.records[refund].account_id == account:
                    status = model.records[refund].status
                    if status == Status.PENDING:
                        choices.extend((("APPROVE", refund, account, None, contract.old_policy.approver_roles[0]),
                                        ("REJECT", refund, account, None, contract.old_policy.approver_roles[0])))
                    if status == Status.APPROVED:
                        choices.append(("DISBURSE", refund, account, None, None))
        for kind, refund, account, amount, role in choices:
            op = TypedOperation(kind=kind, operation_id=f"search-{len(path)+1}", refund_id=refund,
                                account_id=account, amount_minor=amount, actor_role=role)
            candidate = path + (op,)
            try:
                result = replay_state(contract, candidate)
            except ValueError:
                continue
            if result.count == len(candidate) and (kind == "CREATE" and refund in result.records or
                kind == "APPROVE" and result.records[refund].status == Status.APPROVED or
                kind == "REJECT" and result.records[refund].status == Status.REJECTED or
                kind == "DISBURSE" and result.records[refund].status == Status.PAID):
                queue.append(candidate)
    return SearchResult("UNREACHABLE_WITHIN_DEPTH", (), explored, "search space exhausted within declared depth and vocabulary")
