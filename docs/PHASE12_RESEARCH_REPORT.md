# Phase 12 bounded adapter portability result

## Design and environment

The protocol was frozen before target implementation or observed outcomes: `benchmarks/PHASE12_PROTOCOL.md` SHA-256 `ca3cb6c17001eb5b01f9303820e3fb7344123e225e25b8570d2842f77047bf82`. It declares one approved sample contract, one correct control, four distinct authored faults, four selection methods (random has three seeds), 16 traces and 60 candidate operations per strategy/fault/seed, and two fresh-reset replay confirmations. All methods used the same plan grammar, adapter, target, reference and normalized observations. The fixed control reuses the first five relevant original directed plans; it is not an independently authored generic test suite. It was deliberately not weakened.

The sandbox denied even `socket.socket()` with `PermissionError: [Errno 1] Operation not permitted`. **Real loopback HTTP was not verified.** FastAPI routes were exercised through an in-process ASGI transport. Initial synchronous route handlers stalled in the local ASGI client; async handlers resolved that fixture-specific blockage. This result establishes typed REST-mapping portability for a second local implementation, not network integration with an unrelated deployed application.

The independent target is an in-memory implementation rather than a wrapper of the reference or V1 SQLite service. All 13 original directed plans matched their reference and native-candidate observations on the correct target. There were 67 correct-control trace executions across repeated strategy populations and zero discrepancies. Manually reasoned fault expectations and strict adapter-failure cases are in `tests/test_phase12_adapter.py`.

| Authored target fault | Expected approved behaviour | Injected difference | Corresponding original-target mechanism |
| --- | --- | --- | --- |
| `stale_pending` | Approval after activation uses the active limit | Uses the creation policy | `stale_pending` |
| `duplicate_retry` | Paid retry leaves one settlement | Appends another settlement | Similar to `retry_reset` |
| `aggregate_bypass` | Active account cap rejects an excess payment | Skips the active cap after activation | Related cap faults exist, but no identical unconditional bypass |
| `reopen_rejected` | Rejected state remains terminal | Permits approval after activation | `reopen_rejected` |

These faults also manifest in suitable sequential transition traces; they are not concurrency-specific. The target's correct behaviour and these expected effects were checked against manually reasoned contract cases as well as the reference, but no independent external reviewer approved the oracle.

## Frozen matched-ceiling comparison

The table aggregates one correct control and four faults per strategy. Operation counts are **actual initial candidate operations**, excluding separately listed replay operations; the ceilings are equal, but actual work differs. The all-cut pool has 27 plans and the original CTDWS pool has 13. Random selection draws from the same all-cut pool with replacement.

| Selector | Fault mechanisms detected | Correct-control discrepancies | Executed traces | Initial candidate operations | Replay operations | Total local seconds incl. replay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed regression plans | 4/4 | 0 | 25 | 130 | 44 | 0.273 |
| All interior cuts, declared order | 3/4 | 0 | 70 | 290 | 82 | 0.589 |
| Random seed 7 | 3/4 | 0 | 65 | 295 | 62 | 0.545 |
| Random seed 11 | 3/4 | 0 | 60 | 290 | 80 | 0.540 |
| Random seed 17 | 3/4 | 0 | 50 | 290 | 98 | 0.550 |
| Original CTDWS order | 4/4 | 0 | 65 | 265 | 56 | 0.495 |

All-cut missed `aggregate_bypass` within its ordered 60-operation ceiling. Each random seed missed one different fault. The fixed regression set detected all four with fewer actual operations than CTDWS. **This study demonstrates no selection-efficiency advantage for CTDWS.** Fixed plans include directed scenarios, and matched ceilings do not imply equal actual execution counts. A larger-budget sensitivity study was not run. Fault/configuration pairs are four distinct mechanisms under one numerical contract, not independently authored field defects.

