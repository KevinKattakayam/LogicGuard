"""Ed25519 evidence envelope with an independently configured trust root."""
import base64
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from hashlib import sha256
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from backend.app.assurance.bundle import load_bundle, MAX_BUNDLE_BYTES
from .manifest import canonical, digest

DOMAIN = b'logicguard.release-attestation.v1\0'
MAX_ENVELOPE_BYTES = MAX_BUNDLE_BYTES + 100_000


def key_id(public: Ed25519PublicKey) -> str:
    raw = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return sha256(raw).hexdigest()[:24]


def generate_keypair(private_path: Path, public_path: Path) -> str:
    private_path = private_path.resolve()
    public_path = public_path.resolve()
    root = Path(__file__).resolve().parents[3]
    if private_path.is_relative_to(root) or public_path.is_relative_to(root):
        raise ValueError('signing keys must be stored outside the repository')
    private = Ed25519PrivateKey.generate()
    secret = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                   serialization.NoEncryption())
    descriptor = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(secret)
    except Exception:
        private_path.unlink(missing_ok=True)
        raise
    public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,
                                                              serialization.PublicFormat.SubjectPublicKeyInfo))
    return key_id(private.public_key())


def load_private(path: Path) -> Ed25519PrivateKey:
    if path.stat().st_mode & 0o077:
        raise ValueError('private signing key permissions must be 0600')
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError('only Ed25519 signing keys are supported')
    return key


def load_public(path: Path) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError('only Ed25519 verification keys are supported')
    return key


def _validate_bundle_text(raw: str) -> dict:
    if len(raw.encode()) > MAX_BUNDLE_BYTES:
        raise ValueError('bundle size limit exceeded')
    with NamedTemporaryFile(suffix='.json') as temp:
        Path(temp.name).write_text(raw)
        return load_bundle(Path(temp.name))


def sign_completed(raw_bundle: str, manifest: dict, run_id: str, issuer: str,
                   private: Ed25519PrivateKey) -> dict:
    bundle = _validate_bundle_text(raw_bundle)
    approval = bundle.get('intent_context', {}).get('approval')
    gate = bundle.get('scoped_gate', bundle['gate'])
    if approval is None or gate['decision'] not in ('PASS', 'HOLD', 'BLOCK'):
        raise ValueError('only approved locally completed evidence can be signed')
    if manifest['candidate_name'] != bundle['candidate_id']:
        raise ValueError('candidate manifest mismatch')
    if bundle.get('candidate_manifest') is not None and bundle['candidate_manifest'] != manifest:
        raise ValueError('scoped candidate manifest mismatch')
    payload = {
        'schema_version': 1, 'algorithm': 'Ed25519', 'execution_id': run_id,
        'issuer': issuer, 'key_id': key_id(private.public_key()),
        'bundle': bundle, 'bundle_digest': digest(bundle),
        'approval_digest': digest(approval), 'candidate_manifest': manifest,
        'candidate_manifest_digest': digest({k:v for k,v in manifest.items() if k!='content_hash'}),
        'contract_hash': bundle['contract_hash'],
        'policy_hashes': [bundle['old_policy_hash'], bundle['new_policy_hash']],
        'fixture_id': bundle['fixture_id'], 'reference_id': bundle['reference_id'],
        'adapter_id': bundle['adapter_id'], 'decision': gate['decision'],
        'scope': bundle.get('scope', bundle['gate']['scope']), 'operation_budget': gate['operation_budget'],
    }
    signature = private.sign(DOMAIN + canonical(payload))
    envelope = {**payload, 'content_digest': digest(payload),
                'signature': base64.b64encode(signature).decode('ascii')}
    if len(canonical(envelope)) > MAX_ENVELOPE_BYTES:
        raise ValueError('signed envelope size limit exceeded')
    return envelope


def verify_envelope(envelope: dict, trusted_public: Ed25519PublicKey | None,
                    *, expected_contract: str | None = None,
                    expected_candidate: str | None = None,
                    expected_scope: str | None = None) -> dict:
    required = {'schema_version','algorithm','execution_id','issuer','key_id','bundle',
                'bundle_digest','approval_digest','candidate_manifest','candidate_manifest_digest',
                'contract_hash','policy_hashes','fixture_id','reference_id','adapter_id','decision',
                'scope','operation_budget','content_digest','signature'}
    if not isinstance(envelope, dict) or set(envelope) != required or envelope['schema_version'] != 1 or envelope['algorithm'] != 'Ed25519':
        raise ValueError('unsupported attestation schema or algorithm')
    if len(canonical(envelope)) > MAX_ENVELOPE_BYTES:
        raise ValueError('signed envelope size limit exceeded')
    payload = {k:v for k,v in envelope.items() if k not in ('signature','content_digest')}
    if digest(payload) != envelope['content_digest']:
        raise ValueError('attestation content digest mismatch')
    if trusted_public is None or envelope['key_id'] != key_id(trusted_public):
        raise PermissionError('signer is not independently trusted')
    try:
        signature = base64.b64decode(envelope['signature'], validate=True)
        trusted_public.verify(signature, DOMAIN + canonical(payload))
    except (ValueError, InvalidSignature) as exc:
        raise ValueError('invalid attestation signature') from exc
    bundle = _validate_bundle_text(json.dumps(envelope['bundle'], ensure_ascii=False))
    manifest = envelope['candidate_manifest']
    gate = bundle.get('scoped_gate', bundle['gate'])
    if (envelope['bundle_digest'] != digest(bundle) or
        envelope['approval_digest'] != digest(bundle['intent_context']['approval']) or
        envelope['candidate_manifest_digest'] != digest({k:v for k,v in manifest.items() if k!='content_hash'}) or
        manifest['content_hash'] != envelope['candidate_manifest_digest'] or
        manifest['candidate_name'] != bundle['candidate_id'] or
        envelope['contract_hash'] != bundle['contract_hash'] or
        envelope['policy_hashes'] != [bundle['old_policy_hash'], bundle['new_policy_hash']] or
        envelope['fixture_id'] != bundle['fixture_id'] or
        envelope['reference_id'] != bundle['reference_id'] or
        envelope['adapter_id'] != bundle['adapter_id'] or
        envelope['decision'] != gate['decision'] or
        envelope['scope'] != bundle.get('scope', bundle['gate']['scope']) or
        envelope['operation_budget'] != gate['operation_budget']):
        raise ValueError('attestation binding mismatch')
    contract_match = expected_contract is not None and expected_contract == bundle['contract_hash']
    candidate_match = expected_candidate is not None and expected_candidate == manifest['content_hash']
    from backend.app.assurance.scopes import BASE
    actual_scope = bundle.get('scope', {}).get('id', BASE)
    scope_match = expected_scope is None or actual_scope == expected_scope
    return {'schema_valid': True, 'content_valid': True, 'signature_valid': True,
            'trusted_signer': True, 'semantic_evidence_valid': True,
            'contract_match': contract_match, 'candidate_match': candidate_match, 'scope_match': scope_match,
            'stored_decision': gate['decision'],
            'trusted_release_eligible': bool(gate['decision']=='PASS' and contract_match and candidate_match and scope_match),
            'key_id': envelope['key_id'], 'candidate_manifest_digest': manifest['content_hash']}
