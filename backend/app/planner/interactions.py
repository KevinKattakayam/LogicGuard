"""Bounded interaction probes derived from supported refund contract dependencies.

This experimental planner leaves the original CTDWS synthesis and gate unchanged.
Its separate coverage result must not be confused with the original signed scope.
"""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority
from backend.app.reference.model import ReferenceModel
from .boundaries import aggregate_crossing
from .synthesis import Plan, make_plan


@dataclass(frozen=True)
class InteractionObligation:
    id: str
    base_obligations: tuple[str, ...]
    rule_ids: tuple[str, ...]
    dependency: str
    target_state: str
    expected_probe: str
    status: str
    reason: str
    plan: Plan | None = None
    reference_executions: int = 0


DEPENDENCIES = (
    ('prior_approval', 'aggregate', 'old approval and active cap share a payout decision'),
    ('ownership', 'aggregate', 'account ownership selects the ledger summed against the cap'),
    ('prior_approval', 'pending', 'creation policy and active payment policy may differ'),
)


def dependency_graph(contract: TransitionContract) -> tuple[tuple[str, str, str], ...]:
    require_authority(contract)
    return DEPENDENCIES


def _parts(total: int, limit: int) -> tuple[int, ...]:
    return (limit,) * ((total - 1) // limit) + (total - limit * ((total - 1) // limit),)


def _validated(contract, name, specs, cut, expected):
    if len(specs) > contract.max_actions or sum(kind == 'CREATE' for kind, *_ in specs) > contract.max_records:
        return None, 'record or action budget insufficient', 0
    plan = make_plan(contract, name, specs, cut, 'contract dependency compound state')
    oracle = ReferenceModel(contract)
    observations = tuple(oracle.apply(op) for op in plan.operations)
    if (not all(o.accepted for o in observations[:-1]) or
        observations[-1].reason != expected or
        not (0 < plan.activation_index < len(plan.operations)-1)):
        return None, 'constructed compound state did not meet reference predicate', len(observations)
    return plan, 'valid independent-reference compound witness', len(observations)


def synthesize_interactions(contract: TransitionContract) -> tuple[InteractionObligation, ...]:
    require_authority(contract)
    old, new = contract.old_policy, contract.new_policy
    prefix = contract.authority_hash()[:12]
    A = ('ACTIVATE', 'sys', 'a1', None, None)
    def create(r,a,x): return ('CREATE',r,a,x,None)
    def approve(r,a): return ('APPROVE',r,a,None,old.approver_roles[0])
    def pay(r,a): return ('DISBURSE',r,a,None,None)
    def entry(name,bases,rules,dependency,target,expected,specs=None,cut=0,reason=None):
        if reason:
            return InteractionObligation(f'{prefix}:interaction:{name}',bases,rules,dependency,target,expected,
                                         'INAPPLICABLE' if reason.startswith('contract ') else 'UNRESOLVED',reason)
        plan,why,count=_validated(contract,bases[0],specs,cut,expected)
        return InteractionObligation(f'{prefix}:interaction:{name}',bases,rules,dependency,target,expected,
                                     'READY' if plan else 'UNRESOLVED',why,plan,count)
    out=[]
    # Old settled balance plus one or more old approvals, all still subject to the new account cap.
    if contract.rule('approved') != 'PRESERVE_APPROVAL':
        out.append(entry('approval_cap',('prior_approval','aggregate'),('approved','aggregate','ACTIVE_CAP'),
                         DEPENDENCIES[0][2],'PAID+APPROVED','AGGREGATE_CAP',reason='contract selects payment recheck instead of preserved approval'))
    else:
        historical=min(old.aggregate_cap_minor,new.aggregate_cap_minor)
        prior=_parts(historical,old.approval_limit_minor)
        crossing=aggregate_crossing(new.aggregate_cap_minor,min(old.approval_limit_minor,new.approval_limit_minor),
            settled=historical,max_records=contract.max_records-len(prior),
            max_operations=contract.max_actions-(3*len(prior)+1))
        if crossing.status!='READY':
            out.append(entry('approval_cap',('prior_approval','aggregate'),('approved','aggregate','ACTIVE_CAP'),
                DEPENDENCIES[0][2],'PAID+APPROVED','AGGREGATE_CAP',reason=crossing.reason))
        else:
            specs=[]
            for i,amount in enumerate(prior,1):
                r=f'h{i}';specs += [create(r,'a1',amount),approve(r,'a1'),pay(r,'a1')]
            for j,amount in enumerate(crossing.amounts,1):
                r=f'p{j}';specs += [create(r,'a1',amount),approve(r,'a1')]
            cut=len(specs);specs.append(A)
            for j in range(1,len(crossing.amounts)+1): specs.append(pay(f'p{j}','a1'))
            out.append(entry('approval_cap',('prior_approval','aggregate'),('approved','aggregate','ACTIVE_CAP'),
                DEPENDENCIES[0][2],'PAID+APPROVED','AGGREGATE_CAP',specs,cut))
    # Fill account a1, then pay an old-approved refund for account a2. The second
    # account has its own capacity even when a1 has reached its active cap.
    historical=min(old.aggregate_cap_minor,new.aggregate_cap_minor)
    prior=_parts(historical,old.approval_limit_minor)
    fill=aggregate_crossing(new.aggregate_cap_minor,new.approval_limit_minor,settled=historical,
        max_records=contract.max_records-len(prior)-1,
        max_operations=contract.max_actions-(3*len(prior)+4))
    if fill.status!='READY':
        out.append(entry('account_cap',('ownership','aggregate'),('account_ownership','aggregate','ACTIVE_CAP'),
            DEPENDENCIES[1][2],'PAID(a1)+APPROVED(a2)','PAID',reason=fill.reason))
    else:
        specs=[]
        for i,amount in enumerate(prior,1):
            r=f'h{i}';specs += [create(r,'a1',amount),approve(r,'a1'),pay(r,'a1')]
        other=min(old.approval_limit_minor,new.approval_limit_minor,new.aggregate_cap_minor)
        specs += [create('other','a2',other),approve('other','a2')]
        cut=len(specs);specs.append(A)
        fill_amounts=list(fill.amounts)
        fill_amounts[-1]-=1  # exactly fill a1's new cap without crossing it
        for i,amount in enumerate(fill_amounts,1):
            if amount>0:
                r=f'n{i}';specs += [create(r,'a1',amount),('APPROVE',r,'a1',None,new.approver_roles[0]),pay(r,'a1')]
        specs.append(pay('other','a2'))
        out.append(entry('account_cap',('ownership','aggregate'),('account_ownership','aggregate','ACTIVE_CAP'),
            DEPENDENCIES[1][2],'PAID(a1)+APPROVED(a2)','PAID',specs,cut))
    # Old-approved value just above the new individual limit must be rechecked
    # against the active policy, with enough new aggregate capacity to isolate it.
    if contract.rule('approved')!='RECHECK_ON_PAYMENT' or old.approval_limit_minor<=new.approval_limit_minor:
        reason='contract does not select a distinguishing old-approved payment-time recheck'
        out.append(entry('recheck_policy',('prior_approval','pending'),('approved','pending'),
            DEPENDENCIES[2][2],'APPROVED(old)','PAYMENT_RECHECK',reason=reason))
    elif new.approval_limit_minor+1>new.aggregate_cap_minor:
        out.append(entry('recheck_policy',('prior_approval','pending'),('approved','pending'),
            DEPENDENCIES[2][2],'APPROVED(old)','PAYMENT_RECHECK',reason='active cap masks this individual-limit probe'))
    else:
        amount=new.approval_limit_minor+1
        specs=[create('r1','a1',amount),approve('r1','a1'),A,pay('r1','a1')]
        out.append(entry('recheck_policy',('prior_approval','pending'),('approved','pending'),
            DEPENDENCIES[2][2],'APPROVED(old)','PAYMENT_RECHECK',specs,2))
    return tuple(out)
