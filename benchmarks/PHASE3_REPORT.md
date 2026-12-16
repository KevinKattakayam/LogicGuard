# Phase 3 measured results

Reproduce with `/tmp/logicguard-venv/bin/python -m benchmarks.phase3`. Raw machine-readable output is `benchmarks/raw/phase3.json`. It is separate from the untouched Phase 2 raw file. Times are local execution measurements and vary with system load.

## Reduction

All five padded synthetic witnesses lost one irrelevant account operation and retained the same semantic fingerprint through two-run final replay. None was shown globally minimal. Chunk deletion had no size advantage over simple single-deletion baseline and used more executions in four of five cases.

| Fault | Original → reduced | Chunk executions | Single-delete executions | Chunk seconds |
| --- | ---: | ---: | ---: | ---: |
| Stale pending | 4 → 3 | 6 | 6 | 0.016129 |
| Approval revocation | 5 → 4 | 9 | 8 | 0.019330 |
| Retry reset | 6 → 5 | 16 | 12 | 0.037422 |
| Rejected reopening | 5 → 4 | 6 | 5 | 0.014133 |
| Stale cap | 11 → 10 | 37 | 19 | 0.086643 |

## Diagnosis

Adaptive selection used E, C and D where compatible; fixed exhaustive comparison also executed A and B. Both methods reported the same supported and unresolved associations for these five cases. Adaptive needed 3 additional executions per case versus 5 exhaustive, but did not resolve historical-state or policy-value alternatives. The reopening fault also appeared under fixed new policy, so it was classified as a fixed-policy association rather than a purely temporal one. No source-code root cause is inferred.

| Fault | Adaptive / exhaustive executions | Adaptive / exhaustive operations | Adaptive / exhaustive seconds |
| --- | ---: | ---: | ---: |
| Stale pending | 3 / 5 | 8 / 13 | 0.004511 / 0.008052 |
| Approval revocation | 3 / 5 | 11 / 18 | 0.005299 / 0.008019 |
| Retry reset | 3 / 5 | 14 / 23 | 0.005302 / 0.008065 |
| Rejected reopening | 3 / 5 | 11 / 18 | 0.004881 / 0.008060 |
| Stale cap | 3 / 5 | 29 / 48 | 0.006461 / 0.010754 |

## Gate

Correct and valid-bundle cases: PASS. Confirmed stale pending fault: BLOCK. Missing traces, zero operation budget, stale candidate identity, unapproved contract and tampered bundle: HOLD. The correct case satisfied 14/14 required subcases. The confirmed fault case remained BLOCK even with 10 satisfied subcases and other incomplete evidence.

## Larger-budget Phase 2 sensitivity

Two fixed random seeds (17 and 23), 40 traces and 400 operations per case. These results use the expanded Phase 3 trace set, so they are a separate sensitivity experiment, not a replacement for Phase 2's original comparison.

| Method | Applicable detections | Traces | Operations | Execution-loop seconds |
| --- | ---: | ---: | ---: | ---: |
| Fixed policy | 24/54 | 2,280 | 8,196 | 2.742 |
| All interior cuts | 54/54 | 2,388 | 14,892 | 3.787 |
| Seeded random cuts | 54/54 | 3,360 | 21,126 | 5.332 |
| CTDWS generator order | 54/54 | 1,140 | 4,668 | 1.419 |
| CTDWS greedy order | 54/54 | 1,140 | 4,668 | 1.422 |

All-cut and random detected all applicable cases at the larger budget. Their original misses were budget and cut-order dependent. Greedy scheduling still showed no detection or execution-count gain over generator order. Runtime numbers are not a general performance claim.
