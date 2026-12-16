# Phase 7 adversarial comparison

The [protocol](../benchmarks/PHASE7_PROTOCOL.md) was written before interaction-planner and mutant changes. Cases are synthetic and author-created. Three seeds repeat the same four contract configurations; 18 applicable main evaluations are not 18 independently authored faults. The supplemental recheck reduction is reported separately. Raw rows are in `benchmarks/raw/phase7_matched.json` and `phase7_sensitivity.json`; the initial versions before adding explicit interaction coverage counters are retained with `_initial` suffix.

Matched budget: **24 traces and 160 business operations per contract/candidate/method**. Totals below include four correct controls and three mutants over four contracts and three seeds. A method can execute fewer than its limit. Wall times are summed local execution-loop measurements, including each method's plan-pool construction; they are not end-to-end hosted job times.

| Method | Applicable detections | Correct-control discrepancies | Traces | Operations | Interaction subcases satisfied on controls | Summed seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed old/new | 0/18 | 0 | 1,152 | 3,552 | 0/18 | 2.633 |
| All valid interior cuts | 12/18 | 0 | 1,152 | 6,300 | 0/18 | 4.739 |
| Seeded random cuts | 17/18 | 0 | 1,060 | 7,580 | 9/18 | 4.808 |
| Original CTDWS | 0/18 | 0 | 648 | 2,652 | 0/18 | 1.843 |
| Interaction, generator order | 18/18 | 0 | 720 | 3,480 | 18/18 | 2.092 |
| Interaction, compound-first order | 18/18 | 0 | 720 | 3,480 | 18/18 | 2.122 |

The one random miss was the development approval/cap mutant at seed 23. The all-cut method uses a round-robin ordering across the common base traces; its six misses are budget/order effects. An exact planned compound trace is required for the interaction coverage count. A different cut can detect a fault without satisfying that exact subcase. All methods use the same reference oracle, SQLite candidate and reset semantics. Fixed, all-cut and random methods receive the interaction **base** sequences but no preferred activation cut; the original CTDWS receives its historical planner traces. This is an information advantage for the baselines, disclosed rather than hidden. An all-cut sweep over these bases is not exhaustive state-space exploration.

Sensitivity budget: **80 traces and 600 operations per evaluation**.

| Method | Applicable detections | Correct-control discrepancies | Traces | Operations | Interaction subcases satisfied on controls | Summed seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed old/new | 6/18 | 0 | 1,440 | 6,240 | 0/18 | 3.421 |
| All valid interior cuts | 18/18 | 0 | 1,980 | 15,696 | 18/18 | 7.324 |
| Seeded random cuts | 18/18 | 0 | 3,668 | 27,788 | 15/18 | 10.994 |
| Original CTDWS | 0/18 | 0 | 648 | 2,652 | 0/18 | 1.924 |
| Interaction, generator order | 18/18 | 0 | 720 | 3,480 | 18/18 | 2.161 |
| Interaction, compound-first order | 18/18 | 0 | 720 | 3,480 | 18/18 | 2.133 |

The fixed-policy saturation detections are cross-account cap defects, which can also occur without a temporal boundary. They must not be presented as exclusively transition-dependent. For the supplemental recheck-reduction configuration, matched detections were fixed 0/6, all-cut 3/6, random 6/6, original CTDWS 3/6, and both interaction orders 6/6. At sensitivity, all-cut, random and both interaction orders reached 6/6; original CTDWS remained 3/6 and fixed 0/6. No invalid executions or correct-control discrepancies were recorded. These experiments did not include replay/diagnosis overhead in the baseline tables; separate interaction replay and reduction tests cover that path.
