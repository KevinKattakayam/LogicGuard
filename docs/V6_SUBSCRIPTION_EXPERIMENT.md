# V6 bounded subscription policy comparison

**Experimental, reference-only, unsigned.** This is a second *synthetic policy-analysis domain*, not a second authoritative verifier. The accepted refund workflow and its `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` release scopes remain unchanged. The [frozen protocol](../benchmarks/V6_CROSS_DOMAIN_PROTOCOL.json) was hashed before the V6 evaluator and case results were implemented. All expectations are author-created; independent semantic review is pending.

## Plain-language business proposal

A PLUS subscriber may use `PREMIUM_ACCESS` through the paid-through day and a policy-defined number of grace days. BASIC subscribers never receive that entitlement. A policy change reduces grace from seven days to two. A subscriber created before activation may follow either (a) the **active policy** at each check or (b) the **creation policy** for the life of that subscription. A subscriber created after activation receives the new policy. Both interpretations are displayed; neither is approved here.

Time is an integer day. The paid-through day and grace deadline are inclusive. `CREATE` establishes plan, creation policy and paid-through day (`creation day + term days`). `ACTIVATE` switches the active policy once without rewriting a subscription. `CHECK` returns an entitlement decision and policy provenance. `EXPIRE` changes an ACTIVE subscription to EXPIRED only after its governing deadline; an EXPIRED subscription stays denied until `RENEW`. `RENEW` extends paid-through to `max(previous paid-through, renewal day) + term days` and restores ACTIVE status. Operations require monotonic days. The supported values are grace `0..30`, term `1..365`, and operation day `0..3650`. There is one subscription and one activation per fixed history.

The current evaluator runs **seven fixed histories** twice: once with previous policy values and once with the proposed values. Each operation returns decision, reason, status, plan, paid-through day, active policy, creation policy and governing policy. Both policy snapshots have canonical identities. Its API is authenticated GET `/api/platform/research-cases/subscription` with bounded `previous_grace_days`, `proposed_grace_days` and `existing_rule` parameters. It cannot execute a candidate, sign evidence, approve a contract or call the release gate.

## Author-created review cases

The default is old grace `7`, new grace `2`, paid-through day `10`, activation day `11`. The [frozen register](../benchmarks/V6_CROSS_DOMAIN_PROTOCOL.json) contains exact histories and predicted classifications. An independent policy reviewer should decide **before viewing evaluator output** whether day 12 is eligible, whether day 13 changes for an existing subscriber, whether grandfathering is intended, whether new subscriptions use the new grace, whether BASIC remains excluded, whether renewal resets eligibility, and whether explicit expiry is reversible only through renewal. The current same-author study reports nine of nine register classifications matched, including identical-policy and rejected-missing-interpretation controls. This tests implementation agreement with the authored register, **not** business correctness.

Reviewer response format for each case: `case_id`; `agree / contradict / ambiguous / out_of_scope`; expected decision, status, paid-through day and governing policy; governing requirement or policy source; reason; missing observations; and proposed contract wording. Record reviewer name/role, date, source documents, and whether the semantics should be approved, revised or left unresolved. Store a human response separately; **no independent approval is recorded**. The companion [refund review packet](INDEPENDENT_SEMANTICS_REVIEW_PACKET.md) uses the same distinction.

## Architectural reuse and limits

| Reused unchanged | V6-specific addition | Deliberately not generalized |
| --- | --- | --- |
| Pydantic `StrictModel` validation and canonical identity | Typed membership policy, operation and reference state machine | Refund `TransitionContract` and protected invariants |
| Authenticated FastAPI and read-only Research Lab boundary | One bounded GET projection and seven-case comparison panel | Refund CTDWS planner, SQLite candidate adapter and worker |
| Responsive table, raw-observation disclosure and capability catalog | Membership policy labels and interpretation control | Refund coverage ledger, replay, signed evidence and release gate |

Reusing the approval or gate UI with invented subscription coverage would obscure the authority boundary. A full second-domain assurance adapter would require independently reviewed subscription clauses, a separate candidate implementation, domain-specific obligations and coverage, replay, fixture identity, evidence schema binding and gate regression tests. This V6 exercise establishes that the *advisory policy-comparison and research presentation layers* can represent another typed domain; it does not establish multi-domain release assurance.

## Reproduction and retained result

```bash
(cd benchmarks && sha256sum -c V6_CROSS_DOMAIN_PROTOCOL.sha256)
/tmp/logicguard-judge-venv/bin/python -m scripts.v6_validate_matrix --output /tmp/v6-fresh-result.json
(cd benchmarks/raw && sha256sum -c v6_cross_domain_20261216.sha256)
```

The original [raw engineering result](../benchmarks/raw/v6_cross_domain_20261216.json) reports **9/9** agreement with author-created labels, fresh evaluator JSON agreement, 46 reference operations for the seven primary histories, 5.478 ms measured local execution and 107,750 peak traced Python bytes. A focused post-result review found that repeated `EXPIRE` on an already expired subscription returned the misleading reason `NOT_PAST_DEADLINE`; the state and access decision were correct. The [separate amendment](../benchmarks/V6_POST_RESULT_AMENDMENT_V1.json) records the before/after behavior and binds the unchanged original and [post-fix result](../benchmarks/raw/v6_cross_domain_postfix_20261216.json) to their respective implementation hashes. The post-fix run also matched **9/9**, with 46 primary-history reference operations, 7.013 ms and 107,750 traced bytes. None of the nine frozen histories repeated `EXPIRE`; no frozen protocol or original result was replaced. These single-run time/memory figures are descriptive, not scalability estimates. A rerun should use a new output path; the script refuses overwrite. Missing or unsupported API inputs are rejected rather than converted into semantic findings. Hashes identify bytes, not independent execution authenticity.

The Research Lab panel is a live local *reference simulation* over bounded parameters. It is distinct from retained OARCDA results and from the approved refund run. Its `CHANGED` and `PRESERVED` labels compare two reference outcomes only; they are not PASS or BLOCK.
