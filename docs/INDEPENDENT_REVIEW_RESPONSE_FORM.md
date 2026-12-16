# Independent semantics review · blank response form

**Status: awaiting an actual reviewer.** Complete this form from the stated business requirements *before* inspecting LogicGuard's reference or candidate outcomes. The [refund packet](INDEPENDENT_SEMANTICS_REVIEW_PACKET.md) and [subscription semantics](V6_SUBSCRIPTION_EXPERIMENT.md) give the operation histories and author-proposed expectations. Those expectations are prompts to challenge, not ground truth. Keep the completed form separate from this blank template; do not treat V8 local advisory feedback as independent signoff.

## Reviewer and source record

- Reviewer name and organization/role: ______________________________
- Date and time with timezone: ______________________________
- Relationship to project authors: ______________________________
- Business policy documents or clause versions actually reviewed: ______________________________
- Did you inspect implementation or test outputs before deciding? **No / Yes**. If yes, explain: ______________________________
- Overall response: **agree / disagree / uncertain / out of scope**
- May these assumptions be treated as independently reviewed? **Yes / No / only with changes**. This answer does not itself approve a LogicGuard contract or authorize a release.

## Exact interpretation questions

| Question | Alternatives | Reviewer choice and governing clause | Uncertainty or required revision |
| --- | --- | --- | --- |
| Pending refund across activation | `ACTIVE_POLICY` / `CREATION_POLICY` / unresolved | | |
| Prior approval at payment | `PRESERVE_APPROVAL` / `RECHECK_ON_PAYMENT` / unresolved | | |
| New payout after cap reduction | Active account cap includes settled history / other explicit rule / unresolved | | |
| Existing PLUS subscriber after grace reduction | `ACTIVE_POLICY` / `CREATION_POLICY` / unresolved | | |
| Grace deadline | Paid-through day and deadline inclusive / other / unresolved | | |
| Renewal and expiry | Renewal restores active status; expiry otherwise persists / other / unresolved | | |

## Case decisions

For **each** applicable case below, fill `agree`, `contradict`, `ambiguous` or `out_of_scope`; then record the **expected operation response, final state, ledger or paid-through value, policy provenance, source clause and your own reasoning**. A blank cell means *not reviewed*, never agreement. If an author-proposed result is wrong, give the corrected result without changing the frozen test register.

| Case IDs and source | Reviewer classification per case | Independent expected outcomes and reason |
| --- | --- | --- |
| Refund R1–R4: individual approval boundary and pending policy | | |
| Refund R5–R8: preserved approval, recheck, settled history and active cap | | |
| Refund R9–R12: account isolation, duplicate retry, terminal state and provenance | | |
| Refund R13–R15: limit increase, cross-account action and invalid lifecycle | | |
| Subscription `EXISTING_WITHIN_NEW_GRACE`, `EXISTING_OUTSIDE_NEW_GRACE`, `CREATION_POLICY_EXISTING` | | |
| Subscription `NEW_AFTER_ACTIVATION`, `BASIC_PROTECTED`, `RENEWAL_RESTORES_ACCESS`, `EXPLICIT_EXPIRY` | | |
| Subscription controls `IDENTICAL_POLICIES`, `MISSING_INTERPRETATION` | | |

## Resolution

- Requirements still ambiguous or unsupported by the current grammar: ______________________________
- Missing observations needed to adjudicate any case: ______________________________
- Suggested exact contract wording or policy source correction: ______________________________
- Cases requiring a second reviewer or policy owner: ______________________________
- Reviewer signature or documented approval channel, if your organization requires it: ______________________________

An independent response should be attached with its own date and source provenance. LogicGuard's authenticated local reviewer record proves only that a local token possessor submitted advisory text; it does not replace this external semantic review.
