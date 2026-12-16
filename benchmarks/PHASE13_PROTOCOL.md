# Phase 13 frozen corrective-validation protocol v1

Freeze point: before changing the Phase 12 independent target or inspecting candidate outcomes. This is an author-created synthetic repair-candidate study, not automatic patch generation. Approved contract: unchanged `examples/approved_contract.json`. Three original authored mechanisms: `stale_pending`, `aggregate_bypass`, `duplicate_retry`. Each original witness is the first original CTDWS plan for respectively `pending`, `aggregate`, `retry`, replay-confirmed twice against the original fault. These are existing supported transition violations, not new defects.

Candidate/defect pairs fixed before evaluation:

| Original fault | Candidate mode | Intended class and expected residual |
| --- | --- | --- |
| stale_pending | `correct` | correct replacement; no known residual |
| stale_pending | `stale_exact_guard` | witness-only guard for amount `new_limit+1`; residual at `new_limit+2` |
| stale_pending | `reject_all_new_approvals` | overly restrictive; rejects eligible post-activation approval |
| stale_pending | `duplicate_retry` | removes stale approval fault but introduces retry/ledger regression |
| stale_pending | `stale_pending` | unchanged original fault |
| aggregate_bypass | `correct` | correct replacement; no known residual |
| aggregate_bypass | `cap_exact_guard` | witness-only cap guard at `new_cap+1`; residual at `new_cap+2` |
| aggregate_bypass | `reject_all_new_payments` | overly restrictive; rejects eligible post-activation payment |
| aggregate_bypass | `aggregate_bypass` | unchanged original fault |
| duplicate_retry | `correct` | correct replacement; no known residual |
| duplicate_retry | `retry_exact_guard` | witness-only guard for the original refund identifier; residual on another refund |
| duplicate_retry | `retry_always_denied` | overly restrictive; denies legitimate payment via RETRY on an approved refund |
| duplicate_retry | `duplicate_retry` | unchanged original fault |

There are 13 candidate/defect pairs but fewer distinct implementations: `correct` is repeated across three original faults, and `duplicate_retry` appears both as an original and as a regression introduced while fixing `stale_pending`. Do not count pairs as independent defect mechanisms.

Validation scenario population is frozen as follows. `original`: the original witness only. `fixed`: first original directed plan for each of pending, prior_approval, retry, rejected, aggregate. `broad`: all 13 original directed plans followed by four contract-derived nearby plans: pending at `new_limit+2`, aggregate crossing at `new_cap+2`, paid retry on a distinct refund ID, and approved RETRY after activation. `directed`: original witness, its relevant nearby plan(s), applicable interaction plans with an executable plan, then unaffected original directed plans, with duplicate trace IDs removed. All methods use the same contract, target, strict adapter, reference and fresh reset. The directed selector gets approved obligation relationships and the associated original witness, but no hidden candidate-mode information. The fixed set reuses original directed plans and is not independent of CTDWS.

Each method/candidate pair has ceilings of 16 traces and 80 initial candidate operations. A trace is admitted only if its whole operation count fits. Record actual traces and operations; fixture reset and final observation requests separately. Original-witness replay requires two fresh fixtures. Candidate success requires a complete matching original witness and no discrepancies in the selected declared suite. Unsupported, failed or incomplete work is unresolved, never accepted. Matching a finite suite means only bounded verification. A candidate that passes the original witness but fails a nearby or unaffected applicable trace is an overfitting or regression example, not a verified correction.

Report per-method false retention, false rejection, unresolved pairs, detection of known residual classes, replay cost, request time (including target execution), planning time, total time and peak RSS. Author-assigned expected labels are fixed here. No live LLM, automatic code generation, source patching, signed release scope or external target is involved. Preserve all raw results, including negative outcomes and corrected reruns.
