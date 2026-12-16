# Supported contract semantics

Schema version 1 requires distinct old/new versions, one clause each for pending, approved, completed, rejected and aggregate, four core invariants, fixture identity, bounds and an approval matching the authority hash.

Pending: `ACTIVE_POLICY` checks the policy active at approval; `CREATION_POLICY` checks creation policy. Approved: `PRESERVE_APPROVAL` keeps prior approval valid at payment; `RECHECK_ON_PAYMENT` also checks active approval limit at payment. Completed: `SETTLED_AND_IDEMPOTENT`; rejected: `TERMINAL`; aggregate: `ACTIVE_CAP_NEW_PAYOUTS`. Historical payouts stay settled when a cap falls. New payouts are denied when settled account total plus proposed amount exceeds active cap. No reopening is supported.

States: PENDING, APPROVED, REJECTED, PAID. Operations: CREATE, APPROVE, REJECT, DISBURSE, RETRY, ACTIVATE, OBSERVE. Refund and operation IDs are unique per fixture. Account ownership is enforced. Configured approver roles may approve or reject. Payment means a ledger insert; no processor is called. Money is positive integer minor units. No semantic observation fields are normalized away.

Validation covers enumerated rules, missing and duplicate clauses, version chain, approval identity, required invariants and the explicit `NO_PAYMENT_RECHECK` conflict. It does not synthesize generalized contradictions. Pydantic rejects malformed schema and operations. Incomplete or unapproved contracts cannot instantiate execution components.

The Phase 2 analyzer compares approval limits, aggregate caps and approver-role tuples. Role changes are flagged for review. It records all five declared transition rules and does not infer unspecified alternative semantics. The planner's obligations are scoped to this grammar; no general policy language or multi-activation semantics are supported.

Phase 4 proposals may vary only pending and previously approved transition clauses. Policy values and identities come from authoritative PolicySnapshot objects. The aggregate grammar still permits only active cap semantics for new payouts; retrospective invalidation of settled history and terminal reopening remain unsupported. A text span is evidence of wording, not approval. Draft simulations do not become release authority. Approval requires an explicit reviewer event and binds source, policy, selected hypothesis and contract identities.
