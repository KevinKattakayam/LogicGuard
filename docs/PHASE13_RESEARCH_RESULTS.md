# Phase 13 frozen candidate comparison

## Frozen inputs and correction

The pre-outcome protocol is `benchmarks/PHASE13_PROTOCOL.md` (SHA-256 `1b4807e3d41363a6b6e962bdca4ca2cf07fe3e45c7ed173c8e5056ef392235b3`). Before any candidate run, prospective amendment `benchmarks/PHASE13_AMENDMENT_V1.md` (SHA-256 `dcbf2323166ff8b711e57d2b24ae33155b4f43f094e196f74a8de250e2d64a2d`) raised the common ceiling from 16 traces/80 operations to **17 traces/90 initial operations**. The original cap would have omitted a declared nearby RETRY plan; the amendment changed no candidate, label or ordering. This is one author-created contract with three distinct original authored fault mechanisms and 13 candidate/defect pairs. Correct target mode is repeated across mechanisms; pair counts are not counts of independent implementations.

All three original faults were replay-confirmed twice: `stale_pending` returned `APPROVED` where the reference requires `APPROVAL_LIMIT`; `aggregate_bypass` returned `PAID` where the active cap requires `AGGREGATE_CAP`; `duplicate_retry` returned `PAID` and another settlement where the reference requires `ALREADY_PAID` with one settlement. Original witness plus confirmation cost 54 candidate operations before the comparative runs.

## Paired results

| Validation suite | Correct pairs retained | Flawed pairs rejected | Flawed pairs retained | Correct pairs rejected | Unresolved pairs | Initial traces | Initial operations | Candidate replay operations | Local row seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original witness only | 3/3 | 3/10 | **7/10** | 0/3 | 0/13 | 13 | 75 | 150 | 0.346 |
| Fixed regression plans | 3/3 | 6/10 | **4/10** | 0/3 | 0/13 | 65 | 338 | 150 | 0.712 |
| Broad transition and nearby suite | 3/3 | 10/10 | 0/10 | 0/3 | 0/13 | 221 | 975 | 150 | 1.770 |
| Contract-directed ordering with interactions | 3/3 | 10/10 | 0/10 | 0/3 | 0/13 | 212 | 1,040 | 150 | 1.752 |

The original-witness-only suite retained an amount-specific policy guard, a one-crossing cap guard, an ID-specific retry guard, overly restrictive modes, and a candidate with an unrelated retry regression. Fixed scenarios caught six of ten flawed pairs but missed four, including the three witness-specific guards. Both broader methods rejected all ten flawed pairs in this small population. The contract-directed order found the first discrepancy earlier than the broad order in five paired flawed cases, later in three, and at the same operation count in two. It used **more** total candidate operations than the broad suite and showed no robust efficiency advantage. The fixed suite itself reuses directed plans; it is not a fully independent generic baseline.

Across all four suites: 52 candidate/method rows, 511 initial traces, 2,428 initial candidate operations, 600 candidate original-witness replay operations, and no unresolved rows. The corrected rerun's whole local process took 5.238 seconds, including original-fault confirmation and artifact construction; summed method row time was 4.580 seconds. Summed in-process request time, **including target execution**, was 3.697 seconds. Peak process RSS was 51,276 KiB. Reset and final-state requests are included in request counts, not initial candidate-operation counts. Planning time was not separated from total elapsed time. These are single-run local measurements, not network latency or production-scale performance.

A representative positive record is the `stale_pending` → `correct` candidate under the broad suite: original witness `a4a2403019dc9843` was originally `APPROVED` instead of the required `APPROVAL_LIMIT`; the candidate matched the reference on that witness and both fresh repeats, and on all 17 selected traces. The recommendation says `BOUNDED_PASS`, requires human review, and has no signed release authority. A nearby `new_limit+2` case rejects the `stale_exact_guard` variant despite its passing the original witness. The full per-trace operation reasons and ledger comparisons are retained in raw evidence.

## Reproduction and limitations

The first raw evaluation remains unchanged at `benchmarks/raw/phase13_correction_evaluation.json` SHA-256 `c9a758f2e89545d8debac3ed3a0e45abf652dda05261f0c6f13c115b35cac31a`. It mistakenly labelled the target-source digest as the *original candidate identity* in each original-defect record, although the per-candidate hypotheses carried the correct identity. A focused regression failed on that mismatch. A second focused regression showed that the initial recommendation renderer could accept a stored `BOUNDED_PASS` with its checked traces removed. The corrected renderer validates both identities and mandatory supporting traces. The separately labelled corrected exploratory run is `benchmarks/raw/phase13_correction_evaluation_corrected.json` SHA-256 `aed0afbf91b3f12b6ca1c6ee0558e5d25934ea47c41f02e3843c14bf2b691301`. All 52 decisions, execution counts and replay counts match the first run; timing and peak RSS differ. Structured inspection-only recommendations are retained at `benchmarks/raw/phase13_recommendations.json` SHA-256 `84eeb42adf3e0f88ad9e096b26eb0d19c9791dc407566206e410a868b852b361`. Regenerating them from the corrected raw run produced identical bytes, now under stricter evidence validation. None of these artifacts is signed release evidence.

```bash
sha256sum benchmarks/PHASE13_PROTOCOL.md benchmarks/PHASE13_AMENDMENT_V1.md
PYTHONPATH=. [privately retained owner path] benchmarks/phase13_evaluate.py > /tmp/logicguard-phase13-reproduction.json
PYTHONPATH=. [privately retained owner path] benchmarks/phase13_recommendations.py > /tmp/logicguard-phase13-recommendations.json
PYTHONPATH=. [privately retained owner path] -m pytest tests/test_phase13_correction.py -q -p no:cacheprovider
```

The evaluator refuses changed frozen protocol/amendment or contract-file hashes. The recommendation renderer reads the retained corrected exploratory result, so its output is deterministic; evaluation timings will vary on rerun. This single author-created synthetic matrix cannot measure patch quality on independently authored repositories. No source patch was synthesized or automatically applied, no external reviewer approved the oracle, and no signed release scope was changed. Further work should compare independently implemented candidate fixes and review larger held-out semantics before considering product integration.
