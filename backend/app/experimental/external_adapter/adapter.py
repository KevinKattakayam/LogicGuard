"""Versioned, allowlisted adapter for a disposable local refund REST target."""
import asyncio
import json
import re
from threading import Event
from time import perf_counter
from typing import Literal
import httpx
from pydantic import Field, model_validator, ValidationError
from backend.app.contracts.models import (StrictModel, TransitionContract, TypedOperation,
    Observation, WorkflowState, PolicyProvenance, Status)

OPERATION_PATHS = {
    kind:f'/v1/operations/{kind.lower()}' for kind in
    ('CREATE','APPROVE','REJECT','DISBURSE','RETRY','ACTIVATE','OBSERVE')
}
MAX_RESPONSE_BYTES = 65536
MAX_REQUEST_BYTES = 16384

class AdapterConfig(StrictModel):
    schema_version: Literal[1] = 1
    adapter_id: Literal['INDEPENDENT_REFUND_REST_V1'] = 'INDEPENDENT_REFUND_REST_V1'
    mode: Literal['IN_PROCESS','LOOPBACK_HTTP'] = 'IN_PROCESS'
    base_url: str | None = None
    target_version: Literal['independent-memory-rest-v1'] = 'independent-memory-rest-v1'
    target_build_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    contract_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    operation_paths: tuple[tuple[str,str],...] = tuple(OPERATION_PATHS.items())
    timeout_seconds: float = Field(default=2.0,gt=0,le=2.0)

    @model_validator(mode='after')
    def restricted_mapping(self):
        if dict(self.operation_paths) != OPERATION_PATHS or len(self.operation_paths) != len(OPERATION_PATHS):
            raise ValueError('operation mapping must equal the reviewed allowlist')
        if self.mode == 'IN_PROCESS' and self.base_url is not None:
            raise ValueError('in-process mode has no URL')
        if self.mode == 'LOOPBACK_HTTP':
            matched = re.fullmatch(r'http://127\.0\.0\.1:(\d{4,5})',self.base_url or '')
            if not matched or not 1024 <= int(matched.group(1)) <= 65535:
                raise ValueError('only an explicit unprivileged 127.0.0.1 port is supported')
        return self


class TargetRefund(StrictModel):
    id: str
    owner: str
    minor: int
    state: str
    created_under: str
    approved_under: str | None
    paid_under: str | None

class TargetSettlement(StrictModel):
    refund: str
    owner: str
    minor: int

class TargetTrace(StrictModel):
    created_under: str | None
    approved_under: str | None
    paid_under: str | None
    retry_under: str | None
    activation: str | None
    id: str
    account: str
    refund: str

class TargetSnapshot(StrictModel):
    policy: str
    refunds: tuple[TargetRefund,...] = Field(max_length=100)
    settlements: tuple[TargetSettlement,...] = Field(max_length=100)

class TargetResponse(TargetSnapshot):
    id: str
    ok: bool
    outcome: str
    policy_trace: TargetTrace | None

class AdapterFailure(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


class InProcessClient:
    """ASGI transport fixture; never opens a socket or proves network integration."""
    def __init__(self, app):
        self.app = app
        self.requests = 0
        self.seconds = 0.0

    def request(self, method, path, *, json=None, timeout=2.0, follow_redirects=False):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                         base_url='http://testserver',
                                         follow_redirects=False) as client:
                return await asyncio.wait_for(client.request(method,path,json=json,timeout=timeout),timeout)
        start = perf_counter()
        try:return asyncio.run(send())
        finally:
            self.requests += 1
            self.seconds += perf_counter()-start


def normalize(snapshot: TargetSnapshot, operation: TypedOperation | None = None) -> Observation | tuple:
    """Strict normalization; no defaults for missing target business fields."""
    try:
        records = tuple(WorkflowState(refund_id=r.id,account_id=r.owner,amount_minor=r.minor,
            status=Status(r.state),creation_policy=r.created_under,approval_policy=r.approved_under,
            payout_policy=r.paid_under) for r in snapshot.refunds)
        ledger = tuple((x.refund,x.owner,x.minor) for x in snapshot.settlements)
        if len({r.refund_id for r in records}) != len(records):
            raise ValueError('duplicate refund records')
        if operation is None:return snapshot.policy,records,ledger
        trace = snapshot.policy_trace
        provenance = None if trace is None else PolicyProvenance(
            creation_policy=trace.created_under,approval_policy=trace.approved_under,
            payout_policy=trace.paid_under,retry_policy=trace.retry_under,
            activation_id=trace.activation,operation_id=trace.id,
            account_id=trace.account,refund_id=trace.refund)
        if trace is not None and (trace.id,trace.account,trace.refund) != (
            operation.operation_id,operation.account_id,operation.refund_id):
            raise ValueError('provenance identity mismatch')
        return Observation(operation_id=snapshot.id,accepted=snapshot.ok,reason=snapshot.outcome,
            active_policy=snapshot.policy,records=records,ledger=ledger,provenance=provenance)
    except (ValidationError,ValueError) as exc:
        raise AdapterFailure('INVALID_TARGET_RESPONSE',type(exc).__name__) from exc


