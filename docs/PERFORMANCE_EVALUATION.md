# Bounded local performance probes

`python -m benchmarks.phase7_performance` records three runs per case in `benchmarks/raw/phase7_performance.json`. This is synthetic in-process exploration, not a scalability prediction.

| Accounts | Depth | States explored | Median search time |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 17 | 1.94 ms |
| 1 | 3 | 37 | 6.60 ms |
| 1 | 4 | 61 | 12.67 ms |
| 2 | 2 | 41 | 5.03 ms |
| 2 | 3 | 113 | 21.27 ms |
| 2 | 4 | 209 | 48.54 ms |

The search goal was deliberately false, so these are bounded vocabulary exhaustion costs. The compound planner itself uses constructive reference validation, not BFS. With trace budgets 0, 1 and 3, its correct-control median verification times were 1.32, 3.03 and 4.73 ms; the first two returned HOLD for unresolved interactions and the last returned PASS within the experimental scope. The 300-state maximum was not reached in these small probes. Process-isolated peak memory was not reliably measured. Phase 7 browser worker metrics are in `benchmarks/raw/phase7_browser.json`; controlled 1.5-second worker delay was used to exercise cancellation, so those wall times should not be compared with prior undelayed runs.
