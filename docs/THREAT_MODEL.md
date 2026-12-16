# Phase 6 threat model

## Assets and boundaries

Assets: authoritative policy snapshots, source text, selected hypotheses, authenticated approval records, synthetic verification fixtures, gate reports, signing key, trusted public key, and optional provider credential. Boundaries: untrusted browser/request → orchestration API; orchestration API → SQLite history; API → local verification subprocess; worker → separate refund candidate; locally completed evidence → signed envelope; imported evidence → inspection; local CI → release check. The candidate's observations never become the normative oracle.

An attacker with browser access may submit malformed or oversized requests, attempt CSRF, forge reviewer fields, change a draft, send prompt injections, select an arbitrary candidate, replay evidence from a different build, or upload a rehashed bundle. A malicious local process with the same OS user has greater capability and is outside the authenticated web boundary. A database administrator can rewrite rows and hash-linked audit history. A compromised signing key can sign false data; semantic validation remains required but cannot establish that an execution truly occurred.

## Implemented controls

A configured high-entropy bootstrap token creates an HttpOnly, SameSite=Strict, eight-hour in-memory session. The API derives `local-operator` identity from that session; the browser cannot supply a reviewer ID. Mutations require a matching CSRF header, allowed Origin and loopback Host. The ASGI body cap buffers at most 4 MB before JSON parsing, regardless of Content-Length. JSON inputs use strict Pydantic models; candidates are allowlisted. Runs execute in separate processes with bounded budgets, a 60-second worker timeout, separate in-memory SQLite fixtures, and termination on cancellation. Runtime provider credentials are excluded from worker environment.

Candidate manifests hash selected execution-relevant files and fault configuration. The worker remeasures before and after execution. Ed25519 attestation signs a versioned canonical envelope only for validated, completed, approved local evidence. Public verification keys must be configured independently of the envelope. Imported evidence is inspection-only. The trusted CLI checks authenticated approval audit binding, manifest, signature and semantic completeness before claiming trusted eligibility.

## Residual risk

This is a one-operator loopback prototype, not a multi-tenant remote service. The token proves possession, not an externally verified human identity. The subprocess shares the host user account and is not a code sandbox. File hashes do not attest the Python interpreter, kernel, dependencies outside the selected manifest, or actual execution history. The hash-linked audit table is not externally anchored or immutable. DNS resolution of a server-configured provider hostname is not pinned. Docker restricted execution is pending. No external live LLM call or GitHub Actions run has been made.