class LocalRestAdapter:
    """Transport is explicit; an injected ASGI client does not establish socket HTTP."""
    def __init__(self, contract: TransitionContract, config: AdapterConfig, client, *, cancel: Event | None = None):
        if config.contract_hash != contract.authority_hash():
            raise AdapterFailure('MAPPING_FAILURE','contract identity differs')
        if config.mode == 'LOOPBACK_HTTP' and str(client.base_url).rstrip('/') != config.base_url:
            raise AdapterFailure('MAPPING_FAILURE','transport destination differs')
        self.contract,self.config,self.client,self.cancel = contract,config,client,cancel or Event()

    def _request(self, method, path, body=None):
        if self.cancel.is_set():raise AdapterFailure('INCOMPLETE_CANCELLED','cancel requested')
        if path not in (*OPERATION_PATHS.values(),'/v1/test/reset','/v1/state'):
            raise AdapterFailure('MAPPING_FAILURE','path outside allowlist')
        if method != ('GET' if path == '/v1/state' else 'POST'):
            raise AdapterFailure('MAPPING_FAILURE','method outside allowlist')
        if body is not None and len(json.dumps(body,ensure_ascii=False).encode()) > MAX_REQUEST_BYTES:
            raise AdapterFailure('MAPPING_FAILURE','request exceeds 16 KiB')
        try:
            response = self.client.request(method,path,json=body,timeout=self.config.timeout_seconds,
                                           follow_redirects=False)
        except Exception as exc:
            name = type(exc).__name__
            raise AdapterFailure('TRANSPORT_FAILURE',name) from exc
        if self.cancel.is_set():raise AdapterFailure('INCOMPLETE_CANCELLED','outcome after cancellation unresolved')
        if 300 <= response.status_code < 400:
            raise AdapterFailure('TRANSPORT_FAILURE','redirect refused')
        if response.status_code >= 400:
            raise AdapterFailure('TRANSPORT_FAILURE',f'HTTP {response.status_code}')
        if len(response.content) > MAX_RESPONSE_BYTES:
            raise AdapterFailure('INVALID_TARGET_RESPONSE','response exceeds 64 KiB')
        return response.content

    def reset(self):
        raw = self._request('POST','/v1/test/reset',{'fixture_id':self.contract.fixture_id})
        try:
            data = json.loads(raw)
            if set(data) != {'fixture_id','target_version'} or \
               data['fixture_id'] != self.contract.fixture_id or \
               data['target_version'] != self.config.target_version:
                raise ValueError('reset identity mismatch')
        except (ValueError,TypeError) as exc:
            raise AdapterFailure('RESET_FAILURE','invalid reset acknowledgement') from exc
        if self.final_state() != (self.contract.old_policy.version,(),()):
            raise AdapterFailure('RESET_FAILURE','reset did not restore the declared empty fixture')

    def apply(self, operation: TypedOperation) -> Observation:
        path = dict(self.config.operation_paths).get(operation.kind)
        if path is None:raise AdapterFailure('UNSUPPORTED_OPERATION','operation absent from mapping')
        body = {'id':operation.operation_id,'refund':operation.refund_id,
                'account':operation.account_id,'minor':operation.amount_minor,'role':operation.actor_role}
        raw = self._request('POST',path,body)
        try:response = TargetResponse.model_validate_json(raw)
        except ValidationError as exc:
            raise AdapterFailure('INVALID_TARGET_RESPONSE','target schema invalid') from exc
        if response.id != operation.operation_id or response.policy not in (
            self.contract.old_policy.version,self.contract.new_policy.version):
            raise AdapterFailure('INVALID_TARGET_RESPONSE','operation or policy identity mismatch')
        if operation.kind not in ('ACTIVATE','OBSERVE') and response.policy_trace is None and \
           any(r.id == operation.refund_id for r in response.refunds):
            raise AdapterFailure('UNSUPPORTED_OBSERVATION','operation provenance missing')
        return normalize(response,operation)

    def final_state(self):
        raw = self._request('GET','/v1/state')
        try:response = TargetSnapshot.model_validate_json(raw)
        except ValidationError as exc:
            raise AdapterFailure('UNSUPPORTED_OBSERVATION','final state schema invalid') from exc
        if response.policy not in (self.contract.old_policy.version,self.contract.new_policy.version):
            raise AdapterFailure('UNSUPPORTED_OBSERVATION','unknown final policy')
        return normalize(response)
