"""Offline regressions for the live-study boundary; no provider request."""
import json
import hashlib
from pathlib import Path
import pytest

from backend.app.intent.provider import APIProvider
from backend.app.experimental.obligation_discovery.models import ObligationProposal, ObligationProposalBatch
from backend.app.experimental.obligation_discovery.admission import admit_batch
from benchmarks.phase11a_dataset_builder import proposal
from benchmarks.phase11a_evaluate import request_for
from benchmarks.phase11b_live import (DATASET_HASH, ENDPOINT, MODEL, PROTOCOL_HASH,
                                     AMENDMENT_V2_HASH, AMENDMENT_V3_HASH, _basic_validation,
                                     evaluate_one, load_inputs, main)


def test_frozen_population_and_offline_preflight(capsys):
    cases, _ = load_inputs()
    assert len(cases) == 14
    assert sum(x['partition'] == 'development' for x in cases) == 6
    assert main(['--preflight']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['dataset_sha256'] == DATASET_HASH
    assert report['protocol_sha256'] == PROTOCOL_HASH
    assert report['maximum_attempts'] == 15
    assert report['endpoint'] == ENDPOINT and report['requested_model'] == MODEL


def test_transport_payload_and_admission_are_separate():
    cases, contract = load_inputs()
    calls = []
    def transport(req, timeout):
        calls.append((req, timeout))
        body = json.loads(req.data)
        assert body['model'] == MODEL
        assert body['response_format'] == {'type': 'json_object'}
        assert body['max_tokens'] == 1600 and body['temperature'] == 0
        assert 'tools' not in body
        user = json.loads(body['messages'][1]['content'])
        assert 'scripted_response' not in user and 'expected_statuses' not in user
        assert 'source_text' not in user and 'rubric' not in user
        assert len(user['untrusted_sources']) == 1
        assert user['untrusted_sources'][0]['source_id'].startswith('source-input-')
        assert 'ownership_payment' not in req.data.decode()
        return 200, json.dumps({'model': MODEL, 'usage': {'total_tokens': 7},
                                'choices': [{'finish_reason': 'stop', 'message': {
                                    'content': json.dumps({'proposals': []})}}]}).encode()
    row = evaluate_one(cases[0], contract, key='test-secret', transport=transport)
    assert len(calls) == 1 and calls[0][1] == 30.0
    assert row['error_code'] is None and row['admission']['signed_release_authority'] is False
    assert row['returned_model'] == MODEL and row['usage']['total_tokens'] == 7
    assert row['raw_proposals'] == {'proposals': []}


def test_malformed_response_is_retained_without_retry_or_credential_leak():
    cases, contract = load_inputs()
    calls = []
    def transport(req, timeout):
        calls.append(1)
        return 200, b'{"key":"test-secret","choices":[]}'
    row = evaluate_one(cases[0], contract, key='test-secret', transport=transport)
    assert len(calls) == 1 and row['error_code'] == 'MALFORMED_RESPONSE'
    assert 'test-secret' not in row['raw_response_body']
    assert '[REDACTED]' in row['raw_response_body']
    assert row['raw_proposals'] is None and row['admission'] is None


def test_length_terminated_envelope_without_content_preserves_usage_and_abstains():
    cases, contract = load_inputs()
    fixture = Path('tests/phase11b_length_no_content.json').read_bytes()
    row = evaluate_one(cases[0], contract, key='synthetic-unit-test-key',
                       transport=lambda req, timeout: (200, fixture))
    assert row['http_status'] == 200 and row['finish_reason'] == 'length'
    assert row['returned_model'] == MODEL
    assert row['error_code'] == 'OUTPUT_BUDGET_EXHAUSTED'
    assert row['usage'] == {'completion_tokens': 0, 'prompt_tokens': 750, 'total_tokens': 2352}
    assert row['raw_proposals'] is None and row['admission'] is None


def test_missing_content_without_length_termination_stays_malformed():
    cases, contract = load_inputs()
    envelope = {'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant'}}],
                'model': MODEL, 'usage': {'total_tokens': 3}}
    row = evaluate_one(cases[0], contract, key='synthetic-unit-test-key',
                       transport=lambda req, timeout: (200, json.dumps(envelope).encode()))
    assert row['error_code'] == 'MALFORMED_RESPONSE'
    assert row['usage'] == {'total_tokens': 3}
    assert row['admission'] is None


