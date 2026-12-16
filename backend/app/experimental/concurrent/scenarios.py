"""Reachability-checked two-operation scenarios from approved policy arithmetic."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.reference.model import ReferenceModel
from .synthesis import compile_obligations, synthesize_capacity_competition
from .conflicts import conflicts


@dataclass(frozen=True)
class ConcurrentScenario:
    obligation_id: str
    status: str
    setup: tuple[TypedOperation, ...]
    probes: tuple[TypedOperation, ...]
    constraint: str
    reason: str


def _op(kind,ident,refund='r',account='a',amount=None,role=None):
    return TypedOperation(kind=kind,operation_id=ident,refund_id=refund,
                          account_id=account,amount_minor=amount,actor_role=role)


def _scenario(contract,obligation,setup,probes,constraint):
    if len(setup)+len(probes)+1>contract.max_actions or sum(x.kind=='CREATE' for x in setup)>contract.max_records:
        return ConcurrentScenario(obligation.obligation_id,'UNRESOLVED',(),(),constraint,'approved action or record budget insufficient')
    model=ReferenceModel(contract)
    try:
        observations=tuple(model.apply(x) for x in setup)
    except ValueError:
        return ConcurrentScenario(obligation.obligation_id,'UNRESOLVED',(),(),constraint,'setup exceeded reference bound')
    if not all(x.accepted for x in observations):
        return ConcurrentScenario(obligation.obligation_id,'UNRESOLVED',(),(),constraint,
                                  'constructed setup was not reachable under approved reference')
    return ConcurrentScenario(obligation.obligation_id,'READY',tuple(setup),tuple(probes),constraint,
                              'all sequential setup effects accepted by approved reference')


def compile_scenarios(contract: TransitionContract) -> tuple[ConcurrentScenario, ...]:
    obligations=compile_obligations(contract)
    old,new=contract.old_policy,contract.new_policy
    capacity=synthesize_capacity_competition(contract)
    out=[ConcurrentScenario(obligations[0].obligation_id,capacity.obligation.applicability,capacity.setup,
        capacity.competing or (),f'R={capacity.remaining_minor}; settled={capacity.settled_minor}',capacity.reason)]
    amount=min(old.approval_limit_minor,new.approval_limit_minor,old.aggregate_cap_minor,new.aggregate_cap_minor)
    out.append(_scenario(contract,obligations[1],(
        _op('CREATE','retry-create',amount=amount),
        _op('APPROVE','retry-approve',role=old.approver_roles[0]),
        _op('ACTIVATE','retry-activate','policy')),
        (_op('DISBURSE','retry-pay'),_op('RETRY','retry-retry')),
        f'0<amount={amount}<=old/new approval limits and caps; same refund'))
    if old.approval_limit_minor==new.approval_limit_minor and contract.rule('pending')=='ACTIVE_POLICY':
        out.append(ConcurrentScenario(obligations[2].obligation_id,'INAPPLICABLE',(),(),
            'old versus new individual approval eligibility','approval limits equal under ACTIVE_POLICY'))
    else:
        amount=(min(old.approval_limit_minor,new.approval_limit_minor)+1
                if contract.rule('pending')=='ACTIVE_POLICY' else old.approval_limit_minor)
        out.append(_scenario(contract,obligations[2],(
            _op('CREATE','approval-create',amount=amount),),
            (_op('APPROVE','approval-probe',role=old.approver_roles[0]),
             _op('ACTIVATE','approval-activate','policy')),
            f'pending={contract.rule("pending")}; amount={amount}; old/new limits={old.approval_limit_minor}/{new.approval_limit_minor}'))
    payment_amount=None
    if contract.rule('approved')=='RECHECK_ON_PAYMENT' and old.approval_limit_minor>new.approval_limit_minor:
        payment_amount=new.approval_limit_minor+1
    elif new.aggregate_cap_minor<old.aggregate_cap_minor and new.aggregate_cap_minor<min(old.approval_limit_minor,old.aggregate_cap_minor):
        payment_amount=new.aggregate_cap_minor+1
    elif new.aggregate_cap_minor>old.aggregate_cap_minor and old.aggregate_cap_minor<old.approval_limit_minor:
        payment_amount=old.aggregate_cap_minor+1
    if payment_amount is None:
        out.append(ConcurrentScenario(obligations[3].obligation_id,'UNRESOLVED',(),(),
            'old-approved amount distinguishes payment policy or cap','no bounded simple threshold witness found'))
    else:
        out.append(_scenario(contract,obligations[3],(
            _op('CREATE','payment-create',amount=payment_amount),
            _op('APPROVE','payment-approve',role=old.approver_roles[0])),
            (_op('DISBURSE','payment-probe'),_op('ACTIVATE','payment-activate','policy')),
            f'approved={contract.rule("approved")}; amount={payment_amount}; old/new caps={old.aggregate_cap_minor}/{new.aggregate_cap_minor}'))
    out.append(ConcurrentScenario(obligations[4].obligation_id,'INAPPLICABLE',(),(),
        'same account ledger read/write pair','current grammar reduces to capacity_competition; shared coverage identity'))
    other=min(new.approval_limit_minor,new.aggregate_cap_minor)
    out.append(_scenario(contract,obligations[5],(
        _op('ACTIVATE','accounts-activate','policy'),
        _op('CREATE','accounts-create-a','ra','a',other),
        _op('APPROVE','accounts-approve-a','ra','a',role=new.approver_roles[0]),
        _op('CREATE','accounts-create-b','rb','b',other),
        _op('APPROVE','accounts-approve-b','rb','b',role=new.approver_roles[0])),
        (_op('DISBURSE','accounts-pay-a','ra','a'),_op('DISBURSE','accounts-pay-b','rb','b')),
        f'distinct accounts each amount={other} within active cap={new.aggregate_cap_minor}'))
    return tuple(out)


def compile_executable_obligations(contract: TransitionContract):
    """Bind declared obligations to actual generator applicability, never to coverage."""
    declarations=compile_obligations(contract)
    scenarios=compile_scenarios(contract)
    out=[]
    for declaration,scenario in zip(declarations,scenarios,strict=True):
        relations=conflicts(contract,*scenario.probes) if len(scenario.probes)==2 else ()
        out.append(declaration.model_copy(update={
            'applicability':scenario.status,'reason':scenario.reason,
            'state_predicate':scenario.constraint,
            'relevant_policies':(contract.old_policy.version,contract.new_policy.version),
            'dependency_scopes':tuple(sorted({x.state_scope for x in relations})),
            'client_relationship':'TWO_DISTINCT_CLIENTS',
            'required_observations':('OPERATION_LOCAL','QUIESCENT_FINAL_STATE','ATOMIC_SNAPSHOT_IF_PROVEN'),
            'required_overlap':True}))
    return tuple(out)