Across 30 strategy/fault/seed rows: 335 initial traces, 1,560 initial candidate operations, 422 replay operations, 411 reset attempts, 3,215 in-process requests, 38 replay-confirmed discrepant traces, and zero unresolved trace results. Those 38 repetitions are not 38 distinct defects. Independent native correct-control comparison matched 13/13 plans. Planning took 0.0254 s; summed row elapsed time was 2.991 s, of which 2.402 s was in-process request wall time **including target execution**. Peak process RSS was 51,948 KiB. These short local timings are not network transport latency or production-scale performance measurements.

Fault effects observed in representative witnesses: `stale_pending` approves above the new limit; `duplicate_retry` appends a second settlement; `aggregate_bypass` pays above remaining active capacity; `reopen_rejected` changes a terminal rejected record to approved. The first mismatch and complete expected/actual trace, including quiescent final state, are retained. Two fresh-reset replays reproduced the same effects for claimed detections. No arbitrary thread or network schedule replay is claimed.

## Raw evidence and corrections

The initial result `benchmarks/raw/phase12_adapter_evaluation.json` (SHA-256 `caf6414057877e9c5160383c2f5f480b0a4b09bc4cc7e243487c1393a825194c`) predates a 16 KiB request-size guard. The separate `phase12_adapter_evaluation_final.json` (`80cbda05227574c2d5014346a3eb42d9ce0ea4db23bf467b74641634e03377b9`) preserves that guard's rerun. During final-state robustness testing, replay was found to compare the last operation response without binding a later final-state-only discrepancy. A regression was added and replay now requires the same final business state. `phase12_adapter_evaluation_validated.json` (`3896e50e8d4e77b1f1d48575ae839740b0cf6d38ee50c01746e11e0adceab4df`) preserves that rerun. `phase12_adapter_evaluation_coverage.json` (`d6c8729111e953a620b78000c33f38079d99cf94531bed62a0bc2543fe73c127`) adds per-trace obligation IDs, outcomes and budget skips. A subsequent failing regression showed that a reset acknowledgement could leave stale state; the adapter now verifies the empty old-policy fixture. The final `phase12_adapter_evaluation_reset_verified.json` (`8dee9d9830f1856b8116c87fafafc4edf8f4c8247f84b7aab552efa8773811b9`) preserves that rerun. All five runs retain identical detection, execution and replay counts; none was overwritten.

The final raw file binds the approved contract hash `3d48862ba3aba9aa980cc136033634bcaa264d6c9a21a967758d6b13abafe009`, adapter configuration hash and target-source hash, with `signed_release_authority: false`. The latter is measured by the trusted local harness, not independently attested by a remote target. Imported Phase 12 results cannot satisfy `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2`.

## Reproduction and decision

From the Phase 12 worktree with the persistent project environment:

```bash
sha256sum benchmarks/PHASE12_PROTOCOL.md benchmarks/raw/phase12_adapter_evaluation_reset_verified.json
PYTHONPATH=. [privately retained owner path] -m pytest tests/test_phase12_adapter.py -q -p no:cacheprovider
PYTHONPATH=. [privately retained owner path] benchmarks/phase12_evaluate.py > /tmp/logicguard-phase12-reproduction.json
```

The evaluator verifies the frozen protocol hash and prints new output to stdout, avoiding overwriting preserved raw evidence. Runtime timings and process RSS will vary. The experiment supports retaining an isolated, typed adapter boundary for further evaluation. Real socket HTTP, another policy configuration, independently authored application faults, adapter honesty, cancellation of a blocked handler and a trusted external-target build identity remain unvalidated. Do not promote this experiment to signed release authority.

Final local regression run: 148 backend tests passed, one loopback-dependent HTTP integration test skipped under the socket restriction, and six Hypothesis cache warnings. The unchanged frontend passed five Vitest tests, TypeScript checking and production build from a temporary Linux filesystem copy. Python compilation, staged whitespace validation and a scoped secret scan were run separately. Neither the existing V1 release gate nor its signed evidence format was changed.
