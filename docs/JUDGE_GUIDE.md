# Judge evaluation guide

LogicGuard runs offline on a normal Linux checkout with Python 3.12+, Node 22.12+ and npm. The authoritative demonstration uses the synthetic refund domain; the subscription comparison is reference-only research. No provider key, Docker daemon or cloud account is needed. Run from the repository root. Use a fresh `/tmp` prefix if a named file already exists; the token and key generators refuse overwrite. Allow at least 4 GiB available memory for the guarded host validation.

For the accepted V10 presentation, follow the [five-minute guide](COMPETITION_DEMO_5_MIN.md) and [V10 acceptance record](V10_RELEASE_STATUS.md). The path below is the underlying authenticated refund workflow. Counterfactual expectations and feedback remain advisory. V9 added an **explicit**, identity-checked feedback-to-clause association after a reviewer separately approves the exact revision; feedback alone never approves a contract.

## Install and start

```bash
python3.12 -m venv /tmp/logicguard-judge-venv
/tmp/logicguard-judge-venv/bin/python -m pip install --upgrade pip
/tmp/logicguard-judge-venv/bin/python -m pip install -e '.[test]'
cd frontend && npm ci --no-bin-links && npm run typecheck && npm test -- --run && npm run build && cd ..
/tmp/logicguard-judge-venv/bin/python -m scripts.bootstrap_token /tmp/logicguard-judge-token
/tmp/logicguard-judge-venv/bin/python -m scripts.security_keys --private /tmp/logicguard-judge-signing.pem --public /tmp/logicguard-judge-trusted.pem
export LOGICGUARD_BOOTSTRAP_TOKEN_FILE=/tmp/logicguard-judge-token
export LOGICGUARD_SIGNING_KEY=/tmp/logicguard-judge-signing.pem
export LOGICGUARD_TRUSTED_PUBKEY=/tmp/logicguard-judge-trusted.pem
/tmp/logicguard-judge-venv/bin/python -m scripts.run_web --demo --db /tmp/logicguard-judge.db
```

Open <http://127.0.0.1:8000>. Enter the generated token **locally**; do not include it in a submission recording. Keep the last command running until evaluation ends, then stop it with Ctrl-C. On a shared filesystem, keep the Python venv under `/tmp` and use `npm ci --no-bin-links` as above.

## Five-minute UI path

1. Create a change with old/new approval limits **₹10,000 / ₹4,300**, old/new account caps **₹20,000 / ₹12,000**, and requirement “Reduce the refund approval limit from ₹10,000 to ₹4,300. New payouts use the active cap.”
2. In **Intent Review**, run offline analysis and generate executable experiments. Select the `ACTIVE_POLICY` and `PRESERVE_APPROVAL` interpretations, then approve the exact revision in **Contracts**.
3. In **Verification Runs**, select **Enhanced interaction v2**. Run `correct` for PASS, `stale_pending` for an original transition BLOCK, and `approval_bypasses_cap` for a compound BLOCK. Demo faults require the server's `--demo` switch. Inspect base coverage, required interaction coverage, the activation boundary, reference/candidate ledger effects, fresh replay, reduced witness and diagnosis.
4. In **Evidence & Reports**, open a source-backed Assurance Trust Graph record and inspect the unsigned dossier. Download the signed attestation separately. The Independent Evidence Inspector compares it with signer, contract, build and scope identities supplied from a distinct trusted review record; entering values copied from the envelope exercises the interface but does not provide independent trust. Altering signed JSON must be rejected. Imported evidence remains inspection-only.
5. Set **Interaction trace budget** to `0` and run `correct` again. The required interaction entries remain unresolved and the scoped decision is HOLD. Restore budget `3` afterward.
6. A new revision invalidates the old approval for the latest requirement. The new unreviewed revision returns HOLD. A direct request naming its old revision returns HTTP 409.

The real Chromium script `scripts/e2e_phase8b.py` also exercises cancellation, worker-slot recovery, persisted history, logout and denied post-logout mutation. It uses a separately configured local server and Playwright; the normal UI path needs no browser automation dependency.

The optional live provider is not needed for judging. Its opt-in setup is documented in [AI live validation setup](AI_LIVE_VALIDATION_SETUP.md). A separate [Phase 11B live study](PHASE11B_LIVE_EVALUATION.md) was performed by the owner on synthetic cases; it is experimental and does not authorize a release.

## Offline CI equivalents

```bash
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --output-dir /tmp/lg-judge-pass
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --candidate stale_pending --demo-fault --output-dir /tmp/lg-judge-transition
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --candidate approval_bypasses_cap --demo-fault --output-dir /tmp/lg-judge-compound
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --interaction-trace-budget 0 --output-dir /tmp/lg-judge-hold
```

Expected exits: PASS `0`, HOLD `2`, BLOCK `3`, input/infrastructure error `4`, required trusted-signature failure `5`. These contract-file commands generate **unsigned semantic CI evidence**. For a signed local CI check after UI approval, use the change ID shown in the UI:

```bash
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --db /tmp/logicguard-judge.db --change-id CHANGE_ID --scope ENHANCED_INTERACTION_V2 --signing-key /tmp/logicguard-judge-signing.pem --trusted-public-key /tmp/logicguard-judge-trusted.pem --require-trusted --output-dir /tmp/lg-judge-signed
```

Its `attestation.json` is signed only for a completed, authenticated local approval. The CI summary records whether the separately trusted key and expected candidate/contract identities matched. The UI can inspect the signed envelope; inspection does not itself authorize a release.

## Results and limits

The preserved [Phase 3](../benchmarks/raw/phase3.json) and [Phase 7](../benchmarks/raw/phase7_matched.json) JSON files support [the final comparison](FINAL_RESULTS.md). To rerun bounded experiments without replacing historical raw artifacts:

```bash
/tmp/logicguard-judge-venv/bin/python -m benchmarks.phase3 --output /tmp/logicguard-judge-phase3.json
/tmp/logicguard-judge-venv/bin/python -m benchmarks.phase7 --regime matched --seeds 17 23 41 --output /tmp/logicguard-judge-phase7.json
/tmp/logicguard-judge-venv/bin/python -m pytest -q
```

Benchmarks use author-created synthetic defects. The worker is an allowlisted host-user subprocess, not a sandbox. Offline review and verification do not require the live provider. Independent oracle review and remote GitHub Actions remain pending. See the protected [V1 release readiness](../RELEASE_READINESS.md) and separate [Phase 16 assessment](PHASE16_RELEASE_READINESS.md).
