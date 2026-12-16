# LogicGuard V8 · evidence-backed jury answers

**Why is this different from unit testing?** Unit tests usually assert authored examples within one policy snapshot. The supported refund verifier constructs bounded histories with an interior policy activation, checks operation responses and state/ledger effects against an independently structured reference, accounts for required subcases and replays discrepancies. Existing unit tests remain valuable; LogicGuard adds an explicit approved-intent and release-evidence workflow.

**Why not use a standard policy engine?** A policy engine can evaluate a rule. LogicGuard's supported contribution is reviewing *which* rule applies to existing lifecycle state when a policy changes, then checking a candidate's resulting business effects and evidence completeness. It does not replace a production policy engine.

**What is AI doing?** The default demonstration uses an offline deterministic intent analyzer. An optional, server-controlled external model can suggest source-bound hypotheses, but it cannot approve a contract or set a verdict. A separate exploratory live-model study found a false semantic admission; we do not claim validated AI accuracy.

**What happens when the requirement is ambiguous?** The finite MCAP catalogue shows supported interpretations and where their synthetic outcomes differ. The bounded exact planner finds a minimum set of declared clarification questions only within that catalogue and budget. A local operator may record advisory feedback. The separate exact-revision contract approval remains required, and unresolved evidence can produce HOLD.

**How are expected outcomes established?** Typed approved refund clauses drive a separately structured reference evaluator; manually reasoned author cases and frozen synthetic protocols test it. The business meaning remains author-derived until an external policy reviewer confirms it. Subscription outcomes are reference-only.

**What if the reference is wrong?** Agreement with the candidate may conceal a shared mistake. Retained four-world, independently coded property and operation-response analyses can expose some disagreements, but those properties share author assumptions. Twelve of twenty-four correct-target rows in the matched study remained unresolved. Independent semantic review is still pending.

**What is genuinely new?** The project proposes an integrated contract-directed workflow: intent clarification, activation-boundary witness planning, interaction obligations, replayable evidence and scoped release decisions, with oracle-audit research beside it. The underlying reference comparison, set-cover search, signatures, state machines and traceability views are established techniques. No proven academic novelty is claimed.

**Why did MCAP tie simpler baselines?** The completed finite catalogues were small and their relevant questions were obvious. Exact selection tied fixed relevant and greedy ordering; it saved one question only against an authored irrelevant-first order. Exact search also has a declared subset budget. This is a useful bounded review aid, not demonstrated general superiority.

**Why are correct targets unresolved?** The oracle-audit configuration withholds acceptance when reference/property evidence conflicts, a required observation is missing, or change coverage is incomplete. In the retained authored comparison it accepted 12/24 correct-target rows and left 12 unresolved, while issuing zero false-positive verdicts. Unresolved is not a false PASS.

**What does PASS guarantee?** Only that the approved synthetic refund contract's required obligations were satisfied for the recorded candidate build, scope, fixture and bounded budgets. It is not a proof of universal correctness, production safety or independent business-intent validity. The two authoritative local scopes are `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`.

**Can it support arbitrary applications?** No. The authoritative adapter and contract grammar support the synthetic refund workflow. The subscription example demonstrates reference-only policy comparison, without candidate, signed evidence or release gate. An experimental local HTTP adapter does not grant general portability or release authority.

**What does the signature prove?** Ed25519 authenticates signed envelope bytes relative to an independently trusted public key and binds supported contract, build, scope and evidence identities. It does not attest honest execution or a real person's identity. The V8 dossier is unsigned and advisory.

**How would this scale?** Current traces, operations and concurrent runs have explicit local bounds; the worker is a host-user subprocess, not a sandbox. Production work would need a reviewed domain adapter, stronger identity and key management, isolated execution, independent audit anchoring and load measurements. Small synthetic timings do not justify a scale claim.

**Who is the intended user?** Backend/QA teams changing business rules, product or policy owners deciding ambiguous semantics, and release reviewers who need to see what evidence belongs to which revision. No customer adoption, savings or market validation is claimed.

**What remains unvalidated?** Independent semantic approval, honest-runtime attestation, restricted Docker execution, remote GitHub Actions execution and broad external-domain generalization. The Oscar record is one custom-harness direct API-level candidate observed twice, not a LogicGuard detection. Publication and the final video still require owner review.
