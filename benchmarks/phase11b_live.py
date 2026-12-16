"""Bounded, explicitly authorized Phase 11B live evaluation; never a release gate."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import build_opener

from pydantic import ValidationError

from backend.app.contracts.models import TransitionContract
from backend.app.intent.provider import APIProvider, ProviderError, _NoRedirect
from backend.app.experimental.obligation_discovery.admission import admit_batch
from backend.app.experimental.obligation_discovery.models import ObligationProposal
from benchmarks.phase11a_evaluate import request_for


DATASET_HASH = 'eac3a43e404d27ab8436faae4e3e34981ed8d6ad96d40fbabd2a0402331a6ac8'
PROTOCOL_HASH = '845c15b39a35a18df7528842f3a60dd9c3f5b42b2d2f5cce01013250c1e227c2'
AMENDMENT_V2_HASH = 'da31a8a961e24778f5a165e67b916b66b690650287478b1b3c25347143546ce7'  # publication-copy identity; original hash in provenance
AMENDMENT_V3_HASH = '62c24a7c4da19ad6afd233686431f3c42dd2aa534fdd6509c9fe10aa30bfe67c'  # publication-copy identity; original hash in provenance
PRIOR_SMOKE_HASH = '62737ebda46c7240b01a74c5e696b6140f64309a83b66d72a8874b3de88efe5a'
SECOND_SMOKE_HASH = '69f97e9598fb7a6c8723e2545a57a7a5ea5de923fafab7fb770ce918bd46bf9c'
ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
MODEL = 'gemini-4-hydrogen'
MAX_ATTEMPTS = 15
AMENDED_CUMULATIVE_ATTEMPTS = 16
V3_CUMULATIVE_ATTEMPTS = 17


def load_inputs():
    path = Path('benchmarks/PHASE11A_DATASET.json')
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATASET_HASH:
        raise ValueError('frozen dataset hash mismatch')
    data = json.loads(path.read_text())
    if len(data['cases']) != 14 or [x['partition'] for x in data['cases']].count('development') != 6:
        raise ValueError('frozen population mismatch')
    contract = TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    return data['cases'], contract


def _write_once(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write('\n')


def _redact(body, key):
    text = body.decode('utf-8', errors='replace') if isinstance(body, bytes) else str(body)
    return text.replace(key, '[REDACTED]') if key else text


def _sanitize(value, key):
    """Remove an echoed credential from every persisted response field."""
    if isinstance(value, str):
        return value.replace(key, '[REDACTED]') if key else value
    if isinstance(value, list):
        return [_sanitize(item, key) for item in value]
    if isinstance(value, dict):
        return {_sanitize(name, key): _sanitize(item, key) for name, item in value.items()}
    return value


def _basic_validation(raw, request):
    items = raw.get('proposals') if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        try:
            proposal = ObligationProposal.model_validate_json(json.dumps(item))
            structural = True
            try:
                for span in proposal.evidence:
                    request.verify_span(span)
                grounded = True
            except ValueError:
                grounded = False
        except (ValidationError, ValueError, TypeError):
            structural = grounded = False
        result.append({'structural': structural, 'grounded': grounded})
    return result


def evaluate_one(entry, contract, *, key, transport=None, amended=False):
    """One attempted generation; transport injection is only for local regressions."""
    # Dataset case names encode rubric concepts. Keep them out of transmitted IDs.
    opaque_id = 'input-' + hashlib.sha256(entry['source_text'].encode()).hexdigest()[:16]
    request = request_for(contract, dict(entry, case_id=opaque_id))
    capture = {'http_status': None, 'response_body': None}
    response_limit = 32768 if amended else 20000

    def bounded_transport(req, timeout):
        try:
            if transport is None:
                with build_opener(_NoRedirect).open(req, timeout=timeout) as response:
                    capture['http_status'] = response.status
                    body = response.read(response_limit + 1)
            else:
                status, body = transport(req, timeout)
                capture['http_status'] = status
            capture['response_body'] = _redact(body[:response_limit + 1], key)
            return body
        except HTTPError as exc:
            capture['http_status'] = exc.code
            capture['response_body'] = _redact(exc.read(response_limit + 1), key)
            raise

    provider = APIProvider(url=ENDPOINT, model=MODEL, key=key,
                           timeout=90.0 if amended else 30.0, retries=0,
                           transport=bounded_transport,
                           experimental_obligation_profile=amended)
    start = time.perf_counter()
    row = {'case_id': entry['case_id'], 'partition': entry['partition'],
           'source_sha256': hashlib.sha256(entry['source_text'].encode()).hexdigest(),
           'requested_model': MODEL, 'provider_id': provider.provider_id,
           'attempts': 1, 'http_status': None, 'returned_model': None,
           'usage': None, 'raw_response_body': None, 'raw_proposals': None,
           'basic_validation': [], 'admission': None, 'error_code': None}
    try:
        raw = provider.propose_obligations(request, contract)
        row['raw_proposals'] = raw
        row['basic_validation'] = _basic_validation(raw, request)
        report = admit_batch(request, contract, raw, provider_id=provider.provider_id,
                             mode='LIVE_AUTHORIZED')
        row['admission'] = report.model_dump(mode='json')
    except ProviderError as exc:
        row['error_code'] = exc.code
    except (ValueError, ValidationError) as exc:
        row['error_code'] = 'LOCAL_ADMISSION_ERROR:' + type(exc).__name__
    finally:
        row['latency_seconds'] = time.perf_counter() - start
        row['http_status'] = capture['http_status']
        row['raw_response_body'] = capture['response_body']
        row['usage'] = provider.last_usage
        if capture['response_body']:
            try:
                envelope = json.loads(capture['response_body'])
                if isinstance(envelope, dict):
                    row['returned_model'] = envelope.get('model')
                    row['finish_reason'] = ((envelope.get('choices') or [{}])[0] or {}).get('finish_reason')
            except (ValueError, TypeError, AttributeError, IndexError):
                pass
    return row


def _smoke_ok(row):
    raw = row.get('raw_proposals')
    report = row.get('admission')
    return (row.get('http_status') == 200 and row.get('error_code') is None and
            row.get('returned_model') in (None, MODEL) and
            isinstance(raw, dict) and isinstance(raw.get('proposals'), list) and
            isinstance(report, dict) and not report.get('signed_release_authority', True) and
            all(item.get('structural') for item in row.get('basic_validation', [])) and
            all(item.get('status') != 'REJECTED_STRUCTURE' for item in report.get('decisions', [])))


def _attempt_record(entry, row):
    return {'case_id': entry['case_id'], 'partition': entry['partition'],
            'http_status': row['http_status'], 'error_code': row['error_code'],
            'latency_seconds': row['latency_seconds']}


def _verify_prior_attempt(directory):
    """Bind the amendment to the one immutable failed smoke, without reinterpreting it."""
    if directory is None or not directory.is_dir():
        raise ValueError('prior smoke directory missing')
    manifest = json.loads((directory / 'manifest.json').read_text())
    if (manifest.get('dataset_sha256') != DATASET_HASH or
        manifest.get('protocol_sha256') != PROTOCOL_HASH or
        manifest.get('model') != MODEL or manifest.get('endpoint') != ENDPOINT or
        manifest.get('maximum_attempts') != MAX_ATTEMPTS or
        manifest.get('release_authority') is not False):
        raise ValueError('prior smoke manifest mismatch')
    intents = sorted(directory.glob('*-attempt-intent.json'))
    if len(intents) != 1 or intents[0].name != '00-attempt-intent.json':
        raise ValueError('prior attempt count differs from one')
    intent = json.loads(intents[0].read_text())
    if (intent.get('attempt_number') != 1 or
        intent.get('case_id') != 'smoke_ownership_payment' or
        intent.get('requested_model') != MODEL or intent.get('endpoint') != ENDPOINT):
        raise ValueError('prior attempt intent mismatch')
    path = directory / '00-smoke_ownership_payment.json'
    if hashlib.sha256(path.read_bytes()).hexdigest() != PRIOR_SMOKE_HASH:
        raise ValueError('prior smoke artifact hash mismatch')
    row = json.loads(path.read_text())
    if (row.get('case_id') != 'smoke_ownership_payment' or
        row.get('http_status') != 200 or row.get('finish_reason') != 'length' or
        row.get('error_code') != 'MALFORMED_RESPONSE' or _smoke_ok(row)):
        raise ValueError('prior smoke outcome mismatch')
    if (directory / 'attempts-summary.json').exists() or any(
        item.name[:2].isdigit() and int(item.name[:2]) > 0 for item in directory.iterdir()):
        raise ValueError('prior directory contains additional attempts')
    return _attempt_record({'case_id': 'smoke_ownership_payment', 'partition': 'prior_failed_smoke'}, row)


def _amendment_claim_path(directory):
    return directory.parent / 'phase11b-amendment-v2-claim.json'


def _amendment_claim(output_dir):
    return {'amendment_v2_sha256': AMENDMENT_V2_HASH,
            'prior_smoke_sha256': PRIOR_SMOKE_HASH,
            'output_dir': str(output_dir.resolve())}


def _verify_second_attempt(directory, original_directory):
    """Check the immutable V2 failed smoke and its persistent claim; no reinterpretation."""
    if directory is None or not directory.is_dir() or directory.parent.resolve() != original_directory.parent.resolve():
        raise ValueError('V2 smoke directory missing or outside the original run parent')
    claim=json.loads(_amendment_claim_path(original_directory).read_text())
    if claim != _amendment_claim(directory):
        raise ValueError('V2 claim does not bind this smoke directory')
    manifest=json.loads((directory / 'manifest.json').read_text())
    if (manifest.get('dataset_sha256') != DATASET_HASH or
        manifest.get('protocol_sha256') != PROTOCOL_HASH or
        manifest.get('amendment_v2_sha256') != AMENDMENT_V2_HASH or
        manifest.get('prior_smoke_sha256') != PRIOR_SMOKE_HASH or
        manifest.get('prior_attempts') != 1 or
        manifest.get('maximum_attempts') != AMENDED_CUMULATIVE_ATTEMPTS or
        manifest.get('model') != MODEL or manifest.get('endpoint') != ENDPOINT or
        manifest.get('release_authority') is not False):
        raise ValueError('V2 manifest identity mismatch')
    intents=sorted(directory.glob('*-attempt-intent.json'))
    if len(intents) != 1 or intents[0].name != '00-attempt-intent.json':
        raise ValueError('V2 attempt count differs from one')
    intent=json.loads(intents[0].read_text())
    if (intent.get('attempt_number') != 2 or intent.get('case_id') != 'smoke_ownership_payment' or
        intent.get('requested_model') != MODEL or intent.get('endpoint') != ENDPOINT):
        raise ValueError('V2 attempt intent mismatch')
    path=directory / '00-smoke_ownership_payment.json'
    if hashlib.sha256(path.read_bytes()).hexdigest() != SECOND_SMOKE_HASH:
        raise ValueError('V2 smoke artifact hash mismatch')
    row=json.loads(path.read_text())
    if (row.get('case_id') != 'smoke_ownership_payment' or row.get('http_status') != 200 or
        row.get('finish_reason') != 'stop' or row.get('error_code') is not None or
        len((row.get('raw_proposals') or {}).get('proposals',[])) != 1 or
        [x.get('status') for x in (row.get('admission') or {}).get('decisions',[])] != ['REJECTED_STRUCTURE'] or
        _smoke_ok(row)):
        raise ValueError('V2 smoke outcome mismatch')
    if (directory / 'attempts-summary.json').exists() or any(
        item.name[:2].isdigit() and int(item.name[:2]) > 0 for item in directory.iterdir()):
        raise ValueError('V2 directory contains additional attempts')
    return _attempt_record({'case_id':'smoke_ownership_payment','partition':'prior_failed_smoke_v2'},row)


def _v3_claim_path(directory):
    return directory.parent / 'phase11b-amendment-v3-claim.json'


def _v3_claim(output_dir):
    return {'amendment_v3_sha256':AMENDMENT_V3_HASH,'amendment_v2_sha256':AMENDMENT_V2_HASH,
            'prior_smoke_sha256':PRIOR_SMOKE_HASH,'second_smoke_sha256':SECOND_SMOKE_HASH,
            'output_dir':str(output_dir.resolve())}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Experimental live study; no release authority')
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--owner-approved', action='store_true')
    parser.add_argument('--free-tier-confirmed', action='store_true')
    amendment = parser.add_mutually_exclusive_group()
    amendment.add_argument('--amendment-v2', action='store_true',
                           help='use the bounded amended Gemini obligation profile')
    amendment.add_argument('--amendment-v3', action='store_true',
                           help='use the schema-guided Gemini obligation profile')
    parser.add_argument('--amendment-v2-authorized', action='store_true',
                        help='acknowledge separate owner authorization for 16 cumulative attempts')
    parser.add_argument('--amendment-v3-authorized', action='store_true',
                        help='acknowledge separate owner authorization for 17 cumulative attempts')
    parser.add_argument('--previous-run-dir', type=Path,
                        help='read-only location of the one original failed smoke attempt')
    parser.add_argument('--previous-amended-run-dir', type=Path,
                        help='read-only location of the V2 rejected smoke attempt')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--preflight', action='store_true', help='offline protocol check; no credential read')
    mode.add_argument('--smoke-only', action='store_true', help='make only the single smoke attempt')
    mode.add_argument('--continue-evaluation', action='store_true',
                      help='use a successful smoke artifact, then attempt each frozen case once')
    args = parser.parse_args(argv)
    cases, contract = load_inputs()
    protocol_path = Path('docs/PHASE11B_LIVE_PROTOCOL.md')
    protocol_hash = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    if protocol_hash != PROTOCOL_HASH:
        parser.error('frozen protocol hash mismatch')
    amended=args.amendment_v2 or args.amendment_v3
    prior_records=[]
    if amended:
        if hashlib.sha256(Path('docs/PHASE11B_LIVE_AMENDMENT_V2.md').read_bytes()).hexdigest() != AMENDMENT_V2_HASH:
            parser.error('amendment V2 hash mismatch')
        try:
            prior_records.append(_verify_prior_attempt(args.previous_run_dir))
        except (ValueError, FileNotFoundError, OSError, json.JSONDecodeError) as exc:
            parser.error(f'prior attempt verification failed: {exc}')
        if args.amendment_v3:
            if hashlib.sha256(Path('docs/PHASE11B_LIVE_AMENDMENT_V3.md').read_bytes()).hexdigest() != AMENDMENT_V3_HASH:
                parser.error('amendment V3 hash mismatch')
            try:
                prior_records.append(_verify_second_attempt(args.previous_amended_run_dir,args.previous_run_dir))
            except (ValueError, FileNotFoundError, OSError, json.JSONDecodeError) as exc:
                parser.error(f'V2 attempt verification failed: {exc}')
        elif args.previous_amended_run_dir is not None or args.amendment_v3_authorized:
            parser.error('V3 arguments require --amendment-v3')
    elif (args.amendment_v2_authorized or args.amendment_v3_authorized or
          args.previous_run_dir is not None or args.previous_amended_run_dir is not None):
        parser.error('amendment arguments require the matching amendment mode')
    if args.amendment_v3 and args.amendment_v2_authorized:
        parser.error('V2 authorization flag cannot authorize V3')
    prior_count=len(prior_records)
    cumulative_ceiling=(V3_CUMULATIVE_ATTEMPTS if args.amendment_v3 else
                        AMENDED_CUMULATIVE_ATTEMPTS if args.amendment_v2 else MAX_ATTEMPTS)
    if args.preflight:
        result={'dataset_sha256': DATASET_HASH, 'protocol_sha256': protocol_hash,
                'cases': len(cases), 'maximum_attempts': MAX_ATTEMPTS,
                'requested_model': MODEL, 'endpoint': ENDPOINT}
        if args.amendment_v2:
            result.update({'amendment_v2_sha256': AMENDMENT_V2_HASH,
                           'prior_smoke_sha256': PRIOR_SMOKE_HASH,'prior_attempts': 1,
                           'maximum_cumulative_attempts': AMENDED_CUMULATIVE_ATTEMPTS,
                           'max_tokens': 8192,'reasoning_effort': 'low','timeout_seconds': 90})
        if args.amendment_v3:
            result.update({'amendment_v2_sha256':AMENDMENT_V2_HASH,
                           'amendment_v3_sha256':AMENDMENT_V3_HASH,
                           'prior_smoke_sha256':PRIOR_SMOKE_HASH,
                           'second_smoke_sha256':SECOND_SMOKE_HASH,
                           'prior_attempts':2,'maximum_cumulative_attempts':V3_CUMULATIVE_ATTEMPTS,
                           'max_tokens':8192,'reasoning_effort':'low','timeout_seconds':90,
                           'response_format':'json_object'})
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.amendment_v2 and (not args.amendment_v2_authorized or
                              not (args.smoke_only or args.continue_evaluation)):
        parser.error('amended live run requires separate authorization and an explicit smoke/continue stage')
    if args.amendment_v3 and (not args.amendment_v3_authorized or
                              not (args.smoke_only or args.continue_evaluation)):
        parser.error('V3 live run requires separate authorization and an explicit smoke/continue stage')
    if not args.owner_approved or not args.free_tier_confirmed:
        parser.error('separate owner authorization and confirmed free-tier eligibility required')
    if os.getenv('LOGICGUARD_LLM_URL') != ENDPOINT or os.getenv('LOGICGUARD_LLM_MODEL') != MODEL:
        parser.error('configured endpoint/model must match frozen protocol')
    key = os.getenv('LOGICGUARD_LLM_API_KEY', '')
    if not key:
        parser.error('LOGICGUARD_LLM_API_KEY must be configured securely')
    if args.output_dir is None:
        parser.error('--output-dir is required')
    if amended:
        if args.output_dir.parent.resolve() != args.previous_run_dir.parent.resolve():
            parser.error('amended output must be a sibling of the prior run')
        claim_path = (_v3_claim_path(args.previous_run_dir) if args.amendment_v3
                      else _amendment_claim_path(args.previous_run_dir))
        expected_claim = (_v3_claim(args.output_dir) if args.amendment_v3
                          else _amendment_claim(args.output_dir))
        if args.continue_evaluation:
            try:
                claim = json.loads(claim_path.read_text())
            except (OSError, ValueError) as exc:
                parser.error(f'amended run claim missing or invalid: {exc}')
            if claim != expected_claim:
                parser.error('amended run claim binds a different output directory')
        elif claim_path.exists():
            parser.error('amended run already claimed; refusing another output directory')
        elif args.output_dir.exists():
            parser.error('amended output directory already exists')
    if args.continue_evaluation:
        if not args.output_dir.is_dir():
            parser.error('smoke artifact directory missing')
        manifest = json.loads((args.output_dir / 'manifest.json').read_text())
        if (manifest.get('dataset_sha256') != DATASET_HASH or
            manifest.get('protocol_sha256') != PROTOCOL_HASH or
            manifest.get('model') != MODEL or manifest.get('endpoint') != ENDPOINT or
            manifest.get('maximum_attempts') != cumulative_ceiling or
            manifest.get('release_authority') is not False):
            parser.error('smoke manifest identity mismatch')
        if args.amendment_v2 and (manifest.get('amendment_v2_sha256') != AMENDMENT_V2_HASH or
                                  manifest.get('prior_smoke_sha256') != PRIOR_SMOKE_HASH or
                                  manifest.get('prior_attempts') != 1):
            parser.error('amended smoke is not bound to the verified prior attempt')
        if args.amendment_v3 and (manifest.get('amendment_v3_sha256') != AMENDMENT_V3_HASH or
                                  manifest.get('amendment_v2_sha256') != AMENDMENT_V2_HASH or
                                  manifest.get('prior_smoke_sha256') != PRIOR_SMOKE_HASH or
                                  manifest.get('second_smoke_sha256') != SECOND_SMOKE_HASH or
                                  manifest.get('prior_attempts') != 2):
            parser.error('V3 smoke is not bound to both verified prior attempts')
        if not (args.output_dir / '00-attempt-intent.json').is_file():
            parser.error('smoke attempt intent missing')
        intent=json.loads((args.output_dir / '00-attempt-intent.json').read_text())
        if intent.get('attempt_number') != prior_count+1:
            parser.error('smoke cumulative attempt number mismatch')
        smoke_row = json.loads((args.output_dir / '00-smoke_ownership_payment.json').read_text())
        if not _smoke_ok(smoke_row):
            parser.error('smoke did not succeed')
        if (args.output_dir / 'attempts-summary.json').exists() or any(
            path.name[:2].isdigit() and int(path.name[:2]) > 0
            for path in args.output_dir.iterdir()):
            parser.error('an evaluation attempt already exists; refusing duplicate execution')
    else:
        if amended:
            _write_once(claim_path, expected_claim)
        args.output_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
        manifest={
            'study': 'PHASE11B_GENUINE_LIVE_ATTEMPTS', 'dataset_sha256': DATASET_HASH,
            'protocol_sha256': protocol_hash, 'model': MODEL, 'endpoint': ENDPOINT,
            'maximum_attempts': cumulative_ceiling,
            'spending_limit': 'zero; owner confirmed free-tier eligibility',
            'release_authority': False}
        if args.amendment_v2:
            manifest.update({'study':'PHASE11B_AMENDED_V2_EXPLORATORY',
                             'amendment_v2_sha256': AMENDMENT_V2_HASH,
                             'prior_smoke_sha256': PRIOR_SMOKE_HASH,'prior_attempts':1})
        if args.amendment_v3:
            manifest.update({'study':'PHASE11B_AMENDED_V3_EXPLORATORY',
                             'amendment_v2_sha256':AMENDMENT_V2_HASH,
                             'amendment_v3_sha256':AMENDMENT_V3_HASH,
                             'prior_smoke_sha256':PRIOR_SMOKE_HASH,
                             'second_smoke_sha256':SECOND_SMOKE_HASH,'prior_attempts':2})
        _write_once(args.output_dir / 'manifest.json', manifest)
    smoke = dict(cases[0], case_id='smoke_ownership_payment', partition='smoke')
    rows = list(prior_records)
    if args.continue_evaluation:
        rows.append(_attempt_record(smoke, smoke_row))
        planned = list(enumerate(cases, start=1))
    else:
        planned = list(enumerate([smoke] + ([] if args.smoke_only else cases)))
    for index, entry in planned:
        cumulative_number=prior_count+index+1
        if cumulative_number > cumulative_ceiling:
            raise RuntimeError('generation attempt bound exceeded')
        if index:
            time.sleep(15)
        _write_once(args.output_dir / f'{index:02d}-attempt-intent.json', {
            'case_id': entry['case_id'], 'attempt_number': cumulative_number,
            'requested_model': MODEL, 'endpoint': ENDPOINT})
        row = _sanitize(evaluate_one(entry, contract, key=key, amended=True) if amended
                        else evaluate_one(entry, contract, key=key), key)
        _write_once(args.output_dir / f'{index:02d}-{entry["case_id"]}.json', row)
        rows.append(_attempt_record(entry, row))
        _write_once(args.output_dir / f'{index:02d}-attempt-record.json', rows[-1])
        if index == 0 and not _smoke_ok(row):
            print('smoke failed; one attempt recorded; no evaluation cases attempted')
            return 2
    if args.smoke_only:
        print(json.dumps({'smoke': 'PASS', 'attempts': len(rows),
                          'artifact_dir': str(args.output_dir)}, sort_keys=True))
        return 0
    _write_once(args.output_dir / 'attempts-summary.json', {'rows': rows, 'attempts': len(rows)})
    print(json.dumps({'attempts': len(rows), 'artifact_dir': str(args.output_dir)}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
