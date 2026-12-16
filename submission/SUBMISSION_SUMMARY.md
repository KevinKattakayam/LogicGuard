# LogicGuard submission summary

LogicGuard checks a specific Secure SDLC failure mode: an application may implement an approved refund policy correctly in steady state yet mishandle records and payouts across activation. A reviewer supplies old/new policy values, resolves typed intent ambiguities, and approves the exact contract revision. The local verifier then executes bounded base and compound transition traces against an independent reference model and a separate SQLite candidate.

The supported release path produces PASS for complete bounded coverage, BLOCK for replay-confirmed semantic violations, and HOLD for insufficient required evidence. It includes original and reduced witnesses, counterfactual diagnosis, a measured candidate manifest, and Ed25519 signed evidence. The dashboard and local CI display the actual authoritative scoped decision. The intended users are application engineers, reviewers and release owners evaluating policy-change behavior; the synthetic refund service demonstrates the method and is not a payment platform.

The final local browser journey produced enhanced correct PASS, stale-pending and compound-cap BLOCK, incomplete-evidence HOLD, stale-revision rejection and cancellation with no published verdict. Clean-checkout installation and trusted signed CI were exercised. See [judge guide](../docs/JUDGE_GUIDE.md), [results](../docs/FINAL_RESULTS.md) and [release readiness](../RELEASE_READINESS.md).

Scope is deliberately narrow: one contract grammar, one allowlisted synthetic target, author-created fault evaluations and local trust configuration. External oracle review, live provider evaluation, Docker isolation and remote CI have not been completed. No universal correctness or production readiness is claimed.
