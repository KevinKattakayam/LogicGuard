# Semantic witness minimization

The reducer requires a confirmed finding with two fresh matching replays. It keeps the approved contract, candidate identity, fixture and exact semantic fingerprint. It tries bounded chunk deletion, then single deletion, then smaller integer boundary values for CREATE amounts. Every accepted candidate is executed against the independent oracle and SQLite candidate. Activation must remain unique and interior, and preparatory old-policy operations must be accepted. A final two-run replay checks the reduced witness; if this fails, the original confirmed witness is retained.

The fingerprint includes obligation and rule IDs, operation kind, account and refund, expected and observed decisions, target record status and amount, target payout, relevant account ledger total, and policy provenance excluding operation ID. Trace index, trace ID and unrelated records are omitted. This defines an observationally equivalent violation for reduction; it does not prove a common source-code cause. Changing relevant money, recipient, state or policy can change the fingerprint.

Statuses are REDUCED, BUDGET_LIMITED and UNREDUCED. The implementation does not claim global shortest traces or deletion-1-minimality; amount simplification and budget bounds may leave further reductions. Every attempted candidate consumes an execution, and final replay adds two more.
