# Experimental AI-guided semantic obligation discovery

Phase 11A adds an **unsigned, developer-only** proposal path. It does not change `BASE_TRANSITION_V1`, `ENHANCED_INTERACTION_V2`, contract approval, authentication, production routes, signing or release decisions. An AI response is an untrusted declarative suggestion. The approved refund contract and independent reference model determine supported semantics and expected business effects. Human review is still required before any uncovered subcase becomes a maintained verification requirement.

This is a proposed integration of established LLM suggestion, grounding, model-based testing and bounded reference execution techniques. Its usefulness beyond ordinary test generation is an open research question. No live LLM inference was authorized or performed in Phase 11A.

## Admission and evidence

The version 1 `ObligationProposal` schema contains an identity, exact requirement spans, approved clause references, operation types, lifecycle precondition, policy/account/refund relationships, optional minor-unit amount, invariant, required observation categories, claimed gap, claimed expected reason and explicit assumptions. It forbids extra fields and accepts at most eight proposals in a 20,000-byte response. Strings and numerical values are bounded. The text fields are never executed as code, SQL or shell instructions.

The deterministic pipeline returns a machine-readable decision for each proposal:

| Stage | Check | Conservative outcome |
| --- | --- | --- |
| A | Strict schema and batch bounds | `REJECTED_STRUCTURE` |
| B | Request identity and exact source offsets/quotes | `REJECTED_SOURCE_IDENTITY`, `REJECTED_UNGROUNDED` |
| C | Supported operation, case, relationship, clauses, observations and instruction text | `REJECTED_UNSUPPORTED_GRAMMAR`, `REJECTED_SEMANTIC_MISMATCH`, `REJECTED_UNSAFE_INSTRUCTION` |
| D | Explicit source support, source instructions, approved intent and unsupported requirements | contradiction, unsupported or clarification result |
| E | Existing base, interaction and concurrent obligations; actual generated traces; prior proposals | rediscovery, irrelevant or duplicate result |
| F | Integer-minor-unit construction and lifecycle reachability | `REJECTED_INFEASIBLE` or `UNRESOLVED_BOUNDS` |
| G | Independent reference execution or executable intent disambiguation | expected operation and ledger effects; unresolved when no distinction exists |
| H–I | Generator gap and human decision | `REVIEW_REQUIRED_UNCOVERED_SUBCASE` or clarification |

`existing_obligation_ids` identifies compiled or generated work, **not measured execution coverage**. A proposal is a new subcase only if the bounded generated traces lack the relevant operation relationship. This does not decide semantic equivalence in general. The optional `prior_cases` input catches canonical repeats across separately supplied proposal batches; no production proposal database was added.

The current executable subcases are deliberately narrow: a different account attempts to disburse an already approved refund after activation, and a reject attempt follows a settled payout across activation. For the checked-in approved contract, the reference model returns `ACCOUNT_MISMATCH` with no payout in the first case; it returns `INVALID_STATE` while retaining the 500,000-minor-unit ledger entry in the second. An AI claim of `PAID` for the first case is recorded as a mismatch and never used as the oracle. These are uncovered **generated-trace subcases**, not independently validated new business requirements. Other cases are recognized as rediscoveries, ambiguity, contradiction, unsupported semantics, potential new intent or irrelevant content. No unsupported concurrent executor was introduced.

For a pending-policy interpretation ambiguity, the existing intent analyzer and executable distinguishing experiment are reused. An experiment presents differing supported outcomes; it cannot select an interpretation or approve a contract. A suggested new rule receives `CLARIFICATION_REQUIRED_MISSING_REQUIREMENT`, even when its source quote is exact.

## Frozen synthetic evaluation

The [dataset and rubric](../benchmarks/PHASE11A_DATASET.json) were manually labelled and SHA-256 frozen **before** scripted-provider evaluation. It has six development and eight same-author held-out cases. The scripted responses are authored examples, **not runtime LLM output**. The deterministic baseline declares nine base, three interaction and six concurrent obligation categories; declaration is not execution coverage. The scripted comparison retains the same raw proposals through these views:

| View | Observed count | Interpretation |
| --- | ---: | --- |
| Ordinary structured scripted output | 14 proposals | No semantic admission |
| Structural parsing | 14 | Typed syntax alone does not establish support |
| Exact source grounding | 13 | One fabricated quote rejected |
| Full admission, review-required uncovered subcase | 4 proposals, **2 distinct semantic cases** | No automatic authority |
| Preassigned case-label agreement | 14/14 cases | Same-author scripted regression, **not LLM accuracy** |

