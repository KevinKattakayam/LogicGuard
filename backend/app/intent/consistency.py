"""Supported static and executable conflicts, not general satisfiability."""
from backend.app.intent.models import (ChangeRequest, IntentAnalysisResult, IntentHypothesis,
    ContractConflict, SourceSpan)
from backend.app.intent.disambiguation import synthesize
from backend.app.contracts.validation import diagnose as contract_diagnose


def check_assignments(request: ChangeRequest, assignments: tuple[tuple[str,object],...]) -> tuple[ContractConflict,...]:
    authoritative={'approval_limit_minor':request.draft_contract.new_policy.approval_limit_minor,
                   'aggregate_cap_minor':request.draft_contract.new_policy.aggregate_cap_minor,
                   'approver_roles':request.draft_contract.new_policy.approver_roles}
    seen={};out=[]
    for field,value in assignments:
        if field not in authoritative:
            out.append(ContractConflict(conflict_id=f'unsupported-{field}',classification='UNSUPPORTED',field=field,
                explanation='field outside authoritative policy grammar'))
        elif value!=authoritative[field]:
            out.append(ContractConflict(conflict_id=f'authoritative-{field}',classification='STATIC',field=field,
                explanation='declared assignment conflicts with validated policy snapshot'))
        elif field in seen and seen[field]!=value:
            out.append(ContractConflict(conflict_id=f'duplicate-{field}',classification='STATIC',field=field,
                explanation='incompatible assignments to one policy field'))
        seen[field]=value
    return tuple(out)


def executable_rule_conflict(request: ChangeRequest, field: str, values: tuple[str,str]) -> ContractConflict:
    if field not in ('pending','approved'):
        return ContractConflict(conflict_id=f'unsupported-{field}',classification='UNSUPPORTED',field=field,
                                explanation='no executable conflict grammar for field')
    source=request.sources[0]
    span=SourceSpan(source_id=source.source_id,start=0,end=len(source.text),quote=source.text)
    try:
        hypotheses=tuple(IntentHypothesis(hypothesis_id=f'conflict-{field}-{v}',field=field,value=v,
            evidence=(span,),origin='EXPLICIT',rationale='conflicting declared rule') for v in values)
    except ValueError:
        return ContractConflict(conflict_id=f'unsupported-{field}',classification='UNSUPPORTED',field=field,
                                explanation='unsupported rule value')
    analysis=IntentAnalysisResult(request_id=request.request_id,
        source_hashes=tuple((s.source_id,s.content_hash) for s in request.sources),policy_diff=(),
        hypotheses=hypotheses,ambiguities=(),questions=(),conflicts=(),provider_id='deterministic-conflict-check',status='ANALYZED')
    result=synthesize(request,analysis)
    if result.experiments:
        return ContractConflict(conflict_id=f'executable-{field}',classification='EXECUTABLE',field=field,
            explanation='two asserted supported rules demand different reference outcomes',
            hypothesis_ids=tuple(h.hypothesis_id for h in hypotheses),experiment_id=result.experiments[0].experiment_id)
    return ContractConflict(conflict_id=f'bounded-{field}',classification='STATIC',field=field,
        explanation='incompatible rule assignments; no executable separation found within supported bound',
        hypothesis_ids=tuple(h.hypothesis_id for h in hypotheses))


def check_consistency(request: ChangeRequest, analysis: IntentAnalysisResult) -> tuple[ContractConflict,...]:
    out=list(analysis.conflicts)
    for diagnostic in contract_diagnose(request.draft_contract):
        if diagnostic.rule_id not in ('NOT_APPROVED','APPROVAL_IDENTITY'):
            out.append(ContractConflict(conflict_id=diagnostic.rule_id,classification='STATIC',field=diagnostic.path,
                                        explanation=diagnostic.explanation))
    for field in ('pending','approved'):
        if any(x.field==field and x.classification=='STATIC' for x in out):
            values=('ACTIVE_POLICY','CREATION_POLICY') if field=='pending' else ('PRESERVE_APPROVAL','RECHECK_ON_PAYMENT')
            out.append(executable_rule_conflict(request,field,values))
    return tuple(out)
