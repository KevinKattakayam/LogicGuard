"""Deterministic identity for the local verification inputs actually imported."""
from hashlib import sha256
from importlib import metadata
from pathlib import Path
import json
import platform
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[3]
SOURCES = tuple(sorted(
    path.relative_to(ROOT).as_posix()
    for path in (ROOT / 'backend/app').rglob('*.py')
)) + ('pyproject.toml',)
DEPENDENCIES = ('fastapi', 'starlette', 'pydantic', 'pydantic_core', 'cryptography')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def _git(args):
    try:
        result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True,
                                text=True, timeout=2, check=False)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def build_manifest(candidate: str) -> dict:
    if candidate not in ('correct', 'stale_pending', 'retry_reset', 'stale_cap',
                         'approval_bypasses_cap', 'cross_account_cap', 'recheck_creation_policy'):
        raise ValueError('unsupported candidate')
    sources = {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}
    data = {'schema_version': 1, 'candidate_name': candidate,
            'fault_variant': None if candidate == 'correct' else candidate,
            'adapter_id': 'sqlite-local-v1', 'reference_id': 'reference-model-v1',
            'engine_id': 'ctdws-assurance-v1', 'python': platform.python_version(),
            'sqlite': sqlite3.sqlite_version,
            'dependencies': {name: metadata.version(name) for name in DEPENDENCIES},
            'source_hashes': sources, 'git_commit': _git(['rev-parse', 'HEAD']),
            'git_dirty_inputs': bool(_git(['status', '--porcelain', '--', *SOURCES]))}
    return {**data, 'content_hash': digest(data)}


def validate_manifest(manifest: dict) -> None:
    if manifest != build_manifest(manifest['candidate_name']):
        raise ValueError('execution-relevant build inputs changed')
