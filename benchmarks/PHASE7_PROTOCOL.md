# Phase 7 frozen evaluation protocol

Frozen before changing the interaction planner or adding mutants (2026-12-12). These fixtures and fault mechanisms are author-created. "Held out" means the values and combinations are excluded from development checks; it does not mean independently authored.

Development contracts: `interaction_dev_drop` (old limit 1,000,000; new 500,000; old cap 2,500,000; new cap 1,200,000; ACTIVE_POLICY; PRESERVE_APPROVAL), `interaction_dev_increase` (500,000; 850,000; 900,000; 1,400,000; CREATION_POLICY; RECHECK_ON_PAYMENT).

Held-out contracts: `interaction_hold_drop` (old limit 730,017; new 410,009; old cap 1,830,047; new cap 820,031; CREATION_POLICY; PRESERVE_APPROVAL), `interaction_hold_increase` (old limit 410,009; new 750,019; old cap 900,011; new cap 1,370,027; ACTIVE_POLICY; RECHECK_ON_PAYMENT). Each uses two accounts and at most eight refund records. Values are integer minor units.

Development mutants: `approval_bypasses_cap` (a preserved old approval skips the active payout cap), `cross_account_cap` (the candidate sums payouts from all accounts when applying an account cap). Held-out mutant: `recheck_creation_policy` (payment-time recheck uses the refund creation limit after activation). Correct candidate is a negative control. The mutant definitions are fixed here; later invalidity findings must be recorded without deleting this protocol.

Applicability is defined by contract semantics and a manually constructed violating sequence, not by planner detection. `approval_bypasses_cap` applies when a preserved old approval and pre-existing payout can jointly exceed the active new cap. `cross_account_cap` applies when one account's payout can cause a second account's individually valid payout to be wrongly denied. `recheck_creation_policy` applies when RECHECK_ON_PAYMENT is selected and old/new approval limits differ, with an old-approved amount that separates the two limits. Inapplicable combinations retain explicit reasons.

Methods: fixed old/new policy sequences, all interior cuts over the same base traces, seeded random cuts over those bases (seeds 17, 23, 41), original CTDWS, and interaction-directed CTDWS with and without scheduling. All use `execute` and the same reference oracle and candidate reset. Fixed and all-cut methods receive the interaction base sequences but no preferred cut; random receives the same pool. This information advantage is disclosed. A cut sweep is not exhaustive state-space exploration.

Matched regime: at most 24 traces and 160 operations per contract/candidate/method. Sensitivity regime: at most 80 traces and 600 operations. No method may claim satisfaction from a scheduled but unexecuted trace. Report detections, correct-control discrepancies, valid interaction evidence, unresolved applicable cases, traces, operations, runtime and budgets. Keep Phase 2/3 raw artifacts unchanged. Do not revise these values after results are seen merely to improve the headline.