The final [raw result](../benchmarks/raw/phase11a_scripted_final_schema.json) preserves every proposal, decision, reference observation and preassigned label. Earlier separately named runs remain retained. The cases include redundancy, a paraphrased duplicate, ambiguity, contradiction, unsupported operation, infeasible approval state, irrelevant output, an appropriate empty response and an incorrect claimed financial outcome. No external model was sampled, so RQ1 and RQ4 effectiveness against ordinary LLM generation remain unanswered. The apparent filter benefit measures this authored input population only. Human or independently authored review remains pending.

The dataset and labels stayed fixed, but instruction filtering and generated-trace inspection were refined after the first scripted result was inspected. The final held-out result is therefore **exploratory**, not a confirmatory estimate of generalization. The earlier raw results remain in `benchmarks/raw/` and their hashes in `benchmarks/PHASE11A_RESULTS.sha256`.

## Reproduction and developer CLI

From the Phase 11A worktree, with Python importing this checkout:

```bash
sha256sum -c benchmarks/PHASE11A_DATASET.sha256
[privately retained owner path] -m benchmarks.phase11a_evaluate --output /tmp/phase11a-scripted-reproduction.json
[privately retained owner path] -m scripts.logicguard_discovery examples/ambiguous_change_request.json examples/approved_contract.json --offline
[privately retained owner path] -m scripts.logicguard_discovery examples/ambiguous_change_request.json examples/approved_contract.json --scripted-response examples/experimental_obligation_response.json
```

The CLI prints existing declared obligations and detailed experimental admission evidence. `--offline` proposes nothing and makes no network request. `--scripted-response` reads only the supplied local synthetic response; it is never labelled as live inference. Neither mode mutates approval or release state.

Final local checks: **111 backend tests passed**, including the loopback HTTP integration test; **five frontend tests passed**; TypeScript checking and the Vite production build succeeded. Phase 10D raw-result hashes and the Phase 11A dataset/result hashes verified. The focused discovery regressions cover malformed and oversized output, invalid source spans, unsupported operations, invented policy relationships, contradictory requirements, infeasible amounts, instruction-like text, incorrect model-claimed effects and provider failures. The final scripted evaluation used approximately 0.11 seconds of local process time and reached 35,040 KiB peak resident memory; these are local validation costs, not live inference latency.

## Optional hosted-provider setup: **not executed**

The existing OpenAI-compatible `APIProvider` is reused. The owner must first provide **separate explicit authorization** naming the hosted provider, exact model, synthetic input, maximum request count and spending limit. Configure the provider's own spending cap; the client cannot guarantee a monetary ceiling. Use a trusted complete HTTPS chat-completions endpoint. Do not store a key in the repository, `.env`, command line, shell history or a screenshot:

```bash
export LOGICGUARD_LLM_URL='https://OWNER_APPROVED_HOST/v1/chat/completions'
export LOGICGUARD_LLM_MODEL='OWNER_APPROVED_MODEL'
read -r -s -p 'Provider API key: ' LOGICGUARD_LLM_API_KEY; printf '\n'
export LOGICGUARD_LLM_API_KEY
# Only after separate owner authorization:
[privately retained owner path] -m scripts.logicguard_discovery examples/ambiguous_change_request.json examples/approved_contract.json --live --owner-approved > /tmp/logicguard-phase11a-live-local.json
unset LOGICGUARD_LLM_API_KEY
```

That Phase 11A CLI mode makes at most **one HTTP attempt** (`retries=0`), with an eight-second timeout, 20,000-byte input and response caps and `max_tokens=1600`. The response is still subjected to the same deterministic admission pipeline. Inspect the local report's individual rejection codes and `generation_mode`; do not publish an unsanitized response. The client rejects redirects and unsafe literal/local URLs, but does not pin DNS resolution for a hostname; use only a trusted provider endpoint. Phase 11A had no live provider result. The offline demonstration remains complete without credentials.

## Phase 11B live research result

The later [Phase 11B report](PHASE11B_LIVE_EVALUATION.md) records the actual owner-run Gemini study, including three smoke attempts, all fourteen frozen cases, rejected and failed responses, token and latency measurements, an author-identified false semantic admission, and a narrow post-run contradiction-order correction. Its schema-guided prompt includes deterministic case signatures, so its results cannot establish independent, unguided obligation discovery. The private runtime artifacts remain outside Git; the checked-in SHA-256 manifest and sanitized examples support local inspection. This result does not change approved intent or the authoritative V1 release scopes.

## Boundaries and limitations

Source span matching proves only that text was supplied, not that an interpretation follows from it. The accepted templates cover two narrow sequential subcases; arbitrary obligations, external applications, general semantic equivalence and new policy rules are unsupported. Reachability uses the approved reference model and declared action bounds, so its conclusions share the reference model's oracle assumptions. Scripted outputs and same-author held-out labels cannot establish real model usefulness. Experimental results are unsigned and cannot authorize a V1 release. The local subprocess and test harness are not security sandboxes for untrusted applications.
