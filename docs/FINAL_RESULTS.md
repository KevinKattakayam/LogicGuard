# Final measured results

The figures below were recomputed from the preserved raw JSON. Detection denominators count applicable repeated author-created synthetic evaluations. Operation totals sum all rows in each named population, including correct controls; they count initial trace operations and exclude replay, reduction and diagnosis. These are different denominators and must not be read as operations per detected fault.

| Population | Method | Applicable detections | Initial operations | Initial traces |
|---|---|---:|---:|---:|
| Phase 3 larger-budget transition, all seven configurations | CTDWS | 54/54 | 4,668 | 1,140 |
| Same population | All interior cuts | 54/54 | 14,892 | 2,388 |
| Phase 7 matched-budget interaction, main four configurations | Original CTDWS | 0/18 | 2,652 | 648 |
| Same population | All interior cuts | 12/18 | 6,300 | 1,152 |
| Same population | Seeded random cuts | 17/18 | 7,580 | 1,060 |
| Same population | Interaction-directed CTDWS | 18/18 | 3,480 | 720 |
| Phase 7 larger-budget interaction, main four configurations | All interior cuts | 18/18 | 15,696 | 1,980 |
| Same population | Seeded random cuts | 18/18 | 27,788 | 3,668 |
| Same population | Interaction-directed CTDWS | 18/18 | 3,480 | 720 |

The Phase 3 listed operation total for CTDWS is about **68.7% below** all-cut. The Phase 7 larger-budget interaction total is about **77.8% below** all-cut. In both comparisons, larger-budget methods attained equal applicable detections. Phase 7 main-population correct controls reported zero discrepancies. The supplemental payment-recheck case is reported separately in [the mutation study](SEMANTIC_MUTATION_EVALUATION.md) and is excluded from the main four-configuration figures.

Phase 3 adaptive diagnosis used three additional executions per case versus five for a compatible-world exhaustive comparison. The five evaluated known-defect cases reported the same associations, a 40% reduction in that narrow experiment. Neither original greedy scheduling nor compound-first scheduling demonstrated an execution-count advantage over generator order.

[Phase 3 raw](../benchmarks/raw/phase3.json) and [Phase 7 matched](../benchmarks/raw/phase7_matched.json) and [larger-budget](../benchmarks/raw/phase7_sensitivity.json) results remain distinct. [Phase 8A integrated measurements](../benchmarks/raw/phase8a_validation.json) include replay, reduction, diagnosis, worker, serialization, signing and verification overhead; they are single bounded local runs, not a scalability claim.

These are author-created synthetic faults and repeated seeds, not independently authored defects. The two fault populations must not be combined into one accuracy figure. Approved-contract meaning and reference-model correctness remain subject to independent semantic review. Historical Round 1 artifacts were unavailable and were not reproduced. No live LLM accuracy was measured. No universal correctness, arbitrary-software advantage or production-scale performance is claimed.

Phase 8C re-summed the preserved `phase3.json` sensitivity rows and the main (non-supplemental) `phase7_matched.json` and `phase7_sensitivity.json` rows without modifying them. The counts and operation totals above matched. All five Phase 3 diagnosis rows reported three adaptive versus five exhaustive additional executions with the same supported and unresolved association sets. The unprioritized CTDWS and interaction ordering rows had the same detection and operation counts as their prioritized counterparts, confirming the absence of a demonstrated scheduling advantage.