def test_amended_profile_is_exact_and_retains_strict_response_limits():
    cases, contract = load_inputs()
    calls = []
    envelope = {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"proposals":[]}'}}],
                'model': MODEL, 'usage': {'total_tokens': 9}, 'padding': 'x' * 21000}
    def transport(req, timeout):
        body = json.loads(req.data)
        calls.append((body, timeout))
        return 200, json.dumps(envelope).encode()
    original = evaluate_one(cases[0], contract, key='synthetic-unit-test-key', transport=transport)
    amended = evaluate_one(cases[0], contract, key='synthetic-unit-test-key',
                           transport=transport, amended=True)
    assert original['error_code'] == 'OUTPUT_TOO_LARGE'
    assert amended['error_code'] is None and amended['raw_proposals'] == {'proposals': []}
    body, timeout = calls[1]
    assert timeout == 90.0 and body['model'] == MODEL
    assert body['max_tokens'] == 8192 and body['reasoning_effort'] == 'low'
    assert body['temperature'] == 0 and body['response_format'] == {'type': 'json_object'}
    assert not {'thinking_level', 'thinking_budget', 'tools', 'tool_choice'} & set(body)
    assert 'reasoning_effort' not in calls[0][0] and calls[0][1] == 30.0
    with pytest.raises(ValueError):
        APIProvider(url=ENDPOINT, model=MODEL, key='synthetic-unit-test-key', timeout=90.0)
    with pytest.raises(ValueError):
        APIProvider(url=ENDPOINT, model='another-model', key='synthetic-unit-test-key',
                    experimental_obligation_profile=True)
    oversized = json.dumps(dict(envelope, padding='x' * 33000)).encode()
    rejected = evaluate_one(cases[0], contract, key='synthetic-unit-test-key', amended=True,
                            transport=lambda req, timeout: (200, oversized))
    assert rejected['error_code'] == 'OUTPUT_TOO_LARGE' and rejected['admission'] is None
    malformed = evaluate_one(cases[0], contract, key='synthetic-unit-test-key', amended=True,
                             transport=lambda req, timeout: (200, b'{bad'))
    assert malformed['error_code'] == 'MALFORMED_RESPONSE' and malformed['admission'] is None
    prior_body = Path('tests/phase11b_length_no_content.json').read_bytes()
    exhausted = evaluate_one(cases[0], contract, key='synthetic-unit-test-key', amended=True,
                             transport=lambda req, timeout: (200, prior_body))
    assert exhausted['error_code'] == 'OUTPUT_BUDGET_EXHAUSTED'
    assert exhausted['usage'] == {'completion_tokens': 0, 'prompt_tokens': 750, 'total_tokens': 2352}
    assert exhausted['admission'] is None


def _synthetic_prior(directory, monkeypatch):
    directory.mkdir()
    manifest = {'dataset_sha256': DATASET_HASH, 'protocol_sha256': PROTOCOL_HASH,
                'model': MODEL, 'endpoint': ENDPOINT, 'maximum_attempts': 15,
                'release_authority': False}
    intent = {'case_id': 'smoke_ownership_payment', 'attempt_number': 1,
              'requested_model': MODEL, 'endpoint': ENDPOINT}
    row = {'case_id': 'smoke_ownership_payment', 'http_status': 200,
           'finish_reason': 'length', 'error_code': 'MALFORMED_RESPONSE',
           'latency_seconds': 0.1, 'raw_proposals': None, 'admission': None}
    (directory / 'manifest.json').write_text(json.dumps(manifest))
    (directory / '00-attempt-intent.json').write_text(json.dumps(intent))
    body = json.dumps(row).encode()
    (directory / '00-smoke_ownership_payment.json').write_bytes(body)
    monkeypatch.setattr('benchmarks.phase11b_live.PRIOR_SMOKE_HASH', hashlib.sha256(body).hexdigest())
    return directory


