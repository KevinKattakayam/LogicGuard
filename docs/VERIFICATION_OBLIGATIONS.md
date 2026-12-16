# Verification obligations

The compiler returns stable IDs prefixed by the approved authority hash. Each obligation records related rule IDs, fields, target state, operation vocabulary, expected effect, boundaries, mandatory flag, reason and initial UNRESOLVED status. The nine current obligations are:

| ID suffix | Target | Probe |
| --- | --- | --- |
| pending | PENDING | approval after activation |
| prior_approval | APPROVED | payment after activation |
| retry | PAID | retry after activation |
| rejected | REJECTED | attempted approval after activation |
| aggregate | APPROVED plus PAID | payout crossing active account cap |
| settled | PAID | historical ledger observation |
| ownership | PENDING | other account approval |
| authorization | PENDING | unauthorized role approval |
| positive_amount | empty | zero amount creation |

All are mandatory, including unchanged invariants. Coverage in benchmark output means an interior trace completed, not that the entire rule has been proved. Planner generation may omit aggregate when the required records or actions exceed contract bounds; the obligation remains unresolved. The compiler's status is a starting status; execution records are in benchmark results rather than mutating the approved contract.
