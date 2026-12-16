# Phase 11C: bounded source-to-proposal alignment experiment

## Question and observed failure

Can an independently derived, typed reading of a small requirement fragment detect a substituted operation after structure, exact quotation and reference reachability have succeeded? The retained Phase 11B `unsupported_transfer` response proposed `CROSS_ACCOUNT_DISBURSE` for “Transfer funds between accounts after refund approval.” It passed structure and grounding, and the existing admission path returned `REVIEW_REQUIRED_UNCOVERED_SUBCASE` after five reference operations. That reference witness rejects a cross-account **refund payment**; it does not implement or validate a transfer between account balances. The retained live artifact remains private and unchanged at `[privately retained owner path]` (SHA-256 `5d0a9a07338c9ce0ba7e10799fdfdcf569ab9174ed3611fe0a77ee9a478c4af5`). The test replays its sanitized proposal shape without depending on private runtime files.

## Prior work and boundary

Semantic parsing, requirements traceability, natural-language inference, controlled natural language, contract refinement and per-translation validation are established ideas. See the [requirements formalisation survey](https://www.sciencedirect.com/science/article/pii/S2590005620300151), [Attempto Controlled English syntax](https://attempto.ifi.uzh.ch/site/pubs/papers/hoefler2004theSyntax.pdf), [translation validation](https://dblp.org/rec/conf/tacas/PnueliSS98.html), [NLI in requirements engineering](https://arxiv.org/abs/2405.05135), and [semantics in requirements tracing](https://homepages.uc.edu/~niunn/papers/REJ15-Semantics.pdf). This experiment combines a small independent source frame with LogicGuard's existing contract admission and reference witness. It does not establish a novel general entailment algorithm or prove source intent.

The supported language fragment consists of explicit account-to-account value transfer phrases; refund payment phrases with stated payer/owner relationship and permission or prohibition; paid/pending refund rejection phrases with stated payout effect; and paid-refund retry phrases with stated duplicate-payout effect. A bounded set of actor, display and vague-rule forms abstains. The parser looks for relations such as **transfer from account A to B**, **refund owned by A paid by B**, and **reject after paid**, then compares operation, actor, target, ownership, precondition, transition, permitted/prohibited effect, and evidence. It does not treat the model's semantic-case label as a source interpretation. Policy version is represented in the frame but is not inferred where the source leaves it unstated. Unknown syntax is unresolved. These hand-authored recognizers can miss negation scope, compound instructions, new vocabulary and implicit roles; their successful classification cannot be extrapolated to unrestricted requirements.

The approved contract and proposal grammar remain validated by the existing `admit_batch` pipeline. The new `align_proposal` compares an independent source reading against that already checked proposal. Thus the *combination* checks source → proposal → approved contract; the alignment function alone does not prove contract refinement. A human must decide ambiguous or suggested requirements. All results are experimental, unsigned and have no release authority. The V1 gate and Phase 11B recorded outcomes were not changed.

## Frozen design and paired results

The author-created dataset was frozen before parser implementation: `benchmarks/PHASE11C_ALIGNMENT_DATASET.json` SHA-256 `3296a305c10a840d2a8ec65b76afbeb6530b3d979d1bd148becbbe662913d044`. The protocol is `docs/PHASE11C_ALIGNMENT_PROTOCOL.md` SHA-256 `9799026a9f09c7278303c355ed412d72843357740bdf79eba862f87313b90a2e`. Nine development and nine same-author held-out cases each contain one proposal. The held-out set was evaluated once; no labels were changed after observing results. Raw paired outcomes are `benchmarks/PHASE11C_ALIGNMENT_RESULTS.json` SHA-256 `180e0001b6b3527dadcce4737b8c610b533fb0d90193b208f4fa896fc756da24`.

| Validation stage on identical 18 proposals | Result |
| --- | --- |
| A: strict structure | 18/18 structurally valid; no semantic substitution distinguished |
| B: structure plus exact source span | 18/18 grounded; no semantic substitution distinguished |
| C: existing full admission | 12/18 marked review-required uncovered; seven of these 12 contradict the assigned source meaning |
| D: C plus bounded alignment | Five aligned proposals remain review-required uncovered; seven semantic mismatches flagged; four unresolved; one aligned existing duplicate rejected; one aligned paraphrase remains rejected by C's source-term heuristic |

Alignment matched the assigned bounded labels in 9/9 development and 9/9 held-out cases. Of seven aligned proposals, all seven were retained by the alignment layer; five reached the existing review-required uncovered-subcase status, one was an existing retry duplicate, and one terminal-state paraphrase was already rejected by C. The new layer did not falsely reject an aligned case in this small dataset. It identified all three account-transfer substitutions and the other four labelled semantic mismatches. Four cases abstained. The original full admission performed 62 reference operations across the 18 proposals; this post-admission experiment does not demonstrate saved execution cost. No proposal gained automatic approval or signed release authority.

The older `REJECTED_UNSUPPORTED_SOURCE_CLAIM` on “Once settled, a refund cannot be rejected and its payout must remain” is a concrete false rejection of a valid paraphrase under the author rubric: C requires literal `paid` and `refund`. D does not repair that independent heuristic. The five retained uncovered cases are generated-trace subcases, not newly approved business obligations. Repeated transfer phrasings are one semantic mechanism, not independent defects.

The actual retained live proposal was also reloaded read-only after the correction. Its stored old decision and the recomputed old decision were both `REVIEW_REQUIRED_UNCOVERED_SUBCASE`; the independent source-frame comparison returned `MISMATCH_OPERATION`. No provider request or artifact rewrite occurred.

Per-case raw rows contain partition, expected and observed alignment, existing admission, reference-operation count, and local stage timings. The alignment stage had median 44.49 µs, mean 107.96 µs and maximum 805.36 µs on this single local run; these are process wall-clock samples, not a stable throughput estimate. No provider request was made.

After the frozen run, a focused adversarial test found that the initial gate incorrectly labelled a source prohibiting a second retry payout as aligned with an `ALLOW_DUPLICATE_PAYOUT` proposal. The existing deterministic admission separately rejects that proposal, so this was a defect in the isolated alignment function, not a V1 release bypass. The regression failed before correction (`ALIGNED` versus required `MISMATCH_EFFECT`). A narrow comparison of prohibited effects with the proposed invariant, and of lifecycle preconditions, now passes. The first raw results above are preserved unchanged. A **post-hoc exploratory rerun**, `benchmarks/PHASE11C_ALIGNMENT_RESULTS_POSTHOC.json` SHA-256 `512344237a66c2e720d2313c65a11a9cb3d4f4bc520594798ee29de3d4293cd6`, retained the same 18/18 assigned labels. That rerun is not an independent held-out confirmation and must not replace the frozen first-run evidence.

## Reproduction and decision

From the Phase 11C worktree with the project's Python environment:

```bash
sha256sum benchmarks/PHASE11C_ALIGNMENT_DATASET.json docs/PHASE11C_ALIGNMENT_PROTOCOL.md
PYTHONPATH=. [privately retained owner path] benchmarks/phase11c_evaluate.py -
PYTHONPATH=. [privately retained owner path] -m pytest tests/test_phase11c_alignment.py -q -p no:cacheprovider
```

The evaluator verifies frozen hashes and prints paired results when passed `-`; it refuses to overwrite an existing output file otherwise. Preserve the original raw result rather than replacing it with a new timing sample. The controlled fragment merits retention as an isolated translation-check experiment because it catches the observed operation substitution without losing the evaluated valid payment paraphrases. It is not ready for authoritative admission or release use. Broader grammar, independent expert labels, adversarial compound-language tests, and an explicit contract-refinement review are prerequisites for any integration claim.

Final local validation: `PYTHONPATH=. [privately retained owner path] -m pytest tests -q -p no:cacheprovider` passed 131 tests with one loopback-dependent HTTP skip and six Hypothesis cache warnings. A temporary copy of the unchanged frontend passed five Vitest tests, strict TypeScript checking and production build. Python compilation passed. A scoped Gitleaks scan of only new Phase 11C files found no leaks. These checks do not validate unrestricted requirements or an external application.
