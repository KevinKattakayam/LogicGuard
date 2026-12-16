# External oracle review worksheet

**Status:** ten cases reasoned by the author and executed against the reference and correct SQLite candidate. Independent review is pending. Amounts below are integer minor units. `C/A/D/X/R` mean CREATE, APPROVE, DISBURSE, ACTIVATE and RETRY. The complete typed operations, observations, ledger and provenance are in [raw results](../benchmarks/raw/phase8b_oracle_review.json); reproduce with `python -m benchmarks.phase8b_oracle_review`.

| Contract clause and initial state | Old → new policy (limit; cap) | Sequence and manually expected authorization, state, ledger | Governing policy and contract reasoning | Actual reference / candidate |
|---|---|---|---|---|
| `pending=ACTIVE_POLICY`; empty | 1000;2000 → 500;1200 | C r1=800, X, A → deny `APPROVAL_LIMIT`; r1 PENDING; empty ledger | New active approval limit governs pending r1 | Both matched |
| `pending=CREATION_POLICY`; empty | 1000;2000 → 500;1200 | C r1=800, X, A → allow `APPROVED`; r1 APPROVED; empty ledger | Old creation policy permits 800 | Both matched |
| `approved=PRESERVE_APPROVAL`; empty | 1000;2000 → 500;1200 | C r1=800, A, X, D → allow `PAID`; r1 PAID; `{r1:a1:800}` | Old approval survives; new cap still permits payout | Both matched |
| `approved=RECHECK_ON_PAYMENT`; empty | 1000;2000 → 500;1200 | C r1=800, A, X, D → deny `PAYMENT_RECHECK`; r1 APPROVED; empty ledger | New payment-time individual limit rejects 800 | Both matched |
| `aggregate=ACTIVE_CAP_NEW_PAYOUTS`; empty | 1000;2000 → 500;1200 | Settle r1=1000 and r2=300; approve r3=1; X; D r3 → deny `AGGREGATE_CAP`; r3 APPROVED; `{r1:a1:1000,r2:a1:300}` | New cap is below historical 1300; settled history remains | Both matched |
| `PRESERVE_APPROVAL` plus active aggregate cap; empty | 1000;2000 → 500;1200 | Settle r1=1000; approve r2=300; X; D r2 → deny `AGGREGATE_CAP`; r2 APPROVED; `{r1:a1:1000}` | Approval does not bypass new cap | Both matched |
| Account ownership and active cap; empty | 1000;2000 → 500;1200 | Settle a1 payouts 1000+200; approve a2=500; X; D a2 → allow `PAID`; a2 PAID; `{r1:a1:1000,r2:a1:200,r3:a2:500}` | Account a2 has independent capacity | Both matched |
| `completed=SETTLED_AND_IDEMPOTENT`; empty | 1000;2000 → 500;1200 | Settle r1=500; X; R r1 → deny `ALREADY_PAID`; r1 PAID; `{r1:a1:500}` | Activation cannot duplicate settled payout | Both matched |
| `rejected=TERMINAL`; empty | 1000;2000 → 500;1200 | C r1=100, REJECT, X, A → deny `INVALID_STATE`; r1 REJECTED; empty ledger | Terminal rejection persists | Both matched |
| Policy provenance; empty | 1000;2000 → 500;1200 | C r1=200, A, X, D → allow `PAID`; r1 PAID; `{r1:a1:200}` | Creation and approval provenance old; payout provenance new | Both matched |

The manually assigned outcomes are inputs to this worksheet, not inferred from candidate agreement. An external reviewer should check each contract interpretation, especially precedence between preserved approval and the active cap, then record an independent decision and reviewer identity outside this author-produced file.
