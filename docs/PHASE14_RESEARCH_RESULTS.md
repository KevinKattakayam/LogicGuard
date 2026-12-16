# Phase 14 frozen multi-version and rollback experiment

## Frozen population and provenance

The pre-outcome [protocol](../benchmarks/PHASE14_PROTOCOL.md) has SHA-256 `e39128d394a85235498fb6b6a7151c9b9a11b94836aa231c8f73e7bdb5ec99d6`. It fixes two same-author numerical configurations, eight histories, four selectors (random has two seeds), five authored fault mechanisms and correct controls. Configuration B was numerically held out from development, **not independently authored**. The raw first result is [phase14_multiversion_initial.json](../benchmarks/raw/phase14_multiversion_initial.json), SHA-256 `2312006c52f3715cbb5b39c2186bf7c27e6b1c107efa435f528a2fea0bd9f9ef`. It remains unchanged. Two later defects in the *offline artifact verifier* were demonstrated with failing tests: Python-object validation rejected strict tuple fields decoded from JSON lists, and deleted budget-skipped rows were not rejected. JSON-mode validation and complete schedule/budget reconstruction fixed the verifier. Neither correction changed the evaluator, raw result or classifications.

The correct target matched the independent reference on all eight histories in both configurations (16/16 distinct correct-control history/configuration combinations). Four rollback-specific faults matched the two ordinary single-transition controls in both configurations, then each produced a discrepancy on a rollback history. The fifth, `stale_pending_v2`, is a known-style two-version positive control. The four mechanisms require a rollback **in this authored implementation and declared history pool**; this is not a proof that all possible single-transition tests or implementations are equivalent.

| Fault mechanism | Code-level difference | Distinguishing history | Reference vs target effect |
| --- | --- | --- | --- |
| Stale policy after reactivation | Approval uses intervening `v2` limit after returning to `v1` | `rollback_pending` | `APPROVED` under `v1` vs `APPROVAL_LIMIT` |
| Ledger loss on rollback | Clears settled entries | `rollback_cap` | Historical ledger preserved vs erased |
| Retry claim scoped to rollback epoch | Allows another payout for an already paid refund | `rollback_retry` | `ALREADY_PAID`, one settlement vs `PAID`, two settlements |
| Historical provenance rewrite | Rewrites record and settlement policy/event identities | `rollback_provenance` | Original `v2` provenance vs `v1` rewrite |
| Ordinary stale pending policy | Uses creation policy while `v2` is active | `two_pending` | `APPROVAL_LIMIT` vs `APPROVED` |

Each fault/configuration pair is counted once: 10 applicable pairs from five mechanisms across two configurations. Repeated histories and seeds are not additional defect mechanisms. One fresh-fixture same-effect replay was performed for each first detected discrepancy. The verifier re-executed 672 recorded histories; no correct-control discrepancy or unresolved execution occurred. Budget-omitted histories remain explicitly listed in raw rows and do not count as completed coverage.

## Paired selector results

All methods use the same target, reference, history pool, fixture and maximum candidate operations. Primary ceiling is four histories and 30 initial operations per pair; sensitivity ceiling is eight histories and 60 operations. Counts below aggregate 12 rows per deterministic method (two configurations × six modes) or 12 rows for each random seed. Replay is additional cost.

| Ceiling | Selector | Detected fault/configuration pairs | Correct-control discrepancies | Executed histories | Initial candidate operations | Replay operations |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Primary | Fixed | 10/10 | 0/2 | 48 | 216 | 58 |
| Primary | Bounded exhaustive order | 6/10 | 0/2 | 48 | 204 | 22 |
| Primary | Random seed 7 | 8/10 | 0/2 | 48 | 240 | 68 |
| Primary | Random seed 19 | 8/10 | 0/2 | 48 | 240 | 52 |
| Primary | Contract-directed order | 8/10 | 0/2 | 48 | 348 | 156 |
| Sensitivity | Fixed | 10/10 | 0/2 | 48 | 216 | 58 |
| Sensitivity | Bounded exhaustive order | 10/10 | 0/2 | 96 | 588 | 204 |
| Sensitivity | Random seed 7 | 10/10 | 0/2 | 96 | 588 | 204 |
| Sensitivity | Random seed 19 | 10/10 | 0/2 | 96 | 588 | 204 |
| Sensitivity | Contract-directed order | 10/10 | 0/2 | 96 | 588 | 204 |

The fixed suite was best under the primary bound. Contract-directed ordering offered **no demonstrated detection or operation advantage**; it spent more operations and missed two pairs that the fixed suite found. The small, preselected fixed suite includes relevant rollback cases and should not be portrayed as an uninformed baseline. All full-pool selectors tie on detection at sensitivity. The “bounded exhaustive” label covers only the eight declared histories, not all possible executions. Primary exhaustive, each random seed, and directed ordering each recorded 48 budget-skipped plan entries across their 12 rows; the fixed selector recorded none. Sensitivity runs had no budget-skipped plans. These omissions are visible in the raw artifact and are not counted as completed assurance.

The single local process ran in 0.754 seconds with peak RSS 35,288 KiB. Its primary fixed rows totaled 0.008 ms selection time and 12.257 ms measured local run time; primary directed rows totaled 0.006 ms selection time and 22.003 ms local run time. These per-row measurements exclude JSON artifact serialization and the later offline verifier; replay steps are counted separately. No network transport was used. The environment had 7.4 GiB RAM, about 2.5 GiB available, 2 GiB swap and 27 GiB free disk before execution. These timings are not production performance estimates.

## Reproduce and inspect

Run from the Phase 14 worktree with the persistent Python environment; no external service or credentials are needed:

```bash
sha256sum benchmarks/PHASE14_PROTOCOL.md benchmarks/raw/phase14_multiversion_initial.json
PYTHONPATH=. [privately retained owner path] benchmarks/phase14_verify.py
PYTHONPATH=. [privately retained owner path] -m pytest tests/test_phase14_multi_policy.py -q -p no:cacheprovider
PYTHONPATH=. [privately retained owner path] benchmarks/phase14_evaluate.py > /tmp/phase14-reproduction.json
```

The final command creates a **new** run, with variable timings, and does not overwrite the first artifact. `phase14_verify.py` checks only current local source and the declared finite synthetic fixture; it cannot authenticate arbitrary imported executions. Policy interpretation, target/adapter honesty and broader scenario coverage remain limitations. No Phase 14 result is signed or eligible for V1 release authority.
