# V2-A: bounded oracle integrity and specification-mutation experiment

**Status:** unsigned research result; no change to `BASE_TRANSITION_V1`, `ENHANCED_INTERACTION_V2`, or the Phase 16 candidate. This is an author-created synthetic study, not an independent validation or a production assurance claim.

## Question and prior work

The [pre-implementation architecture and literature assessment](V2A_ARCHITECTURE_AND_PRIOR_WORK.md) identifies the nearest established work: test-oracle surveys, formal-specification mutation, model-based mutation and traceability, metamorphic testing, vacuity analysis, differential regression testing, software change contracts, and recent natural-language specification mutation. In particular, [Require, test, and trace IT](https://doi.org/10.1007/s10009-016-0444-z) and [Differential Regression Testing for REST APIs](https://www.microsoft.com/en-us/research/publication/differential-regression-testing-for-rest-apis/) already combine relevant ideas. [SpecMut](https://arxiv.org/abs/2612.16085) is a recent **preprint**, not verified here as peer-reviewed. V2-A makes no algorithmic novelty claim. It asks whether bounded property and metamorphic checks plus draft contract mutations reveal specific weaknesses in LogicGuard's own two-policy refund assurance.

The existing planner, expected-result computation and evidence verification reuse `ReferenceModel`. Signed evidence proves integrity under the local signing key, not the truth or completeness of that model. A faulty reference and target can agree. Observation normalization can also induce or mask apparent disagreement. These risks were documented before implementing the experiment.

## Supported semantics and trust limits

The experiment supports the approved synthetic `TransitionContract` grammar with two policies, one activation, sequential atomic `CREATE`, `APPROVE`, `REJECT`, `DISBURSE`, `RETRY` and `OBSERVE` calls, at most 20 operations per controlled history, integer minor units, and account-scoped ledger observations. The property checker is separately coded and does not import or call `ReferenceModel`; it checks active approval limits, retry financial stability, paid-record/ledger consistency, settlement preservation, ownership, and active account caps. Its policy values and interpretation still come from the same author-approved contract. A passing property check is not a second independently approved specification.

The metamorphic relations use fresh synthetic target instances. Account renaming requires preserved authorization relationships; unrelated-account state compares the account projection; paid retry compares financial effects after settlement. Approval/activation commutation was deliberately **inapplicable** when active-policy approval limits differ. Mutated contracts remain drafts and can be used only with reference simulation. Experimental reports are unsigned and always require human review.

## Frozen protocol and artifacts

The pre-implementation protocol is [`V2A_FROZEN_PROTOCOL.json`](V2A_FROZEN_PROTOCOL.json), SHA-256 `c9c366107ed6bd1e5e371aebfbb0202d65f0847f5c08b9c75ec91c9f23989bf8`. It fixes three configurations: two development values and one same-author held-out numerical value; seven controlled worlds; six property checks; three valid and one intentionally inapplicable metamorphic relation; six mutation operators; seeds 7, 19, 43; history budgets 1, 3, 8; operation budgets 12, 40; and two fresh replay attempts. The primary result is [`v2a_oracle_assurance.json`](../benchmarks/raw/v2a_oracle_assurance.json), SHA-256 `98dc25feea7a759bf7c939c3f75320bdef8e18bf92841f571019b73078121218`.

The primary result retained witness IDs and classifications but omitted full operation and observation records. This was discovered after the run. The separately labelled [evidence-enriched rerun](../benchmarks/raw/v2a_evidence_enriched_rerun.json), SHA-256 `646dda9d18178f4d8e5b24d421f9af4dd4d99d9ae8be64d7a348524f7db98129`, retains typed operations, reference and candidate observations, raw candidate observations, direct SQL ledger, property statuses, and identities. The original artifact is unchanged. All 21 world classifications, 12 replay outcomes, seven relation results and 292 mutation-discrimination rows agree between the two files; timing differs. The enriched file is a **corrected evidence rerun**, not the original frozen execution.

A post-outcome [Amendment V1](V2A_PROTOCOL_AMENDMENT_V1.json), SHA-256 `2eb03059dbde7999fdd6a9bd4077a72f5d7ddad0bf7d42c11bf7542797ff2f14`, declares a terminal-state negative control and full-pool selector sensitivity. Its [exploratory result](../benchmarks/raw/v2a_exploratory_amendment_v1.json), SHA-256 `46cf1279a9cd9668179d71ed5a03961c1c7ca15dd4ee940e07115f40d70a2745`, must not be pooled into the frozen comparison.

## Controlled oracle worlds

Each row below was run once in each of the three configurations. The `REFERENCE_DISAGREEMENT` and `SHARED_SEMANTIC_VIOLATION` controls mutate **reference outputs at the experimental boundary**; they are not source-level defects in production `ReferenceModel`.

| World | Controlled condition | Actual result | Count |
| --- | --- | --- | ---: |
| A | Correct SQLite target and reference | `BOUNDED_AGREEMENT` | 3/3 |
| B | `stale_pending` target | `APPLICATION_DISCREPANCY` | 3/3 |
| C | Correct target; stale approval reference output | `REFERENCE_DISAGREEMENT` | 3/3 |
| D | `retry_reset` target; duplicate retry reference output | `SHARED_SEMANTIC_VIOLATION` | 3/3 |
| E | Correct target; normalized final ledger dropped | `OBSERVATION_CONFLICT` | 3/3 |
| F | Correct target; cap mutation with ineffective one-history pending plan | `SPECIFICATION_COVERAGE_GAP` | 3/3 |
| G | Ownership mutation outside supported contract grammar | `UNRESOLVED` | 3/3 |

In D, differential comparison found **zero** differing operation observations, while the separately coded properties identified retry financial change, paid-ledger inconsistency and settlement loss. In E, a direct read-only SQLite query agreed with the raw target ledger but differed from the normalized observation. This extra observation channel is local and trusted for this bounded experiment; it is not a general solution to adapter trust. World controls contain 57 actual first-run target operations, nine reference-only specification-simulation operations, and 96 additional target operations across 12 two-attempt fresh replay pairs. All 12 pairs reproduced their respective classification and violation identities. Repetition does not add independent defect mechanisms.

## Metamorphic results

Seven checks were executed: account renaming was satisfied for correct and `stale_pending` targets, so it **did not detect** that fault; paid-retry stability was satisfied for the correct target and violated by `retry_reset`; unrelated-account state was satisfied for the correct small-cap target and violated by `cross_account_cap`; approval/activation commutation was inapplicable. These are relation-specific findings, not universal account or retry proofs.

## Specification mutation discrimination

Six mutation operators were attempted. Four could be built as draft contracts in two configurations (eight applicable operator/configuration pairs). Required-invariant omission failed contract validation in both configurations; an ownership clause alternative was unsupported in both. The common pool contained 27 deduplicated supported histories per configuration. The table counts operator/configuration pairs for non-random methods and operator/configuration/seed executions for random. “Operations” are **reference-simulation operations**, not candidate service requests. History and operation caps can stop a method before its declared pool is exhausted.

| Budget: histories / reference operations | Selection | Distinguished / runs | Histories used | Reference operations |
| --- | --- | ---: | ---: | ---: |
| 3 / 12 | Fixed relevant plans | 4 / 8 | 18 | 54 |
| 3 / 12 | Seeded random (3 seeds) | 8 / 24 | 39 | 184 |
| 3 / 12 | Sorted bounded pool prefix | 0 / 8 | 12 | 52 |
| 3 / 12 | Contract clause rank | 8 / 8 | 12 | 54 |
| 3 / 40 | Fixed relevant plans | 4 / 8 | 18 | 54 |
| 3 / 40 | Seeded random (3 seeds) | 11 / 24 | 59 | 314 |
| 3 / 40 | Sorted bounded pool prefix | 3 / 8 | 23 | 120 |
| 3 / 40 | Contract clause rank | 8 / 8 | 12 | 54 |
| 8 / 40 | Fixed relevant plans | 6 / 8 | 32 | 116 |
| 8 / 40 | Seeded random (3 seeds) | 17 / 24 | 96 | 529 |
| 8 / 40 | Sorted bounded pool prefix | 6 / 8 | 39 | 187 |
| 8 / 40 | Contract clause rank | 8 / 8 | 12 | 54 |

The directed method explicitly knows the **public mutated clause identity**, while the other selectors do not use it. Sorted exhaustive selection means a bounded prefix in trace-ID order, not exhaustive execution of all real histories. At a post-outcome full-pool budget, **all four** selectors distinguished all eight applicable pairs (48 selector/configuration/operator rows, including three random seeds). Thus the frozen small-budget ranking does not establish general superiority. In the focused test, a cap mutation and a complete one-plan pending pool were equivalent **only within that declared one-plan pool**; no global equivalence is asserted.

## Negative control and research decision

The exploratory rejected-terminal control exposes an important miss. The correct reference keeps a rejected refund `REJECTED`; authored `reopen_rejected` target behaviour returns `APPROVED`. A matching output-level reference mutation causes differential agreement. The frozen property set also reports `SATISFIED`, and the combined world is classified `BOUNDED_AGREEMENT` on two fresh runs. This is an **incorrectly accepted common-mode failure under the available author-derived checks**, not evidence that the application is correct. Adding a terminal-state property after observing this result would be post-hoc and would need a new frozen evaluation. A separately approved source for that property is also needed.

No false positive arose in the three correct world controls or three correct metamorphic examples in this population. This small same-author population cannot estimate a general false-positive rate. The meaningful result is a bounded detection of several controlled oracle/observation failure modes **and** a reproduced coverage gap. Retain this as research instrumentation; revise the property provenance and terminal-state coverage before considering broader use. Do not promote its results into signed release authority.

## Cost, reproducibility and limits

The original primary run took 0.310 s wall time in this local process, reporting 0.117 s mutation simulation, 0.024 s relation execution, 0.018 s replay, 0.012 s world execution and 45,613,056 bytes peak RSS (Linux `ru_maxrss`). These phase timers are approximate and exclude independent review or integration. The exploratory amendment took 0.079 s and reported 45,535,232 bytes peak RSS. The tool does not benchmark application-scale systems or concurrency. No external model, production API or paid service was used.

From the V2-A worktree with the declared isolated Python environment:

```bash
sha256sum docs/V2A_FROZEN_PROTOCOL.json docs/V2A_PROTOCOL_AMENDMENT_V1.json benchmarks/raw/v2a_oracle_assurance.json benchmarks/raw/v2a_evidence_enriched_rerun.json benchmarks/raw/v2a_exploratory_amendment_v1.json
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] -m pytest -q -p no:cacheprovider
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] scripts/v2a_oracle_experiment.py > /tmp/v2a-reproduction.json
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] scripts/v2a_oracle_sensitivity.py > /tmp/v2a-exploratory-reproduction.json
```

The scripts verify their pinned protocol/amendment hashes before execution. Reproduced timings and output hashes will differ; compare semantic rows. The existing host-user process is not a security sandbox. The experiment is bounded to synthetic local data and cannot establish unrestricted specification adequacy, complete oracle independence, general mutation equivalence, or worldwide originality.
