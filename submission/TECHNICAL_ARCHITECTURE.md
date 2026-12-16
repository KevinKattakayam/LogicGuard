# Technical architecture

The [architecture document](../docs/ARCHITECTURE.md) contains system, data-flow and trust-boundary diagrams. React/TypeScript communicates with an authenticated loopback FastAPI API. SQLite stores revision-bound approval and run history. An allowlisted host-user worker runs the independent reference model, CTDWS planners and separate SQLite candidate. Replay, reduction and diagnosis feed the unified scope gate. The parent process validates the build manifest and signs completed evidence with an external mode-0600 Ed25519 private key; a separately configured public key supports trusted inspection and local CI.

The worker is not a sandbox for arbitrary applications. Browser inputs cannot set verdicts or sign evidence. The optional provider proposes only typed intent; contract approval and all release decisions remain local and deterministic. See [security review](../docs/FINAL_SECURITY_REVIEW.md).
