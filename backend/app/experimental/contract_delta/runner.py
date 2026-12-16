"""Four fresh worlds, bounded relational classifications and unsigned evidence validation."""
from __future__ import annotations
from dataclasses import asdict
from hashlib import sha256
import json
from backend.app.contracts.models import Observation,TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService
from backend.app.experimental.oracle_assurance.worlds import _reference_fault
from backend.app.experimental.cross_domain.models import InventoryObservation
from .temporal import check_inventory_v2
from .versions import VersionedInventoryReference,VersionedInventoryTarget
from .witnesses import PairedPlan
from .models import RelationalDelta
from .refund_properties import check_refund_delta_properties

WORLDS=('previous_reference','updated_reference','previous_target','updated_target')


def _canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),default=str)
def _seal(x):return sha256(_canonical(x).encode()).hexdigest()


def refund_projection(obs:Observation,op:TypedOperation):
    rec=next((r for r in obs.records if r.refund_id==op.refund_id),None)
    payout=next((x for x in obs.ledger if x[0]==op.refund_id),None)
    return (obs.accepted,obs.reason,None if rec is None else (rec.account_id,rec.amount_minor,rec.status.value),payout)


def inventory_projection(obs:InventoryObservation,op):
    r=next((x for x in obs.reservations if x.reservation==op.reservation),None)
    return (obs.accepted,obs.reason,None if r is None else (r.owner,r.product,r.quantity,r.fulfilled,r.status),
            tuple((x.product,x.on_hand,x.available,x.received,x.shipped) for x in obs.stock),
            tuple((x.shipment,x.reservation,x.quantity) for x in obs.shipments))


def _run_refund(contract,ops,*,target_fault=None,reference_fault=None,observation_fault=None):
    reference=ReferenceModel(contract);target=RefundService(contract,fault=target_fault)
    expected=[];raw=[]
    try:
        for op in ops:
            e=reference.apply(op)
            if reference_fault:e=_reference_fault(e,op,contract,reference_fault)
            expected.append(e);raw.append(target.execute(op))
        direct_ledger=tuple(tuple(x) for x in target.db.execute('SELECT refund_id,account,amount FROM payouts ORDER BY refund_id'))
    finally:target.db.close()
    actual=list(raw)
    if observation_fault=='DROP_FINAL_LEDGER':
        actual[-1]=actual[-1].model_copy(update={'ledger':()})
    elif observation_fault is not None:raise ValueError('unsupported refund observation fault')
    return tuple(expected),tuple(actual),tuple(raw),direct_ledger


def _run_inventory(contract,version,ops,*,target_fault=None,reference_fault=None,observation_fault=None):
    reference=VersionedInventoryReference(contract,version,reference_fault)
    target=VersionedInventoryTarget(contract,version,
        None if target_fault in (None,'correct','FULL_ONLY') else target_fault,
        force_full_only=target_fault=='FULL_ONLY')
    expected=[];raw=[]
    try:
        for op in ops:expected.append(reference.apply(op));raw.append(target.execute(op))
        direct_stock=tuple(tuple(x) for x in target.target.db.execute(
            'SELECT product,on_hand,available,received,shipped FROM stock ORDER BY product'))
    finally:target.close()
    actual=list(raw)
    if observation_fault=='DROP_FINAL_STOCK':actual[-1]=actual[-1].model_copy(update={'stock':()})
    elif observation_fault is not None:raise ValueError('unsupported inventory observation fault')
    return tuple(expected),tuple(actual),tuple(raw),direct_stock


def _properties(domain,contract,ops,observations):
    return asdict(check_refund_delta_properties(contract,ops,observations) if domain=='refund'
                  else check_inventory_v2(contract,ops,observations))