def test_amended_cumulative_accounting_and_duplicate_guards(tmp_path, monkeypatch, capsys):
    prior = _synthetic_prior(tmp_path / 'prior', monkeypatch)
    monkeypatch.setenv('LOGICGUARD_LLM_URL', ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL', MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY', 'synthetic-unit-test-key')
    monkeypatch.setattr('benchmarks.phase11b_live.time.sleep', lambda seconds: None)
    calls = []
    def fake_evaluate(entry, contract, *, key, amended):
        assert amended
        calls.append(entry['case_id'])
        return _fake_row()
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one', fake_evaluate)
    output = tmp_path / 'amended'
    flags = ['--amendment-v2', '--previous-run-dir', str(prior), '--output-dir', str(output),
             '--owner-approved', '--free-tier-confirmed']
    assert main(flags + ['--preflight']) == 0
    assert json.loads(capsys.readouterr().out)['amendment_v2_sha256'] == AMENDMENT_V2_HASH
    with pytest.raises(SystemExit):
        main(flags + ['--smoke-only'])
    assert not output.exists() and not calls
    flags.append('--amendment-v2-authorized')
    assert main(flags + ['--smoke-only']) == 0
    manifest = json.loads((output / 'manifest.json').read_text())
    assert manifest['prior_attempts'] == 1
    assert manifest['prior_smoke_sha256'] == hashlib.sha256((prior / '00-smoke_ownership_payment.json').read_bytes()).hexdigest()
    assert manifest['amendment_v2_sha256'] == AMENDMENT_V2_HASH
    assert json.loads((output / '00-attempt-intent.json').read_text())['attempt_number'] == 2
    claim = json.loads((tmp_path / 'phase11b-amendment-v2-claim.json').read_text())
    assert claim['output_dir'] == str(output.resolve())
    with pytest.raises(SystemExit):
        main(['--amendment-v2', '--amendment-v2-authorized', '--previous-run-dir', str(prior),
              '--output-dir', str(tmp_path / 'another'), '--owner-approved',
              '--free-tier-confirmed', '--smoke-only'])
    assert len(calls) == 1
    assert main(flags + ['--continue-evaluation']) == 0
    assert len(calls) == 15
    assert json.loads((output / '14-attempt-intent.json').read_text())['attempt_number'] == 16
    assert json.loads((output / 'attempts-summary.json').read_text())['attempts'] == 16
    with pytest.raises(SystemExit):
        main(flags + ['--continue-evaluation'])
    assert len(calls) == 15


def test_amended_failure_and_ceiling_stop_before_more_requests(tmp_path, monkeypatch):
    prior = _synthetic_prior(tmp_path / 'prior', monkeypatch)
    monkeypatch.setenv('LOGICGUARD_LLM_URL', ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL', MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY', 'synthetic-unit-test-key')
    calls = []
    def failed_evaluate(entry, contract, *, key, amended):
        calls.append(entry['case_id'])
        return dict(_fake_row(), error_code='OUTPUT_BUDGET_EXHAUSTED', raw_proposals=None,
                    admission=None, finish_reason='length')
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one', failed_evaluate)
    flags = ['--amendment-v2', '--amendment-v2-authorized', '--previous-run-dir', str(prior),
             '--owner-approved', '--free-tier-confirmed']
    failed = tmp_path / 'failed'
    assert main(flags + ['--output-dir', str(failed), '--smoke-only']) == 2
    with pytest.raises(SystemExit):
        main(flags + ['--output-dir', str(failed), '--continue-evaluation'])
    assert calls == ['smoke_ownership_payment']
    monkeypatch.setattr('benchmarks.phase11b_live.AMENDED_CUMULATIVE_ATTEMPTS', 1)
    separate_parent = tmp_path / 'separate'
    separate_parent.mkdir()
    separate_prior = _synthetic_prior(separate_parent / 'prior', monkeypatch)
    separate_flags = ['--amendment-v2', '--amendment-v2-authorized',
                      '--previous-run-dir', str(separate_prior),
                      '--owner-approved', '--free-tier-confirmed']
    capped = separate_parent / 'capped'
    with pytest.raises(RuntimeError, match='bound exceeded'):
        main(separate_flags + ['--output-dir', str(capped), '--smoke-only'])
    assert calls == ['smoke_ownership_payment']


