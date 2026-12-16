"""Bounded, reference-only comparison of two supported MCAP interpretations."""
from __future__ import annotations


def compare_interpretations(catalogue: dict, original_id: str, alternative_id: str) -> dict:
    interpretations = {item['id']: item for item in catalogue['interpretations']}
    if original_id not in interpretations or alternative_id not in interpretations:
        raise ValueError('unsupported interpretation identity')
    if original_id == alternative_id:
        raise ValueError('select two different interpretations')
    original, alternative = interpretations[original_id], interpretations[alternative_id]
    fields = sorted(key for key in original['assumptions']
                    if original['assumptions'][key] != alternative['assumptions'].get(key))
    if len(fields) != 1 or set(original['assumptions']) != set(alternative['assumptions']):
        raise ValueError('counterfactual must change exactly one supported assumption')
    rows = []
    for case in catalogue['cases']:
        left, right = case['outcomes'].get(original_id), case['outcomes'].get(alternative_id)
        classification = ('INSUFFICIENT_INFORMATION' if left is None or right is None else
                          'UNSUPPORTED' if left == 'UNSUPPORTED' or right == 'UNSUPPORTED' else
                          'NOT_APPLICABLE' if left == right == 'NOT_APPLICABLE' else
                          'INSUFFICIENT_INFORMATION' if left == 'NOT_APPLICABLE' or right == 'NOT_APPLICABLE' else
                          'STABLE' if left == right else 'INTERPRETATION_DEPENDENT')
        rows.append({'case_id': case['case_id'], 'classification': classification,
                     'original_expectation': left, 'alternative_expectation': right,
                     'reference_operations': catalogue['reference_case_inputs'][case['case_id']]})
    return {'schema_version': 1, 'kind': 'ADVISORY_REFERENCE_COUNTERFACTUAL',
            'release_authority': False, 'candidate_executed': False,
            'catalogue_identity': catalogue['catalogue_identity'],
            'domain': catalogue['domain'], 'change_id': catalogue.get('change_id'),
            'revision': catalogue.get('revision'), 'original_interpretation': original_id,
            'alternative_interpretation': alternative_id, 'changed_assumption': fields[0],
            'original_value': original['assumptions'][fields[0]],
            'alternative_value': alternative['assumptions'][fields[0]],
            'observable_fields': catalogue['observable_fields'], 'cases': rows,
            'limitation': 'Finite reference expectations only. No candidate or release decision is inferred.'}
