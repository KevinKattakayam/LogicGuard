# Independent business-semantics review packet

**Review status: pending.** This packet was prepared by the project author from the supported synthetic refund contract and the [author-reasoned oracle worksheet](ORACLE_REVIEW_WORKSHEET.md). It does not contain an independent approval. A reviewer should decide from the business requirements and contract clauses before consulting reference or candidate outputs.

Use the [blank independent response form](INDEPENDENT_REVIEW_RESPONSE_FORM.md) to record actual decisions, source clauses and uncertainty for both domains. The V8 in-app local feedback record is advisory and does not establish reviewer independence or contract approval.

## Review question and scope

A merchant reduces the per-refund approval limit and may also reduce the per-account payout cap. Refunds can be created or approved before activation and processed afterward. Decide which policy governs each action, whether old approvals survive, and which invariants must survive any policy change. The supported grammar has one activation boundary, integer minor-unit amounts, refund lifecycle states, account ownership, a payout ledger and retry identity. It does not specify arbitrary merchant workflow hooks or concurrent distributed payments.

Use the following proposed interpretations as **questions**, not assumed answers:

| Clause | Alternatives for reviewer decision | Why it matters |
| --- | --- | --- |
| Pending approval after activation | `ACTIVE_POLICY` versus `CREATION_POLICY` | A pending amount between the two limits may change approval outcome. |
| Prior approval after activation | `PRESERVE_APPROVAL` versus `RECHECK_ON_PAYMENT` | A previously approved refund above the new limit may remain eligible or be denied at payment. |
| Aggregate payout cap | New payouts use the active account cap, including already-settled history in the balance; identify any exception explicitly. | Preserved approval must not silently bypass a separate cap. |
| Terminal states and retries | Rejected stays rejected; paid stays paid and cannot pay twice. | Status changes must not recreate payment eligibility. |
| Ownership and provenance | A refund belongs to one account; authorization and ledger effects must use that account; creation, approval and payment policy versions remain traceable. | A correct total can conceal cross-account or wrong-version behavior. |

The current approved synthetic examples choose active-policy pending approval, preserved prior approval and an active cap for new payouts. These are **author-selected contract assumptions** pending independent review. A reviewer may reject them or identify missing merchant policy. The UI's executable experiments distinguish supported alternatives; they do not establish which alternative the business wants.

## Cases to decide without running the software

All values here are minor units. Old limit/cap: `1000/2000`; new limit/cap: `500/1200`. Unless stated otherwise, start with no refunds and no ledger entries. `X` is policy activation. For each row, record the expected operation decision, final refund state, ledger entries and policy provenance, then explain the governing business clause.

| ID | History and specific question | Author's proposed expectation to challenge |
| --- | --- | --- |
| R1 | Create pending `r1=499`; X; approve. Which limit applies? | Active-policy reading allows approval. |
| R2 | Create pending `r1=500`; X; approve. Is the threshold inclusive? | Active-policy reading allows approval at equality. |
| R3 | Create pending `r1=501`; X; approve. | Active-policy reading denies `APPROVAL_LIMIT`; no ledger change. |
| R4 | Create pending `r1=800`; X; approve under creation-policy interpretation. | Creation-policy reading allows; this conflicts with R3's active-policy reading by design. |
| R5 | Create and approve `r1=800` before X; X; pay under preserved-approval interpretation. | Approval remains valid, subject to active account cap; payout allowed while within cap. |
| R6 | Same as R5 under explicit payment-time recheck. | Payment denied by the new individual limit; existing approval remains recorded. |
| R7 | Settle `r1=1000`; approve `r2=300`; X; pay `r2`. | Deny by active cap: `1000 + 300 > 1200`; historical payout remains and `r2` stays approved. |
| R8 | Settle `r1=1000` and `r2=300` before X; X; make no new payout. | No retroactive deletion or newly fabricated violation solely because `1300 > 1200`. |
| R9 | Settle account `a1` to `1200`; approve and pay `a2=500` after X. | Account `a2` has its own cap; `a1` balance does not consume `a2` capacity. |
| R10 | Pay `r1=500`; X; retry payment of `r1`. | No second ledger entry; paid state and retry identity remain stable. |
| R11 | Reject `r1`; X; attempt approval or payment. | Terminal rejection persists; no payout. |
| R12 | Create `r1=200`, approve before X, pay after X. | Creation/approval provenance old; payout provenance new under preserved approval. |
| R13 | Reverse the individual limit change to `500 → 1000`; create pending `r1=800` before X; X; approve. | Active-policy reading allows under the increased limit; creation-policy reading denies. Confirm the intended rule is symmetric. |
| R14 | Create `r1` owned by `a1`; attempt approval or payout while acting for `a2`. | Deny unauthorized cross-account action and make no ledger entry. Confirm the supported role/ownership model. |
| R15 | Attempt payment of an unknown, pending or already rejected refund. | Deny invalid lifecycle transition without ledger mutation; specify whether an unknown ID and wrong state have distinct reason codes. |

These proposed expectations are not independent ground truth. In particular, the product owner must confirm threshold inclusivity, whether payment-time rechecking is intended, how historical settled amounts affect a reduced cap, and the exact meaning of “preserved approval.” If a requirement is silent, mark it **ambiguous**, not passed.

## Structured independent response

For each case, the reviewer should record: `case_id`, `decision` (`agree`, `contradict`, `ambiguous`, `out_of_scope`), `expected_operation_result`, `expected_state`, `expected_ledger`, `expected_policy_provenance`, `governing_requirement_or_clause`, and `reason`. Record reviewer name/role, date, source materials reviewed, any alternative interpretation, and whether the proposed contract needs revision. Leave software-observation columns blank until expectations are frozen. A signed-off response must be stored separately from this author packet; no response has been received here.

The [oracle worksheet](ORACLE_REVIEW_WORKSHEET.md) contains ten author-derived cases and actual reference/candidate comparisons. Matching implementations are evidence about their behavior, not proof that this packet's proposed semantics are correct.

The separate [V6 subscription packet](V6_SUBSCRIPTION_EXPERIMENT.md#author-created-review-cases) asks analogous policy-owner questions about grace periods, grandfathering, renewal and expiry. That example is reference-only and has no contract approval or signed release evidence. Review of both domains remains pending.
