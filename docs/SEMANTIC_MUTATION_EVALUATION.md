# Controlled semantic mutations

The SQLite demonstration candidate has three new explicit test-only fault modes. No generated code is executed, and ordinary target endpoints still cannot select a fault.

| Variant | Mechanism | Independent expected violation | Applicable condition |
| --- | --- | --- | --- |
| `approval_bypasses_cap` | An old approval under `PRESERVE_APPROVAL` skips the new account cap at payment. | A new payout is denied if the existing account ledger plus amount exceeds the active cap, even when approval remains valid. | Preserved old approval and a constructible crossing. |
| `cross_account_cap` | The candidate sums payouts from all accounts under the active policy. | Account `a2` remains payable within its own cap even if `a1` is full. | Two accounts and a constructible independent payout. |
| `recheck_creation_policy` | Payment-time recheck uses the creation policy limit after activation. | Under `RECHECK_ON_PAYMENT`, an old-approved amount above the new limit is denied. | Limit reduction with the distinguishing amount within the active cap. |

The frozen four-config main comparison has 18 applicable mutant/configuration/seed evaluations across the first two mechanisms. `recheck_creation_policy` is inapplicable to the two recheck **increase** configurations: an old-approved amount cannot exceed the larger new limit. A separate, explicitly labelled supplemental reduction configuration exercises this third mechanism. This limitation in the frozen design was retained; the supplemental result is never silently added to the main numerator.

Correct controls yielded zero discrepancies in the measured comparison. Main results and a negative random-seed case are in [ADVERSARIAL_BENCHMARKS.md](ADVERSARIAL_BENCHMARKS.md). The original CTDWS remains useful for its original fault family; its 0/18 on these specifically chosen interaction mutants is a test of a coverage gap, not a claim that the original algorithm generally fails. The interaction order heuristic and generator order had identical detections, traces and operations here, so no scheduling benefit is claimed.
