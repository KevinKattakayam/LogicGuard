# CI and release assurance

Local synthetic repository check:

```sh
python -m pytest -q
cd frontend && npm ci --no-bin-links && npm run typecheck && npm test && npm run build && cd ..
python -m scripts.ci_assurance --contract examples/approved_contract.json --output-dir /tmp/logicguard-ci
```

Exit codes: PASS 0, HOLD 2, BLOCK 3, infrastructure/invalid input 4, required trusted attestation unavailable 5. A controlled fault is a separate example: add `--candidate stale_pending --demo-fault`; it exits 3. The command exports `summary.json`, `summary.md`, `candidate-manifest.json` and versioned evidence. The sample contract check is unsigned and has no authenticated reviewer; its PASS is bounded synthetic CI verification, not a trusted production release authorization.

For an authenticated local approval database, use `--db path --change-id id --signing-key path --trusted-public-key path --require-trusted`. The latest revision, approval record and matching authenticated audit event are required. Do not pass secrets to untrusted pull-request jobs.

`.github/workflows/logicguard-ci.yml` runs tests, frontend checks and the unsigned synthetic gate with read-only repository permissions and SHA-pinned external actions. It has no signing key or LLM credential, uses no privileged pull-request trigger, and retains a report artifact. It has **not** been executed on GitHub; a remote run remains required before relying on it as a hosted check. Trusted signing and release authority must occur in a separately controlled context, not this pull-request workflow.
