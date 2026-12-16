"""Versioned JSON evidence envelope. Hashes identify bytes, not authenticity."""
from dataclasses import asdict, is_dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any
from pydantic import BaseModel
from backend.app.contracts.models import TransitionContract, Observation
from backend.app.contracts.validation import diagnose
from backend.app.reference.model import ReferenceModel
from .gate import GateReport, REQUIRED

MAX_BUNDLE_BYTES = 4_000_000


def _plain(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if is_dataclass(value):
        return {k:_plain(v) for k,v in asdict(value).items()}
    if isinstance(value,tuple):
        return [_plain(v) for v in value]
    if isinstance(value,list):
        return [_plain(v) for v in value]
    if isinstance(value,dict):
        return {k:_plain(v) for k,v in value.items()}
    return value


def _canonical(value: dict) -> bytes:
    return json.dumps(value,sort_keys=True,separators=(",", ":"),ensure_ascii=False).encode()


def export_bundle(contract: TransitionContract, report: GateReport, records, path: Path,
                  intent_context: dict | None = None, scoped_report=None,
                  candidate_manifest: dict | None = None) -> str:
    from .finding import build_finding
    from .minimize import minimize
    from .diagnosis import diagnose as diagnose_failure
    findings=[];reductions=[];diagnoses=[]
    for plan,result,replay in records:
        if replay is None or not result.discrepancies:
            continue
        reduction=diagnosis=None
        if replay.status=="CONFIRMED":
            reduction=minimize(contract,plan,report.candidate_id,replay,attempt_budget=100)
            diagnosis=diagnose_failure(contract,plan,replay,report.candidate_id,execution_budget=3)
        findings.append(_plain(build_finding(contract,plan,report.candidate_id,replay,reduction,diagnosis)))
        reductions.append(_plain(reduction))
        diagnoses.append(_plain(diagnosis))
    payload={"schema_version":2 if intent_context is not None else 1,
        "contract":contract.model_dump(mode="json"),
        "contract_hash":contract.authority_hash(), "old_policy_hash":contract.old_policy.content_hash(),
        "new_policy_hash":contract.new_policy.content_hash(),"candidate_id":report.candidate_id,
        "fixture_id":contract.fixture_id,"reference_id":"reference-model-v1",
        "adapter_id":"sqlite-local","gate":_plain(report),"findings":findings,
        "reductions":reductions,"diagnoses":diagnoses,
        "executions":[{"plan":_plain(plan),"result":_plain(result),"replay":_plain(replay)}
                      for plan,result,replay in records]}
    if intent_context is not None:
        from backend.app.intent.approval import ApprovedIntent, verify_approval
        from backend.app.intent.models import ChangeRequest, ApprovalRecord
        request=intent_context['request'];approval=intent_context['approval']
        verify_approval(request,ApprovedIntent(contract,approval))
        payload['intent_context']=_plain(intent_context)
    if scoped_report is not None:
        if candidate_manifest is None or scoped_report.base != report:
            raise ValueError('scoped evidence needs matching base report and candidate manifest')
        payload['schema_version']=3
        payload.setdefault('intent_context',None)
        payload['scope']={'id':scoped_report.scope_id,'version':scoped_report.scope_version}
        payload['scoped_gate']=_plain(scoped_report)
        payload['interaction']=_plain(scoped_report.interaction)
        payload['candidate_manifest']=_plain(candidate_manifest)
    digest=sha256(_canonical(payload)).hexdigest()
    body={**payload,"content_hash":digest}
    encoded=json.dumps(body,sort_keys=True,indent=2,ensure_ascii=False).encode()
    if len(encoded)>MAX_BUNDLE_BYTES:
        raise ValueError("bundle size limit exceeded")
    path.write_bytes(encoded+b"\n")
    return digest


def load_bundle(path: Path) -> dict:
    if path.stat().st_size>MAX_BUNDLE_BYTES:
        raise ValueError("bundle size limit exceeded")
    value=json.loads(path.read_text())
    if not isinstance(value,dict):
        raise ValueError("unsupported bundle shape")
    version=value.get('schema_version')
    expected_keys={"schema_version","contract","contract_hash",
            "old_policy_hash","new_policy_hash","candidate_id","fixture_id","reference_id",
            "adapter_id","gate","executions","findings","reductions","diagnoses","content_hash"}
    if version==2:
        expected_keys.add('intent_context')
    if version==3:
        expected_keys.update(('intent_context','scope','scoped_gate','interaction','candidate_manifest'))
    if set(value)!=expected_keys:
        raise ValueError("unsupported bundle schema or shape")
    if version not in (1,2,3):
        raise ValueError("unsupported bundle schema")
    claimed=value.pop("content_hash")
    actual=sha256(_canonical(value)).hexdigest()
    value["content_hash"]=claimed
    if claimed!=actual:
        raise ValueError("bundle content hash mismatch")
    contract=TransitionContract.model_validate_json(json.dumps(value["contract"]))
    if diagnose(contract):
        raise ValueError("invalid approved contract in bundle")
    if (value["contract_hash"]!=contract.authority_hash() or
        value["old_policy_hash"]!=contract.old_policy.content_hash() or
        value["new_policy_hash"]!=contract.new_policy.content_hash() or
        value["fixture_id"]!=contract.fixture_id or
        value["gate"]["contract_hash"]!=contract.authority_hash() or
        value["gate"]["candidate_id"]!=value["candidate_id"] or
        value["gate"]["fixture_id"]!=contract.fixture_id):
        raise ValueError("evidence binding mismatch")
    if version==2 or (version==3 and value['intent_context'] is not None):
        from backend.app.intent.models import ChangeRequest, ApprovalRecord, IntentAnalysisResult
        from backend.app.intent.approval import ApprovedIntent, verify_approval
        from backend.app.intent.consistency import check_consistency
        context=value['intent_context']
        request=ChangeRequest.model_validate_json(json.dumps(context['request']))
        approval=ApprovalRecord.model_validate_json(json.dumps(context['approval']))
        verify_approval(request,ApprovedIntent(contract,approval))
        analysis=IntentAnalysisResult.model_validate_json(json.dumps(context['analysis']))
        if analysis.request_id!=request.request_id or analysis.source_hashes!=approval.source_hashes or \
           check_consistency(request,analysis) or \
           set(approval.resolved_ambiguity_ids)!={a.ambiguity_id for a in analysis.ambiguities}:
            raise ValueError('intent analysis binding mismatch')
        selected=[h for h in analysis.hypotheses if h.hypothesis_id in approval.selected_hypothesis_ids]
        if len(selected)!=len(approval.selected_hypothesis_ids) or len({h.field for h in selected})!=len(selected):
            raise ValueError('invalid reviewed hypothesis selection')
        for h in selected:
            for span in h.evidence:request.verify_span(span)
            if contract.rule(h.field)!=h.value:
                raise ValueError('reviewed interpretation differs from approved contract')
        if context.get('experiments') is not None:
            from backend.app.intent.disambiguation import synthesize as disambiguate
            expected_experiments=_plain(disambiguate(request,analysis))
            if context['experiments']!=expected_experiments:
                raise ValueError('stored intent experiments disagree with reference analysis')
    for finding in value["findings"]:
        if (finding.get("schema_version")!=1 or finding.get("contract_hash")!=contract.authority_hash() or
            finding.get("candidate_id")!=value["candidate_id"] or
            finding.get("fixture_id")!=contract.fixture_id or
            finding.get("reference_id")!=value["reference_id"]):
            raise ValueError("finding binding mismatch")
    if value['gate']['decision']=='BLOCK':
        confirmed=set()
        for entry in value['executions']:
            replay=entry.get('replay')
            if replay and replay.get('status')=='CONFIRMED' and len(replay.get('attempts',()))>=2:
                confirmed.add(replay.get('target_fingerprint'))
        if not value['gate']['blocking'] or not set(value['gate']['blocking']).issubset(confirmed):
            raise ValueError('stored BLOCK lacks required replay evidence')
    if value["gate"]["decision"]=="PASS":
        coverage={(e["obligation"],e["subcase"]) for e in value["gate"]["satisfied"]+value["gate"]["inapplicable"]}
        required={(name,case) for name,cases in REQUIRED.items() for case in cases}
        if coverage!=required or value["gate"]["blocking"] or value["gate"]["unresolved"]:
            raise ValueError("stored PASS lacks required coverage")
        if len(value["executions"])!=value["gate"]["executed_traces"]:
            raise ValueError("execution count mismatch")
        # Check stored expected outcomes against the independent oracle and
        # reject stored candidate discrepancies despite a claimed PASS.
        exercised=set()
        from backend.app.planner.synthesis import Plan
        from .gate import targeted
        from backend.app.planner.analysis import compile_obligations
        valid_obligations={o.id for o in compile_obligations(contract)}
        for entry in value["executions"]:
            from backend.app.contracts.models import TypedOperation
            model=ReferenceModel(contract)
            operations=tuple(TypedOperation.model_validate_json(json.dumps(o)) for o in entry["plan"]["operations"])
            metadata=entry['plan']
            plan=Plan(metadata['trace_id'],metadata['obligation_id'],operations,
                      metadata['activation_index'],metadata['reason'],metadata['status'])
            if plan.obligation_id not in valid_obligations or not (0<plan.activation_index<len(operations)-1) or \
               operations[plan.activation_index].kind!='ACTIVATE':
                raise ValueError('stored PASS has invalid transition plan')
            expected=tuple(model.apply(op) for op in operations)
            raw=entry["result"]
            if raw["status"]!="COMPLETE" or raw["discrepancies"] or len(raw["expected"])!=len(expected) or len(raw["actual"])!=len(expected):
                raise ValueError("stored PASS has incomplete execution")
            for i,observation in enumerate(expected):
                if (Observation.model_validate_json(json.dumps(raw["expected"][i]))!=observation or
                    Observation.model_validate_json(json.dumps(raw["actual"][i]))!=observation):
                    raise ValueError("stored PASS observations disagree with oracle")
            name=plan.obligation_id.rsplit(':',1)[-1]
            if name=='aggregate' and (operations[-1].kind!='DISBURSE' or
                expected[-1].reason!='AGGREGATE_CAP' or
                not any(o.accepted and o.reason=='PAID' for o in expected[:plan.activation_index])):
                raise ValueError('stored PASS aggregate subcase did not exercise cap crossing')
            exercised.update((name,subcase) for subcase in targeted(contract,plan))
        valid_inapplicable={('pending','below')} if (contract.new_policy.approval_limit_minor if
            contract.rule('pending')=='ACTIVE_POLICY' else contract.old_policy.approval_limit_minor)==1 else set()
        claimed_inapplicable={(e['obligation'],e['subcase']) for e in value['gate']['inapplicable']}
        claimed_satisfied={(e['obligation'],e['subcase']) for e in value['gate']['satisfied']}
        if (claimed_inapplicable!=valid_inapplicable or not claimed_satisfied.issubset(exercised) or
            any(e['reason']!='no positive integer minor unit below governing limit 1'
                for e in value['gate']['inapplicable'])):
            raise ValueError('stored PASS subcases lack valid execution evidence')
    if version==3:
        from .enhanced_validation import validate_scoped_evidence
        validate_scoped_evidence(contract,value)
    return value