def run_case(case:dict,delta:RelationalDelta,previous,updated,plan:PairedPlan,*,inventory_contract=None)->dict:
    if case['domain']!=delta.domain or plan.declaration.domain!=delta.domain:
        raise ValueError('domain mismatch')
    ops=plan.operations
    if len(ops)>12 or tuple(x.operation_id for x in ops)!=plan.declaration.operation_ids:
        raise ValueError('operation identity or bound mismatch')
    if delta.domain=='refund':
        if previous.authority_hash()!=delta.previous_contract_hash or updated.authority_hash()!=delta.updated_contract_hash:
            raise ValueError('contract identity mismatch')
        old_ref,old_target,_,old_direct=_run_refund(previous,ops,target_fault=None if case['old_target']=='correct' else case['old_target'])
        new_ref,new_target,new_raw,new_direct=_run_refund(updated,ops,
            target_fault=None if case['new_target']=='correct' else case['new_target'],
            reference_fault=None if case['new_reference']=='correct' else case['new_reference'],
            observation_fault=case.get('new_observation_fault'))
        proj=refund_projection
        raw_final=tuple(new_raw[-1].ledger)
    else:
        if inventory_contract is None or previous.content_hash()!=delta.previous_contract_hash or updated.content_hash()!=delta.updated_contract_hash:
            raise ValueError('contract identity mismatch')
        old_ref,old_target,_,old_direct=_run_inventory(inventory_contract,previous,ops,
            target_fault=case['old_target'])
        new_ref,new_target,new_raw,new_direct=_run_inventory(inventory_contract,updated,ops,
            target_fault=case['new_target'],reference_fault=None if case['new_reference']=='correct' else case['new_reference'],
            observation_fault=case.get('new_observation_fault'))
        proj=inventory_projection
        raw_final=tuple((x.product,x.on_hand,x.available,x.received,x.shipped) for x in new_raw[-1].stock)
    if len(old_ref)!=len(ops) or len(new_ref)!=len(ops) or len(old_target)!=len(ops) or len(new_target)!=len(ops):
        raise ValueError('incomplete four-world observations')
    props={
        'previous_reference':_properties(delta.domain,previous if delta.domain=='refund' else inventory_contract,ops,old_ref),
        'previous_target':_properties(delta.domain,previous if delta.domain=='refund' else inventory_contract,ops,old_target),
        'updated_reference':_properties(delta.domain,updated if delta.domain=='refund' else inventory_contract,ops,new_ref),
        'updated_target':_properties(delta.domain,updated if delta.domain=='refund' else inventory_contract,ops,new_target),
    }
    old_diff=tuple(i for i,(a,b) in enumerate(zip(old_ref,old_target)) if a!=b)
    new_diff=tuple(i for i,(a,b) in enumerate(zip(new_ref,new_target)) if a!=b)
    ref_change=tuple(i for i,(op,a,b) in enumerate(zip(ops,old_ref,new_ref)) if proj(a,op)!=proj(b,op))
    target_change=tuple(i for i,(op,a,b) in enumerate(zip(ops,old_target,new_target)) if proj(a,op)!=proj(b,op))
    observation_conflict=case.get('new_observation_fault') is not None and raw_final==new_direct and \
        (not new_target[-1].ledger if delta.domain=='refund' else not new_target[-1].stock)
    previous_bad=bool(old_diff or props['previous_target']['violations'])
    updated_ref_bad=bool(props['updated_reference']['violations'])
    updated_target_bad=bool(props['updated_target']['violations'])
    expected_change=plan.declaration.expected_reference_difference
    findings=[]
    if observation_conflict:findings.append('OBSERVATION_CONFLICT')
    elif props['updated_target']['status']=='UNRESOLVED' or props['updated_reference']['status']=='UNRESOLVED':
        findings.append('UNRESOLVED')
    elif updated_ref_bad and updated_target_bad and not new_diff:
        findings.append('SHARED_SEMANTIC_VIOLATION')
    elif updated_ref_bad and not updated_target_bad:
        findings.append('ORACLE_CONFLICT')
    elif previous_bad and new_diff:
        shared=set(props['previous_target']['violations'])&set(props['updated_target']['violations'])
        if shared:findings.append('INHERITED_VIOLATION')
        else:findings.extend(('UNINTENDED_REGRESSION','UNRESOLVED_INHERITANCE'))
    elif previous_bad and not new_diff:findings.append('RESOLVED_PRIOR_VIOLATION')
    elif new_diff and expected_change and target_change!=ref_change:
        findings.append('MISSING_CHANGE')
    elif new_diff and not expected_change:findings.append('UNINTENDED_REGRESSION')
    elif new_diff:findings.append('UNRESOLVED')
    elif case.get('require_change_coverage') and not ref_change:
        findings.append('CHANGE_COVERAGE_GAP')
    elif expected_change and ref_change and target_change==ref_change:
        findings.append('EXPECTED_CHANGE')
    elif not expected_change and not ref_change and not target_change:
        findings.append('BOUNDED_PRESERVATION')
    else:findings.append('UNRESOLVED')
    worlds={name:[x.model_dump(mode='json') for x in observations] for name,observations in zip(WORLDS,
        (old_ref,new_ref,old_target,new_target))}
    report={'schema_version':1,'scope':'UNSIGNED_V2C_EXPERIMENT','case_id':case['id'],'domain':delta.domain,
        'delta_identity':delta.content_hash(),'delta':delta.model_dump(mode='json'),
        'previous_contract_identity':delta.previous_contract_hash,'updated_contract_identity':delta.updated_contract_hash,
        'candidate_identities':{'previous':case['old_target'],'updated':case['new_target']},
        'reference_identities':{'previous':'correct','updated':case['new_reference']},
        'observation_mapping':delta.observation_mapping,'observation_fault':case.get('new_observation_fault'),
        'initial_correspondence':delta.initial_correspondence,'witness':plan.declaration.model_dump(mode='json'),
        'operations':[x.model_dump(mode='json') for x in ops],'worlds':worlds,'properties_v2':props,
        'previous_discrepancy_indices':old_diff,'updated_discrepancy_indices':new_diff,
        'reference_change_indices':ref_change,'target_change_indices':target_change,
        'direct_raw_final_matches':raw_final==new_direct,'findings':tuple(findings),
        'coverage':{'change_exercised':bool(ref_change),'required_final_observation':True},
        'human_review_required':True}
    report['integrity_sha256']=_seal(report)
    return report


def seal_evidence(record:dict)->dict:
    copy={k:v for k,v in record.items() if k!='integrity_sha256'}
    return {**copy,'integrity_sha256':_seal(copy)}


def verify_evidence(record:dict,*,trusted_sha256:str|None=None)->bool:
    if set(WORLDS)!=set(record.get('worlds',{})) or record.get('scope')!='UNSIGNED_V2C_EXPERIMENT':return False
    operations=record.get('operations');ids=[x.get('operation_id') for x in operations] if isinstance(operations,list) else []
    if not ids or len(ids)!=len(set(ids)) or ids!=record.get('witness',{}).get('operation_ids'):return False
    if any(len(record['worlds'][name])!=len(ids) or [x.get('operation_id') for x in record['worlds'][name]]!=ids for name in WORLDS):
        return False
    if record.get('delta_identity')!=sha256(_canonical(record.get('delta',{})).encode()).hexdigest():return False
    stated=record.get('integrity_sha256');copy={k:v for k,v in record.items() if k!='integrity_sha256'}
    if stated!=_seal(copy):return False
    return trusted_sha256 is None or trusted_sha256==stated
