"""Independent structural review of unsigned four-world records against frozen case input."""
from .runner import WORLDS,verify_evidence


def verify_against_case(record:dict,case:dict,*,trusted_record_sha256:str)->bool:
    if not verify_evidence(record,trusted_sha256=trusted_record_sha256):return False
    delta=record.get('delta',{});witness=record.get('witness',{});props=record.get('properties_v2',{})
    if (record.get('domain')!=case.get('domain') or record.get('case_id')!=case.get('id') or
        delta.get('domain')!=record.get('domain') or witness.get('domain')!=record.get('domain') or
        delta.get('previous_contract_hash')!=record.get('previous_contract_identity') or
        delta.get('updated_contract_hash')!=record.get('updated_contract_identity') or
        delta.get('observation_mapping')!=record.get('observation_mapping') or
        witness.get('obligation_id')!=case.get('witness') or
        record.get('expected_findings')!=case.get('expected_findings') or
        record.get('candidate_identities')!={'previous':case.get('old_target'),'updated':case.get('new_target')} or
        record.get('reference_identities')!={'previous':'correct','updated':case.get('new_reference')} or
        record.get('observation_fault')!=case.get('new_observation_fault') or
        set(props)!=set(WORLDS)):
        return False
    for name in WORLDS:
        p=props[name]
        if p.get('status') not in ('SATISFIED','VIOLATED','UNRESOLVED') or 'violations' not in p:
            return False
    if record.get('coverage',{}).get('required_final_observation') is not True:return False
    return True
