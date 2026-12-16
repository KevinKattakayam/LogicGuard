# Developer adoption and evidence reading

LogicGuard currently supports a local, synthetic refund-policy workflow. It is useful for reviewing a changed threshold, resolving a supported transition ambiguity, and inspecting a bounded assurance result. It is not a drop-in verifier for an arbitrary application. Backend and QA engineers can run the example; a policy owner must choose the intended interpretation; a release reviewer should inspect the exact contract, scope and evidence bindings.

## Reproducible offline start

From a clean checkout on Linux, use Python 3.12+, Node 22.12+ and npm. Follow the exact [README installation commands](../README.md#quick-start-on-linux) to create a temporary virtual environment, install backend dependencies, run `npm ci --no-bin-links`, build the UI, create a bootstrap token and local signing key, and start `scripts.run_web --demo` on `127.0.0.1:8000`. The token and private key remain outside the checkout. The startup preserves the selected SQLite database. Stop with Ctrl-C. If the host cannot bind loopback, do not expose the unauthenticated prototype publicly to work around it.

## First review

1. Sign in locally. In **Change Requests**, choose the allowlisted refund target. Enter the requirement, old/new integer-minor-unit policy values through the currency form, and a bounded verification budget. For example, reduce the approval limit from ₹10,000 to ₹4,300.
2. In **Intent Review**, inspect the authoritative typed policy diff, the reference-only boundary explorer, and the generated `CREATE → ACTIVATE → APPROVE` distinguishing experiment. A reference expectation is not an observed candidate result.
3. Select a supported interpretation and explicitly approve the exact revision. An edit creates a new revision and makes previous approval stale for that new revision. The local reviewer identity proves possession of the local session, not a real-world identity.
4. In **Verification Runs**, run the `correct` synthetic candidate. Inspect the resulting scoped PASS and required subcases. In demo mode, run `stale_pending` or `approval_bypasses_cap` as a controlled BLOCK. A missing approval or required interaction budget yields HOLD. These are distinct from the job lifecycle (`RUNNING`, `COMPLETED`, `CANCELLED`).
5. In **Findings & Diagnosis**, compare reference and candidate observations, inspect the original and reduced witness, and request fresh replay where available. A reduced witness is not claimed globally minimal. Diagnosis reports supported associations, not source-code root-cause proof.
6. In **Evidence & Reports**, inspect obligation status, linked-observation availability, the advisory gap plan, contract revision and scope. Select a record in the Assurance Trust Graph to see exact source-backed links and missing relationships. The **Release Readiness Passport** and dossier are unsigned summaries of stored records. Download the separate signed assurance envelope when available. In the Independent Evidence Inspector, supply signer, contract, build and scope expectations from a distinct trusted release record; missing expectations and mismatches cannot authorize release. Prior-revision evidence cannot silently establish a new revision's result.

## Offline retained-evidence verification

Obtain `attestation.json` from a locally completed approved run and a **public key received independently of that envelope**. Obtain the expected contract hash, candidate manifest hash and scope from the release record you intend to check; do not copy those expectations from the untrusted envelope. With the same installed backend environment, run from the repository root:

```bash
/tmp/logicguard-judge-venv/bin/python - ATT.json TRUSTED_PUBLIC.pem EXPECTED_CONTRACT_HASH EXPECTED_CANDIDATE_HASH ENHANCED_INTERACTION_V2 <<'PY'
import json, sys
from pathlib import Path
from backend.app.security.attestation import MAX_ENVELOPE_BYTES, load_public, verify_envelope

evidence_path, key_path, contract_hash, candidate_hash, scope = sys.argv[1:]
with Path(evidence_path).open('rb') as source:
    raw = source.read(MAX_ENVELOPE_BYTES + 1)
if len(raw) > MAX_ENVELOPE_BYTES:
    raise SystemExit('evidence exceeds the supported size limit')
envelope = json.loads(raw)
result = verify_envelope(
    envelope, load_public(Path(key_path)),
    expected_contract=contract_hash,
    expected_candidate=candidate_hash,
    expected_scope=scope,
)
print(json.dumps(result, indent=2, sort_keys=True))
if not result['trusted_release_eligible']:
    raise SystemExit(5)
PY
```

This reuses the existing schema, signature, content and semantic validator; it does **not** execute the target. A malformed or untrusted envelope raises an error and must not be treated as eligible. `trusted_release_eligible` requires a stored PASS and exact expected bindings. The verifier cannot independently attest honest execution, external reviewer identity or an uncompromised host. An imported envelope remains inspection-only in the web API. The key must come from a separate trust channel, never the submitted evidence itself. See [signing semantics](EVIDENCE_SIGNING.md) and [V5 applicability](V5_EVIDENCE_REVIEW.md).

## Present integration boundary

The CI command in the [judge guide](JUDGE_GUIDE.md#offline-ci-equivalents) can provide a machine-readable bundle and readable summary for the supported refund contract. Only two scopes have release authority: `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`. The inventory and four-world research cases are unsigned experimental fixtures. V6 adds a [bounded subscription reference comparison](V6_SUBSCRIPTION_EXPERIMENT.md), but no subscription candidate, approved contract, replay or signed release evidence. A full second release domain would still need independently reviewed semantics, a candidate adapter, obligations, coverage rules and gate tests. No production adapter or arbitrary target upload is supported.