def test_no_live_run_without_explicit_flags(tmp_path, monkeypatch):
    monkeypatch.delenv('LOGICGUARD_LLM_API_KEY', raising=False)
    target = tmp_path / 'must-not-exist'
    try:
        main(['--output-dir', str(target)])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError('missing owner flags unexpectedly accepted')
    assert not target.exists()


def _fake_row():
    return {'http_status': 200, 'error_code': None, 'returned_model': MODEL,
            'raw_proposals': {'proposals': []}, 'basic_validation': [],
            'admission': {'signed_release_authority': False, 'decisions': []},
            'latency_seconds': 0.1}


def test_separate_smoke_and_continuation_never_repeat_an_attempt(tmp_path, monkeypatch):
    monkeypatch.setenv('LOGICGUARD_LLM_URL', ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL', MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY', 'synthetic-unit-test-key')
    calls = []
    def fake_evaluate(entry, contract, *, key):
        calls.append(entry['case_id'])
        return _fake_row()
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one', fake_evaluate)
    monkeypatch.setattr('benchmarks.phase11b_live.time.sleep', lambda seconds: None)
    output = tmp_path / 'live-artifacts'
    flags = ['--output-dir', str(output), '--owner-approved', '--free-tier-confirmed']
    assert main(flags + ['--smoke-only']) == 0
    assert calls == ['smoke_ownership_payment']
    assert (output / '00-attempt-intent.json').is_file()
    assert not (output / '01-attempt-intent.json').exists()
    assert main(flags + ['--continue-evaluation']) == 0
    assert len(calls) == 15
    assert len(list(output.glob('*-attempt-intent.json'))) == 15
    assert json.loads((output / 'attempts-summary.json').read_text())['attempts'] == 15
    with pytest.raises(SystemExit):
        main(flags + ['--continue-evaluation'])
    assert len(calls) == 15


def test_failed_smoke_cannot_start_cases(tmp_path, monkeypatch):
    monkeypatch.setenv('LOGICGUARD_LLM_URL', ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL', MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY', 'synthetic-unit-test-key')
    calls = []
    def fake_evaluate(entry, contract, *, key):
        calls.append(entry['case_id'])
        row = _fake_row()
        row['raw_proposals'] = {'proposals': [{'unsupported': 'shape'}]}
        row['basic_validation'] = [{'structural': False, 'grounded': False}]
        return row
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one', fake_evaluate)
    output = tmp_path / 'failed-smoke'
    flags = ['--output-dir', str(output), '--owner-approved', '--free-tier-confirmed']
    assert main(flags + ['--smoke-only']) == 2
    with pytest.raises(SystemExit):
        main(flags + ['--continue-evaluation'])
    assert calls == ['smoke_ownership_payment']


