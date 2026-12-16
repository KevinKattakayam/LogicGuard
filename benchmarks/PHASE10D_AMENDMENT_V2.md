# Post-development exploratory budget-balancing amendment

This amendment was written **after** the development ceiling-budget outcomes were inspected, and before its own balanced runs. Every result under it is exploratory. It does not replace the original frozen protocol or the before-outcome V1 amendment.

The three-choice schedule pool is finite. For a direct equal-consumption comparison, repeat its deterministic cycle with fresh fixtures: bounded exhaustive and the no-priority ablation cycle serial A, serial B, overlap; contract-directed repeats overlap; seeded random draws independently from the same three choices using seeds 0, 1 and 2. Repeats measure execution reproducibility, not additional schedule coverage. All selectors receive the same reachable scenario and instrumentation.

Run two distinct budgets on the four development configurations. `MATCHED_HISTORY` executes up to 12 histories with an operation ceiling of 360; `MATCHED_OPERATION` executes up to 36 histories with an operation ceiling of 120. A sensitivity run may use 36 histories and 360 operations. Every attempted history is charged setup + two probes + final observation. A single pair has identical per-history operation cost across selectors; thus successful completed rows consume equal work for the first two modes, absent errors. Replay, reduction and diagnosis remain outside the primary budget and are recorded separately. Repeated seeds are not independent faults. The same-author held-out ceiling-budget results remain a separate population.

The purpose is to expose any conclusion that depended on one selector stopping early. No detection advantage or execution saving is presumed.
