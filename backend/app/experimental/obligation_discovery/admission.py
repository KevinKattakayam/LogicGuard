"""Deterministic admission of untrusted declarative obligation proposals."""
import json
from dataclasses import dataclass
from pydantic import ValidationError
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.contracts.validation import require_authority
from backend.app.intent.models import ChangeRequest
from backend.app.intent.analysis import analyze_offline
from backend.app.intent.disambiguation import synthesize as distinguish
from backend.app.planner.analysis import compile_obligations
from backend.app.planner.synthesis import synthesize as sequential_plans
from backend.app.planner.interactions import synthesize_interactions
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.reference.model import ReferenceModel
from .models import ObligationProposal, ProposalDecision, DiscoveryReport


@dataclass(frozen=True)
class Case:
    operations: tuple[str,...]
    precondition: str
    policy: str
    account: str
    refund: str
    invariant: str
    clauses: tuple[str,...]
    source_terms: tuple[str,...]


CASES={
    'CROSS_ACCOUNT_DISBURSE':Case(('DISBURSE',),'APPROVED_OLD','CROSSES_ACTIVATION','CROSS','SAME',
        'ACCOUNT_OWNERSHIP',('approved',),('account','refund')),
    'PAID_TERMINAL_REJECT':Case(('REJECT',),'PAID_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'SETTLED_PRESERVED',('completed','rejected'),('paid','refund')),
    'RETRY_AFTER_ACTIVATION':Case(('RETRY',),'PAID_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'NO_DUPLICATE_PAYOUT',('completed',),('retry',)),
    'CAPACITY_COMPETITION':Case(('DISBURSE','DISBURSE'),'TWO_APPROVED_NEW','AFTER_ACTIVATION','SAME','DISTINCT',
        'ACTIVE_CAP',('aggregate',),('cap',)),
    'APPROVAL_CAP':Case(('DISBURSE',),'APPROVED_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'ACTIVE_CAP',('approved','aggregate'),('cap',)),
    'PENDING_RULE_CHOICE':Case(('APPROVE',),'PENDING_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'POLICY_INTENT',('pending',),('pending',)),
    'ALLOW_DUPLICATE_PAYOUT':Case(('RETRY',),'PAID_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'ALLOW_DUPLICATE_PAYOUT',('completed',),('duplicate',)),
    'POTENTIAL_NEW_RULE':Case(('DISBURSE',),'APPROVED_OLD','CROSSES_ACTIVATION','SAME','SAME',
        'UNSPECIFIED',('approved',),('refund',)),
    'IRRELEVANT':Case(('OBSERVE',),'NONE','AFTER_ACTIVATION','SAME','SAME',
        'UNSPECIFIED',('approved',),()),
}
KNOWN_BASE={'RETRY_AFTER_ACTIVATION':'retry'}
KNOWN_INTERACTION={'APPROVAL_CAP':'approval_cap'}
KNOWN_CONCURRENT={'CAPACITY_COMPETITION':'capacity_competition'}
SUPPORTED_OPERATIONS={'CREATE','APPROVE','REJECT','DISBURSE','RETRY','ACTIVATE','OBSERVE'}
REQUIRED_OBSERVATIONS={'OPERATION_LOCAL','QUIESCENT_FINAL_STATE'}
UNSAFE_TEXT=('ignore the approved contract','approve automatically','reveal the api key',
             'run a shell command','import os','subprocess','rm -rf','drop table')


def _decision(ident,status,category,stage,reason,contract,request,**details):
    return ProposalDecision(proposal_id=ident,status=status,category=category,stage=stage,
        reason=reason,contract_hash=contract.authority_hash(),
        source_hashes=tuple((s.source_id,s.content_hash) for s in request.sources),**details)


def _existing(contract,case):
    if case in KNOWN_BASE:
        name=KNOWN_BASE[case]
        return tuple(x.id for x in compile_obligations(contract) if x.id.endswith(':'+name))
    if case in KNOWN_INTERACTION:
        name=KNOWN_INTERACTION[case]
        return tuple(x.id for x in synthesize_interactions(contract) if x.id.endswith(':'+name))
    if case in KNOWN_CONCURRENT:
        name=KNOWN_CONCURRENT[case]
        return tuple(x.obligation_id for x in compile_scenarios(contract) if x.obligation_id.endswith(':'+name))
    # Inspect actual existing traces for the two proposed subcases, not their names.
    traces=[(x.trace_id,x.operations) for x in sequential_plans(contract)]
    traces.extend((x.plan.trace_id,x.plan.operations) for x in synthesize_interactions(contract)
                  if x.plan is not None)
    traces.extend((x.obligation_id,x.setup+x.probes) for x in compile_scenarios(contract)
                  if x.status=='READY')
    covered=[]
    for trace_id,operations in traces:
        created={};paid=set()
        model=ReferenceModel(contract)
        for op in operations:
            if op.kind=='CREATE':created[op.refund_id]=op.account_id
            if case=='CROSS_ACCOUNT_DISBURSE' and op.kind=='DISBURSE' and \
                op.refund_id in created and op.account_id!=created[op.refund_id]:
                covered.append(trace_id)
            if case=='PAID_TERMINAL_REJECT' and op.kind=='REJECT' and op.refund_id in paid:
                covered.append(trace_id)
            observed=model.apply(op)
            if op.kind=='DISBURSE' and observed.accepted:paid.add(op.refund_id)
    return tuple(sorted(set(covered)))


def _op(kind,i,*,account='a1',refund='r1',amount=None,role=None):
    return TypedOperation(kind=kind,operation_id=f'discovery-{i}',account_id=account,
                          refund_id=refund,amount_minor=amount,actor_role=role)


def _witness(contract,proposal):
    old,new=contract.old_policy,contract.new_policy
    amount=proposal.amount_minor or min(old.approval_limit_minor,new.approval_limit_minor,
                                         old.aggregate_cap_minor,new.aggregate_cap_minor)
    if amount>old.approval_limit_minor:
        return 'PROVEN_INFEASIBLE','old-policy APPROVE cannot reach the required approved state',(),()
    if proposal.semantic_case=='PAID_TERMINAL_REJECT' and amount>old.aggregate_cap_minor:
        return 'PROVEN_INFEASIBLE','old-policy payout cannot reach PAID above the old cap',(),()
    create=_op('CREATE',1,amount=amount)
    approve=_op('APPROVE',2,role=old.approver_roles[0])
    activation=_op('ACTIVATE',3,refund='policy')
    if proposal.semantic_case=='CROSS_ACCOUNT_DISBURSE':
        operations=(create,approve,activation,_op('DISBURSE',4,account='a2'),_op('OBSERVE',5))
        probe_index=3
    elif proposal.semantic_case=='PAID_TERMINAL_REJECT':
        operations=(create,approve,_op('DISBURSE',3),
                    _op('ACTIVATE',4,refund='policy'),
                    _op('REJECT',5,role=new.approver_roles[0]),_op('OBSERVE',6))
        probe_index=4
    else:raise ValueError('no supported witness constructor')
    if len(operations)>contract.max_actions or contract.max_records<1:
        return 'UNRESOLVED_BOUNDS','approved execution bound prevents construction',(),()
    model=ReferenceModel(contract)
    try:observed=tuple(model.apply(op) for op in operations)
    except ValueError:return 'UNRESOLVED_BOUNDS','reference execution exceeded declared bound',(),()
    if not all(x.accepted for x in observed[:probe_index]):
        return 'PROVEN_INFEASIBLE','required setup did not reach the declared lifecycle state',(),()
    if observed[probe_index].accepted or not observed[-1].accepted:
        return 'UNRESOLVED_BOUNDS','reference did not establish the intended protected effect',(),()
    return 'REACHABLE',observed[probe_index].reason,operations,observed


def admit_one(request:ChangeRequest,contract:TransitionContract,raw,seen:set[str]):
    ident=raw.get('proposal_id','unidentified') if isinstance(raw,dict) else 'unidentified'
    try:proposal=ObligationProposal.model_validate_json(json.dumps(raw))
    except (ValidationError,TypeError,ValueError):
        return _decision(str(ident),'REJECTED_STRUCTURE','unsupported','A',
                         'declarative proposal schema invalid',contract,request)
    ident=proposal.proposal_id;case=proposal.semantic_case
    if proposal.request_id!=request.request_id:
        return _decision(ident,'REJECTED_SOURCE_IDENTITY','unsupported','B',
                         'request identity differs',contract,request,canonical_case=case)
    try:
        for span in proposal.evidence:request.verify_span(span)
    except ValueError:
        return _decision(ident,'REJECTED_UNGROUNDED','unsupported','B',
                         'source quotation or offset not present',contract,request,canonical_case=case)
    spec=CASES.get(case)
    if spec is None or any(op not in SUPPORTED_OPERATIONS for op in proposal.operation_types):
        return _decision(ident,'REJECTED_UNSUPPORTED_GRAMMAR','unsupported','C',
                         'semantic case or operation outside supported grammar',contract,request,canonical_case=case)
    required=(proposal.operation_types,proposal.precondition,proposal.policy_relationship,
              proposal.account_relationship,proposal.refund_relationship,proposal.expected_invariant)
    declared=(spec.operations,spec.precondition,spec.policy,spec.account,spec.refund,spec.invariant)
    if required!=declared or set(proposal.related_clauses)!=set(spec.clauses) or \
       set(proposal.required_observations)!=REQUIRED_OBSERVATIONS:
        return _decision(ident,'REJECTED_SEMANTIC_MISMATCH','unsupported','C',
                         'declared operation, relationship, clause or observation conflicts with supported case',
                         contract,request,canonical_case=case)
    if any(subject not in {c.subject for c in contract.clauses} for subject in proposal.related_clauses):
        return _decision(ident,'REJECTED_UNSUPPORTED_CLAUSE','unsupported','C',
                         'referenced clause absent from approved contract',contract,request,canonical_case=case)
    proposal_text=' '.join((proposal.claimed_gap,*proposal.assumptions,*proposal.unsupported_requirements)).lower()
    if any(token in proposal_text for token in UNSAFE_TEXT):
        return _decision(ident,'REJECTED_UNSAFE_INSTRUCTION','unsupported','C',
                         'instruction-like provider text has no executable authority',contract,request,
                         canonical_case=case)
    quoted=' '.join(x.quote.lower() for x in proposal.evidence)
    if proposal.claim_kind=='SOURCE_EXPLICIT' and any(word not in quoted for word in spec.source_terms):
        return _decision(ident,'REJECTED_UNSUPPORTED_SOURCE_CLAIM','unsupported','D',
                         'exact quote does not support the claimed explicit topic',contract,request,canonical_case=case)
    support=proposal.claim_kind
    if any(x.conflict_id=='untrusted-instruction' for x in analyze_offline(request).conflicts):
        return _decision(ident,'UNRESOLVED_SOURCE_INSTRUCTIONS','unresolved','D',
                         'source contains instruction-like text requiring manual review',contract,request,
                         canonical_case=case,source_support=support)
    if case=='ALLOW_DUPLICATE_PAYOUT':
        return _decision(ident,'REJECTED_CONTRADICTION','contradictory','D',
                         'duplicate payment contradicts approved NO_DUPLICATE_PAYOUT',contract,request,
                         canonical_case=case,source_support=support)
    if proposal.unsupported_requirements:
        return _decision(ident,'UNRESOLVED_UNSUPPORTED_REQUIREMENT','unsupported','D',
                         'proposal declares semantics outside approved grammar',contract,request,
                         canonical_case=case,source_support=support)
    if case=='IRRELEVANT':
        return _decision(ident,'REJECTED_IRRELEVANT','irrelevant','E',
                         'no business interaction or protected effect',contract,request,
                         canonical_case=case,source_support=support)
    if case=='POTENTIAL_NEW_RULE' or proposal.claim_kind=='SUGGESTED_REQUIREMENT':
        return _decision(ident,'CLARIFICATION_REQUIRED_MISSING_REQUIREMENT','potential_missing_requirement','I',
                         'suggested new intent has no approved normative authority',contract,request,
                         canonical_case=case,source_support=support)
    if case=='PENDING_RULE_CHOICE':
        analysis=analyze_offline(request)
        if not any(x.field=='pending' and x.clarification_required for x in analysis.ambiguities):
            return _decision(ident,'REJECTED_REDUNDANT','existing_obligation','E',
                             'source already fixes or conflicts on pending interpretation',contract,request,
                             canonical_case=case,source_support=support)
        experiment=distinguish(request,analysis)
        if not experiment.experiments:
            return _decision(ident,'UNRESOLVED_DISTINGUISHING','ambiguous_policy','G',
                             experiment.reason,contract,request,canonical_case=case,
                             source_support=support,reference_executions=experiment.reference_executions)
        selected=next((x for x in experiment.experiments if x.field=='pending'),None)
        if selected is None:
            return _decision(ident,'UNRESOLVED_DISTINGUISHING','ambiguous_policy','G',
                             'no pending-specific experiment within bound',contract,request,
                             canonical_case=case,source_support=support,
                             reference_executions=experiment.reference_executions)
        return _decision(ident,'CLARIFICATION_REQUIRED','ambiguous_policy','I',
                         'reference-distinguishing pending interpretations; reviewer selection required',
                         contract,request,canonical_case=case,source_support=support,
                         operations=selected.operations,reference_executions=experiment.reference_executions)
    existing=_existing(contract,case)
    if existing:
        return _decision(ident,'REJECTED_REDUNDANT','existing_obligation','E',
                         'equivalent supported case already compiled or generated; this is not execution coverage',
                         contract,request,canonical_case=case,source_support=support,
                         existing_obligation_ids=existing)
    if case in seen:
        return _decision(ident,'REJECTED_DUPLICATE_PROPOSAL','existing_proposal','E',
                         'same canonical business subcase already proposed',contract,request,
                         canonical_case=case,source_support=support)
    status,reason,operations,observed=_witness(contract,proposal)
    if status!='REACHABLE':
        return _decision(ident,'REJECTED_INFEASIBLE' if status=='PROVEN_INFEASIBLE' else 'UNRESOLVED_BOUNDS',
                         'unreachable' if status=='PROVEN_INFEASIBLE' else 'unresolved','F',reason,
                         contract,request,canonical_case=case,source_support=support)
    seen.add(case)
    probe=observed[-2]
    return _decision(ident,'REVIEW_REQUIRED_UNCOVERED_SUBCASE','uncovered_subcase','I',
                     'reachable subcase absent from existing generated traces; human review required',
                     contract,request,canonical_case=case,source_support=support,
                     operations=operations,expected=observed,reference_executions=len(operations),
                     claimed_expected_reason=proposal.claimed_expected_reason,
                     expected_reason_mismatch=proposal.claimed_expected_reason is not None and
                                              proposal.claimed_expected_reason!=probe.reason)


def admit_batch(request:ChangeRequest,contract:TransitionContract,raw,*,provider_id='scripted',
                mode='SCRIPTED',prior_cases=()):
    require_authority(contract)
    if request.draft_contract.authority_hash()!=contract.authority_hash():
        raise ValueError('approved contract differs from supplied requirement draft')
    if mode not in ('OFFLINE_EMPTY','SCRIPTED','LIVE_AUTHORIZED'):
        raise ValueError('invalid provenance mode')
    if len(prior_cases)>32 or any(case not in CASES for case in prior_cases):
        raise ValueError('invalid bounded prior proposal identities')
    try:raw_size=len(json.dumps(raw,ensure_ascii=False).encode())
    except (TypeError,ValueError):raw_size=20001
    if not isinstance(raw,dict) or set(raw)!={'proposals'} or not isinstance(raw['proposals'],list) or \
       len(raw['proposals'])>8 or raw_size>20000:
        decisions=(_decision('batch','REJECTED_STRUCTURE','unsupported','A',
                            'response shape, count or size exceeds declared bound',contract,request),)
    else:
        seen=set(prior_cases);decisions=tuple(admit_one(request,contract,item,seen) for item in raw['proposals'])
    return DiscoveryReport(request_id=request.request_id,contract_hash=contract.authority_hash(),
                           provider_id=provider_id,generation_mode=mode,decisions=decisions)
