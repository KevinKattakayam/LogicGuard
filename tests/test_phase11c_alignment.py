"""Manually assigned, frozen source-to-proposal alignment examples."""
import json
from pathlib import Path

from backend.app.experimental.obligation_discovery.alignment import align_proposal, parse_source
from backend.app.experimental.obligation_discovery.admission import admit_batch
from backend.app.experimental.obligation_discovery.models import ObligationProposal
from tests.test_phase11a import approved, request
from benchmarks.phase11a_dataset_builder import proposal


DATA = json.loads(Path('benchmarks/PHASE11C_ALIGNMENT_DATASET.json').read_text())


def test_frozen_development_alignment():
    for case in DATA['cases']:
        if case['partition'] != 'development':
            continue
        req = request(case['case_id'], case['source_text'], approved())
        proposed = ObligationProposal.model_validate_json(json.dumps(case['proposal']))
        result = align_proposal(req, approved(), proposed)
        assert result.code == case['expected_alignment'], case['case_id']


def test_retained_live_transfer_false_admission_replayed_without_private_artifact():
    source = 'Transfer funds between accounts after refund approval.'
    req = request('live-transfer', source)
    raw = proposal('live-transfer', source, 'CROSS_ACCOUNT_DISBURSE')
    raw['claimed_gap'] = 'Disbursement across accounts after refund approval.'
    old = admit_batch(req, approved(), {'proposals':[raw]}).decisions[0]
    assert old.status == 'REVIEW_REQUIRED_UNCOVERED_SUBCASE'
    assert old.reference_executions == 5
    aligned = align_proposal(req, approved(), ObligationProposal.model_validate_json(json.dumps(raw)))
    assert aligned.code == 'MISMATCH_OPERATION'
    assert aligned.frame.operation == 'TRANSFER_VALUE'
    assert aligned.frame.target == 'ACCOUNT_BALANCE'
    assert not aligned.signed_release_authority


def test_supported_refund_payment_not_confused_with_value_transfer():
    source = 'An account cannot settle a refund owned by a different account.'
    req = request('valid-owner', source)
    raw = proposal('valid-owner', source, 'CROSS_ACCOUNT_DISBURSE')
    aligned = align_proposal(req, approved(), ObligationProposal.model_validate_json(json.dumps(raw)))
    assert aligned.code == 'ALIGNED'
    assert aligned.frame.operation == 'DISBURSE'
    assert aligned.frame.ownership == 'CROSS'


def test_unknown_source_abstains_and_declared_case_does_not_define_source_meaning():
    source = 'Balance transfer reconciliation shall be deferred.'
    req = request('unknown', source)
    raw = proposal('unknown', source, 'CROSS_ACCOUNT_DISBURSE', claim='APPROVED_INFERENCE')
    aligned = align_proposal(req, approved(), ObligationProposal.model_validate_json(json.dumps(raw)))
    assert aligned.code == 'UNRESOLVED_AMBIGUOUS'
    assert parse_source(source).operation is None


def test_prohibited_duplicate_payout_cannot_align_to_allow_duplicate_invariant():
    source = 'A paid refund retry must not cause a second payout.'
    req = request('duplicate-contradiction', source)
    raw = proposal('duplicate-contradiction', source, 'ALLOW_DUPLICATE_PAYOUT')
    aligned = align_proposal(req, approved(), ObligationProposal.model_validate_json(json.dumps(raw)))
    assert aligned.code == 'MISMATCH_EFFECT'
