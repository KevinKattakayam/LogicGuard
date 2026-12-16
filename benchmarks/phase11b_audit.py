"""Read-only integrity and accounting audit for the private Phase 11B live runs."""
import argparse
import json
from pathlib import Path

from benchmarks.phase11b_live import (
    AMENDMENT_V2_HASH, AMENDMENT_V3_HASH, DATASET_HASH, ENDPOINT, MODEL,
    PRIOR_SMOKE_HASH, PROTOCOL_HASH, SECOND_SMOKE_HASH, V3_CUMULATIVE_ATTEMPTS,
    _attempt_record, _smoke_ok, _v3_claim, _v3_claim_path,
    _verify_prior_attempt, _verify_second_attempt, load_inputs,
)


def audit(original: Path, second: Path, final: Path) -> dict:
    """Validate recorded attempts; never make a provider call or rewrite evidence."""
    prior = [_verify_prior_attempt(original), _verify_second_attempt(second, original)]
    assert final.is_dir() and final.parent.resolve() == original.parent.resolve()
    assert json.loads(_v3_claim_path(original).read_text()) == _v3_claim(final)
    manifest = json.loads((final / 'manifest.json').read_text())
    expected_manifest = {
        'study': 'PHASE11B_AMENDED_V3_EXPLORATORY',
        'dataset_sha256': DATASET_HASH, 'protocol_sha256': PROTOCOL_HASH,
        'amendment_v2_sha256': AMENDMENT_V2_HASH,
        'amendment_v3_sha256': AMENDMENT_V3_HASH,
        'prior_smoke_sha256': PRIOR_SMOKE_HASH,
        'second_smoke_sha256': SECOND_SMOKE_HASH,
        'prior_attempts': 2, 'maximum_attempts': V3_CUMULATIVE_ATTEMPTS,
        'model': MODEL, 'endpoint': ENDPOINT, 'release_authority': False,
    }
    for field, value in expected_manifest.items():
        assert manifest.get(field) == value, f'final manifest mismatch: {field}'
    cases, contract = load_inputs()
    entries = [dict(cases[0], case_id='smoke_ownership_payment', partition='smoke'), *cases]
    assert len(entries) == 15
    expected_files = {'manifest.json', 'attempts-summary.json'}
    records = list(prior)
    rows = []
    for index, entry in enumerate(entries):
        stem = f'{index:02d}'
        intent_name = f'{stem}-attempt-intent.json'
        result_name = f'{stem}-{entry["case_id"]}.json'
        record_name = f'{stem}-attempt-record.json'
        expected_files.update((intent_name, result_name, record_name))
        intent = json.loads((final / intent_name).read_text())
        assert intent == {'case_id': entry['case_id'], 'attempt_number': index + 3,
                          'requested_model': MODEL, 'endpoint': ENDPOINT}
        row = json.loads((final / result_name).read_text())
        assert row['case_id'] == entry['case_id'] and row['attempts'] == 1
        assert row['requested_model'] == MODEL and row['provider_id'] == f'api:{MODEL}'
        assert row['partition'] == entry['partition']
        assert row['http_status'] in (200, 503)
        if row['http_status'] == 200:
            assert row['returned_model'] == MODEL
        if row['admission'] is not None:
            assert row['admission']['signed_release_authority'] is False
            assert row['admission']['generation_mode'] == 'LIVE_AUTHORIZED'
            assert row['admission']['contract_hash'] == contract.authority_hash()
        record = _attempt_record(entry, row)
        assert json.loads((final / record_name).read_text()) == record
        records.append(record)
        rows.append(row)
    assert {p.name for p in final.iterdir()} == expected_files
    assert _smoke_ok(rows[0])
    summary = json.loads((final / 'attempts-summary.json').read_text())
    assert summary == {'rows': records, 'attempts': 17}
    return {'cumulative_attempts': 17, 'prior_failed_smokes': 2,
            'evaluation_cases': len(cases), 'case_ids': [x['case_id'] for x in cases],
            'http_200': sum(x['http_status'] == 200 for x in rows),
            'http_503': sum(x['http_status'] == 503 for x in rows),
            'release_authority': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', required=True, type=Path)
    parser.add_argument('--v2', required=True, type=Path)
    parser.add_argument('--v3', required=True, type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(audit(args.original, args.v2, args.v3), sort_keys=True))


if __name__ == '__main__':
    main()