def test_second_live_smoke_proposal_remains_structurally_rejected():
    fixture = json.loads(Path('tests/phase11b_smoke2_proposal.json').read_text())
    cases, contract = load_inputs()
    opaque = 'input-' + hashlib.sha256(cases[0]['source_text'].encode()).hexdigest()[:16]
    request = request_for(contract, dict(cases[0], case_id=opaque))
    from pydantic import ValidationError
    with pytest.raises(ValidationError) as error:
        ObligationProposal.model_validate_json(json.dumps(fixture['proposals'][0]))
    assert {(tuple(item['loc']), item['type']) for item in error.value.errors()} == {
        (('evidence',), 'missing'), (('related_clauses',), 'too_short'),
        (('precondition',), 'string_too_long'), (('claim_kind',), 'literal_error'),
        (('evidence_spans',), 'extra_forbidden')}
    decision = admit_batch(request, contract, fixture, mode='LIVE_AUTHORIZED').decisions[0]
    assert decision.status == 'REJECTED_STRUCTURE' and decision.stage == 'A'


def test_basic_validation_agrees_with_authoritative_json_schema():
    cases, contract = load_inputs()
    text = cases[0]['source_text']
    request = request_for(contract, dict(cases[0], case_id='basic-validation'))
    item = proposal('basic-validation', text, 'CROSS_ACCOUNT_DISBURSE')
    item['request_id'] = request.request_id
    item['evidence'][0]['source_id'] = request.sources[0].source_id
    assert admit_batch(request, contract, {'proposals': [item]}).decisions[0].status != 'REJECTED_STRUCTURE'
    assert _basic_validation({'proposals': [item]}, request) == [
        {'structural': True, 'grounded': True}]
    opaque = 'input-' + hashlib.sha256(text.encode()).hexdigest()[:16]
    live_shaped = proposal(opaque, text, 'CROSS_ACCOUNT_DISBURSE')
    envelope = {'model': MODEL, 'choices': [{'finish_reason': 'stop', 'message': {
        'content': json.dumps({'proposals': [live_shaped]})}}]}
    row = evaluate_one(cases[0], contract, key='synthetic-unit-test-key', amended=True,
                       transport=lambda req, timeout: (200, json.dumps(envelope).encode()))
    assert row['basic_validation'] == [{'structural': True, 'grounded': True}]
    assert row['admission']['decisions'][0]['status'] == 'REVIEW_REQUIRED_UNCOVERED_SUBCASE'
    assert row['admission']['decisions'][0]['requires_human_review'] is True


def test_amended_prompt_uses_authoritative_generated_schema():
    cases, contract = load_inputs()
    observed = []
    def transport(req, timeout):
        body = json.loads(req.data)
        observed.append(body)
        return 200, json.dumps({'model': MODEL, 'choices': [{'finish_reason': 'stop',
            'message': {'content': '{"proposals":[]}'}}]}).encode()
    row = evaluate_one(cases[0], contract, key='synthetic-unit-test-key',
                       transport=transport, amended=True)
    assert row['error_code'] is None
    system = observed[0]['messages'][0]['content']
    assert json.dumps(ObligationProposalBatch.model_json_schema(), separators=(',', ':')) in system
    assert observed[0]['response_format'] == {'type': 'json_object'}
    assert len(system.encode()) <= 12000


def _synthetic_second(directory, original, monkeypatch):
    directory.mkdir()
    from benchmarks.phase11b_live import _amendment_claim
    (original.parent / 'phase11b-amendment-v2-claim.json').write_text(
        json.dumps(_amendment_claim(directory)))
    manifest={'dataset_sha256':DATASET_HASH,'protocol_sha256':PROTOCOL_HASH,
              'amendment_v2_sha256':AMENDMENT_V2_HASH,
              'prior_smoke_sha256':hashlib.sha256((original / '00-smoke_ownership_payment.json').read_bytes()).hexdigest(),
              'prior_attempts':1,'maximum_attempts':16,'model':MODEL,
              'endpoint':ENDPOINT,'release_authority':False}
    intent={'attempt_number':2,'case_id':'smoke_ownership_payment',
            'requested_model':MODEL,'endpoint':ENDPOINT}
    row={'case_id':'smoke_ownership_payment','http_status':200,'finish_reason':'stop',
         'error_code':None,'raw_proposals':json.loads(Path('tests/phase11b_smoke2_proposal.json').read_text()),
         'admission':{'decisions':[{'status':'REJECTED_STRUCTURE'}]},'latency_seconds':0.1}
    (directory / 'manifest.json').write_text(json.dumps(manifest))
    (directory / '00-attempt-intent.json').write_text(json.dumps(intent))
    body=json.dumps(row).encode()
    (directory / '00-smoke_ownership_payment.json').write_bytes(body)
    monkeypatch.setattr('benchmarks.phase11b_live.SECOND_SMOKE_HASH',hashlib.sha256(body).hexdigest())
    return directory


