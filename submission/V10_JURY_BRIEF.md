# LogicGuard V10 · jury brief

## Thirty-second explanation

A business rule changes while transactions are in progress. LogicGuard makes the intended transition rule explicit, requires an authenticated person to approve the exact executable contract, checks bounded synthetic application histories, and keeps observations, replay, revision bindings and signed evidence inspectable. Its Trust Graph exposes missing links; it does not decide release. The authoritative refund gate alone reports PASS, HOLD or BLOCK for the two supported scopes.

## Judging evidence and limits

| Criterion | Strongest demonstration | Evidence | Boundary to disclose |
| --- | --- | --- | --- |
| System design and architecture (30%) | Contract revision → separate reference/candidate adapters → scoped gate → evidence; advisory graph and inspector read retained records | [Architecture](../docs/ARCHITECTURE.md), [V10 acceptance](../docs/V10_RELEASE_STATUS.md) | Local SQLite, in-memory sessions and host-user worker are not production isolation or scale evidence. |
| Solution and innovation (25%) | Ambiguous pending-refund policy, finite clarification, activation witness, replay and version-bound review in one workflow | [MCAP](../docs/MCAP_EXPERIMENT.md), [OARCDA](../docs/OARCDA_MATCHED_COMPARISON.md) | Underlying set-cover, reference testing and signatures are established techniques; academic novelty and general superiority are unproven. |
| Product-market fit (20%) | Engineering, QA and policy owner review a supported refund change before release | [Developer workflow](../docs/DEVELOPER_ADOPTION.md) | No customer adoption, savings or external policy-owner signoff measured. |
| Technical approach (15%) | Real PASS/BLOCK/HOLD, confirmed replay, matching and mismatched evidence expectations | [Retained browser record](../docs/V10_RELEASE_STATUS.md) | Bounded synthetic fixture and authored semantics; PASS is scoped evidence, not universal correctness. |
| Security and scalability (10%) | Local auth/CSRF, exact revision approval, signed envelope and independent-expectation inspection | [Security limits](../docs/KNOWN_LIMITATIONS.md), [signing](../docs/EVIDENCE_SIGNING.md) | Signatures depend on trusted key distribution and host integrity; worker is not a sandbox. |

## Defensible answers

**Why not unit tests or a policy engine?** Both remain useful. LogicGuard adds explicit approval of the rule governing existing state during policy evolution, bounded transition histories, required evidence, replay and revision-bound release review. It does not replace a production policy engine.

**What is the role of AI?** The demonstrated path is offline and deterministic. Optional model suggestions cannot approve a contract or issue a verdict. A prior exploratory live-model study included a false semantic admission, so no general AI accuracy is claimed.

**What if the reference is wrong?** Reference/candidate agreement can hide a common mistake. The read-only oracle-audit research compares independently coded properties and four worlds, but those properties still share author assumptions. Independent semantic review remains pending.

**Why did the clarification planner tie simpler methods?** The authored finite catalogue was small and its useful questions were obvious. Exact selection tied fixed relevant and greedy order, saving one question only against an irrelevant-first order. Its exactness is limited to the declared catalogue and budget.

**Why are correct targets unresolved?** In the matched authored study, the audited configuration detected 16/16 fault rows with no false-positive verdicts, but accepted only 12/24 correct-target rows. The remaining 12 lacked sufficient or agreeing evidence; unresolved is not PASS.

**What does the Trust Graph prove?** It cites stored identity relationships and exposes missing or conflicting ones. A graph edge does not validate business semantics, execute the target or authorize release. Its verdict field copies the stored gate result.

**What does the signature prove?** Envelope integrity and signer-key consistency relative to a separately trusted public key. The inspector also compares separately supplied contract, build and scope expectations. The browser test used some envelope-derived values to exercise the interface, so it is not independent trust provisioning. A signature does not prove honest execution.

**Can it support arbitrary applications?** No. The signed release path supports the allowlisted synthetic refund domain. Subscription is reference-only and experimental; an external HTTP adapter remains outside release authority.

**How would it scale?** This local prototype has bounded traces and a single SQLite-backed service. Production work would need reviewed domain adapters, identity and key operations, isolated workers, durable job orchestration, database concurrency and load tests. None is claimed complete.

**What is the external Oscar result?** One direct API-level violation candidate observed twice by a custom harness on authentic source; zero LogicGuard-attributable detections. It is read-only relevance evidence, not a production detection rate.

**What remains unvalidated?** Independent policy semantics, broader domains, production performance and security, remote CI acceptance and public deployment. The repository's own license also awaits an owner decision.
