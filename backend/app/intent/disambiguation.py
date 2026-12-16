"""Executable hypothesis partitioning using only the independent reference model."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product, combinations
import json
from backend.app.contracts.models import TransitionClause, TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.intent.models import ChangeRequest, IntentAnalysisResult, DistinguishingExperiment


@dataclass(frozen=True)
class DisambiguationResult:
    status: str
    experiments: tuple[DistinguishingExperiment,...]
    unresolved_pairs: tuple[tuple[str,str],...]
    reference_executions: int
    candidate_traces: int
    reason: str


def _ops(kind,amount,role):
    def op(k,i,refund='r1',value=None,actor=None):
        return TypedOperation(kind=k,operation_id=f'intent-{kind}-{i}',account_id='a1',refund_id=refund,
                              amount_minor=value,actor_role=actor)
    if kind=='pending':
        return (op('CREATE',1,value=amount),op('ACTIVATE',2,refund='sys'),op('APPROVE',3,actor=role))
    return (op('CREATE',1,value=amount),op('APPROVE',2,actor=role),
            op('ACTIVATE',3,refund='sys'),op('DISBURSE',4))


def _contract(request,selected):
    rules={c.subject:c.rule for c in request.draft_contract.clauses}
    rules.update(selected)
    clauses=tuple(TransitionClause(subject=s,rule=r) for s,r in sorted(rules.items()))
    return request.draft_contract.model_copy(update={'clauses':clauses})


def _signature(obs):
    rec=next((r for r in obs.records if r.refund_id=='r1'),None)
    return (obs.accepted,obs.reason,rec.status if rec else None,
            rec.approval_policy if rec else None,rec.payout_policy if rec else None,obs.ledger)


def synthesize(request: ChangeRequest, analysis: IntentAnalysisResult,
               max_hypotheses: int = 8, max_traces: int = 16,
               max_reference_executions: int = 64,
               strategy: str = 'greedy') -> DisambiguationResult:
    if strategy not in ('greedy','first_valid'):
        raise ValueError('unsupported experiment selection strategy')
    if request.request_id!=analysis.request_id or tuple((s.source_id,s.content_hash) for s in request.sources)!=analysis.source_hashes:
        raise ValueError('analysis source identity mismatch')
    if any(x.status=='UNSUPPORTED' for x in analysis.ambiguities) or analysis.conflicts:
        return DisambiguationResult('UNSUPPORTED',(),(),0,0,'unsupported or conflicting intent')
    groups={}
    for h in analysis.hypotheses:
        for span in h.evidence:request.verify_span(span)
        groups.setdefault(h.field,[]).append(h)
    combinations_=[dict(zip(groups,choices)) for choices in product(*(groups[f] for f in groups))]
    if len(combinations_)>max_hypotheses:
        return DisambiguationResult('UNRESOLVED',(),(),0,0,'hypothesis combination bound exceeded')
    worlds=[]
    for choice in combinations_:
        world_id='|'.join(sorted(h.hypothesis_id for h in choice.values()))
        worlds.append((world_id,{field:h.value for field,h in choice.items()}))
    pairs=set(tuple(sorted((a[0],b[0]))) for a,b in combinations(worlds,2))
    if not pairs:
        return DisambiguationResult('NO_AMBIGUITY',(),(),0,0,'one supported interpretation')
    old,new=request.draft_contract.old_policy,request.draft_contract.new_policy
    candidates=[]
    if len(groups.get('pending',()))>1:
        low,high=sorted((old.approval_limit_minor,new.approval_limit_minor))
        values={low+1,high} if low<high else {low}
        for amount in sorted(values):
            if amount>0:candidates.append(('pending',_ops('pending',amount,new.approver_roles[0])))
    if len(groups.get('approved',()))>1:
        amount=(new.approval_limit_minor+1 if old.approval_limit_minor>new.approval_limit_minor
                else min(old.approval_limit_minor,new.aggregate_cap_minor))
        if 0<amount<=min(old.approval_limit_minor,new.aggregate_cap_minor):
            candidates.append(('approved',_ops('approved',amount,old.approver_roles[0])))
    candidates=candidates[:max_traces]
    executions=0; evaluated=[]
    for field,ops in candidates:
        if executions+len(worlds)>max_reference_executions:
            return DisambiguationResult('UNRESOLVED',tuple(evaluated),tuple(sorted(pairs)),executions,len(evaluated),
                                        'reference execution budget exhausted')
        outcomes=[]
        for world_id,selected in worlds:
            model=ReferenceModel(_contract(request,selected),simulation=True)
            last=None
            for op in ops:last=model.apply(op)
            executions+=1
            outcomes.append((world_id,json.dumps(_signature(last),default=str)))
        unique={value for _,value in outcomes}
        if len(unique)>1:
            digest=sha256(json.dumps([o.model_dump(mode='json') for o in ops],sort_keys=True).encode()).hexdigest()[:16]
            evaluated.append(DistinguishingExperiment(experiment_id=digest,field=field,
                hypothesis_ids=tuple(w[0] for w in worlds),operations=ops,
                activation_index=next(i for i,o in enumerate(ops) if o.kind=='ACTIVATE'),
                outcomes=tuple(outcomes),status='DISTINGUISHES',reason='reference outcomes partition valid hypotheses',
                reference_executions=len(worlds)))
    if not evaluated:
        return DisambiguationResult('BOUNDED_EQUIVALENT',(),tuple(sorted(pairs)),executions,len(candidates),
                                    'no distinguishing candidate in bounded supported vocabulary')
    selected_experiments=[];remaining=set(pairs)
    if strategy=='first_valid':
        best=evaluated[0]
        values=dict(best.outcomes)
        remaining={pair for pair in remaining if values[pair[0]]==values[pair[1]]}
        return DisambiguationResult('DISTINGUISHED' if not remaining else 'PARTIAL',(best,),
            tuple(sorted(remaining)),executions,len(candidates),'first valid distinguishing experiment baseline')
    while evaluated and remaining:
        def separated(experiment):
            values=dict(experiment.outcomes)
            return {pair for pair in remaining if values[pair[0]]!=values[pair[1]]}
        evaluated.sort(key=lambda e:(-len(separated(e)),len(e.operations),
                                     next((o.amount_minor for o in e.operations if o.kind=='CREATE'),0),
                                     e.experiment_id))
        best=evaluated.pop(0)
        useful=separated(best)
        if not useful:break
        selected_experiments.append(best)
        remaining-=useful
    return DisambiguationResult('DISTINGUISHED' if not remaining else 'PARTIAL',tuple(selected_experiments),
        tuple(sorted(remaining)),executions,len(candidates),'greedy new-pair separation, then shorter trace')
