"""Owner-run, bounded socket check for the isolated Phase 12 synthetic target.

This is experimental evidence, never a V1 release decision. It uses only
127.0.0.1 and controlled target variants. The local sandbox may deny sockets.
"""
import json
import socket
import time
from hashlib import sha256
from multiprocessing import Process
from pathlib import Path

import httpx
import uvicorn

from backend.app.contracts.models import TransitionContract
from backend.app.experimental.external_adapter.adapter import AdapterConfig, LocalRestAdapter
from backend.app.experimental.external_adapter.runner import run_plan, replay
from backend.app.experimental.external_adapter.target import create_app
from backend.app.planner.synthesis import synthesize

HOST = '127.0.0.1'
PORT = 18765


def _serve(contract: TransitionContract, fault: str | None):
    uvicorn.run(create_app(contract, fault=fault), host=HOST, port=PORT,
                log_level='error', access_log=False)


def _available():
    with socket.socket() as probe:
        probe.bind((HOST, PORT))


def _ready(process: Process):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if not process.is_alive():
            raise RuntimeError('synthetic target exited before readiness')
        try:
            with httpx.Client(trust_env=False, timeout=0.5) as client:
                response = client.get(f'http://{HOST}:{PORT}/v1/state')
            if response.status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise TimeoutError('synthetic target readiness exceeded eight seconds')


def _execute(contract: TransitionContract, config: AdapterConfig, plan, fault: str | None):
    _available()
    process = Process(target=_serve, args=(contract, fault), daemon=True)
    process.start()
    try:
        _ready(process)
        with httpx.Client(base_url=config.base_url, timeout=config.timeout_seconds,
                          follow_redirects=False, trust_env=False) as client:
            adapter = LocalRestAdapter(contract, config, client)
            first = run_plan(contract, plan, adapter)
            repeated = replay(contract, plan, adapter, first) if fault else None
            return {'candidate': fault or 'correct', 'status': first.status,
                    'failure_code': first.failure_code,
                    'operations_attempted': first.operations_attempted,
                    'first_discrepancy_index': first.first_discrepancy_index,
                    'replay': repeated.status if repeated else 'NOT_APPLICABLE',
                    'signed_release_authority': first.signed_release_authority,
                    'adapter_hash': first.adapter_hash,
                    'target_build_sha256': first.target_build_sha256}
    finally:
        if process.is_alive():
            process.terminate()
        process.join(timeout=3)
        if process.is_alive():
            process.kill()
            process.join(timeout=2)


def main():
    root = Path(__file__).resolve().parents[1]
    contract = TransitionContract.model_validate_json(
        (root/'examples/approved_contract.json').read_text())
    config = AdapterConfig(
        mode='LOOPBACK_HTTP', base_url=f'http://{HOST}:{PORT}',
        contract_hash=contract.authority_hash(),
        target_build_sha256=sha256((root/'backend/app/experimental/external_adapter/target.py').read_bytes()).hexdigest())
    plan = next(p for p in synthesize(contract) if p.obligation_id.endswith(':pending'))
    results = [_execute(contract, config, plan, fault)
               for fault in (None, 'stale_pending')]
    assert [x['status'] for x in results] == ['MATCH', 'DISCREPANCY']
    assert results[1]['replay'] == 'CONFIRMED'
    assert all(x['signed_release_authority'] is False for x in results)
    # A stopped local target must remain an infrastructure result.
    with httpx.Client(base_url=config.base_url, timeout=0.5,
                      follow_redirects=False, trust_env=False) as client:
        unavailable = run_plan(contract, plan, LocalRestAdapter(contract, config, client))
    assert unavailable.status == 'UNRESOLVED_TRANSPORT_FAILURE'
    print(json.dumps({'scope': 'EXPERIMENTAL_LOCAL_HTTP_ONLY',
                      'contract_hash': contract.authority_hash(),
                      'witness_id': plan.trace_id, 'results': results,
                      'stopped_target_status': unavailable.status}, sort_keys=True))


if __name__ == '__main__':
    main()
