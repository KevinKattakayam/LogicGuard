"""Validate and render experimental recommendation records from retained evidence."""
import json
from pathlib import Path
from backend.app.experimental.external_adapter.recommendation import from_evidence

def build():
    raw=json.loads(Path('benchmarks/raw/phase13_correction_evaluation_corrected.json').read_text())
    originals={x['fault']:x for x in raw['original_defects']}
    reports=[from_evidence(originals[row['original_fault']],row).model_dump(mode='json')
             for row in raw['rows']]
    return {'schema_version':1,'experimental_scope':'CORRECTIVE_RECOMMENDATION_EXPERIMENT_V1',
        'protocol_sha256':raw['protocol_sha256'],'amendment_sha256':raw['amendment_sha256'],
        'source_evidence_contract_hash':raw['contract_hash'],
        'signed_release_authority':False,'recommendations':reports}

if __name__=='__main__':print(json.dumps(build(),indent=2,sort_keys=True))