def test_v3_binds_two_failed_smokes_and_seventeen_attempt_ceiling(tmp_path,monkeypatch,capsys):
    original=_synthetic_prior(tmp_path / 'original',monkeypatch)
    second=_synthetic_second(tmp_path / 'second',original,monkeypatch)
    monkeypatch.setenv('LOGICGUARD_LLM_URL',ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL',MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY','synthetic-unit-test-key')
    monkeypatch.setattr('benchmarks.phase11b_live.time.sleep',lambda seconds:None)
    calls=[]
    def fake_evaluate(entry,contract,*,key,amended):
        assert amended
        calls.append(entry['case_id'])
        return _fake_row()
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one',fake_evaluate)
    output=tmp_path / 'third'
    flags=['--amendment-v3','--previous-run-dir',str(original),
           '--previous-amended-run-dir',str(second),'--output-dir',str(output),
           '--owner-approved','--free-tier-confirmed']
    assert main(flags+['--preflight'])==0
    assert json.loads(capsys.readouterr().out)['amendment_v3_sha256']==AMENDMENT_V3_HASH
    with pytest.raises(SystemExit):main(flags+['--smoke-only'])
    assert not calls and not output.exists()
    flags.append('--amendment-v3-authorized')
    assert main(flags+['--smoke-only'])==0
    assert json.loads((output / '00-attempt-intent.json').read_text())['attempt_number']==3
    with pytest.raises(SystemExit):
        main(['--amendment-v3','--amendment-v3-authorized','--previous-run-dir',str(original),
              '--previous-amended-run-dir',str(second),'--output-dir',str(tmp_path / 'another'),
              '--owner-approved','--free-tier-confirmed','--smoke-only'])
    assert len(calls)==1
    assert main(flags+['--continue-evaluation'])==0
    assert json.loads((output / '14-attempt-intent.json').read_text())['attempt_number']==17
    assert json.loads((output / 'attempts-summary.json').read_text())['attempts']==17
    with pytest.raises(SystemExit):main(flags+['--continue-evaluation'])
    assert len(calls)==15


def test_v3_failed_smoke_cannot_continue(tmp_path,monkeypatch):
    original=_synthetic_prior(tmp_path / 'original',monkeypatch)
    second=_synthetic_second(tmp_path / 'second',original,monkeypatch)
    monkeypatch.setenv('LOGICGUARD_LLM_URL',ENDPOINT)
    monkeypatch.setenv('LOGICGUARD_LLM_MODEL',MODEL)
    monkeypatch.setenv('LOGICGUARD_LLM_API_KEY','synthetic-unit-test-key')
    calls=[]
    def failed(entry,contract,*,key,amended):
        calls.append(entry['case_id'])
        return dict(_fake_row(),raw_proposals=None,admission=None,
                    error_code='MALFORMED_RESPONSE')
    monkeypatch.setattr('benchmarks.phase11b_live.evaluate_one',failed)
    output=tmp_path / 'third'
    flags=['--amendment-v3','--amendment-v3-authorized',
           '--previous-run-dir',str(original),'--previous-amended-run-dir',str(second),
           '--output-dir',str(output),'--owner-approved','--free-tier-confirmed']
    assert main(flags+['--smoke-only'])==2
    with pytest.raises(SystemExit):main(flags+['--continue-evaluation'])
    assert calls==['smoke_ownership_payment']
