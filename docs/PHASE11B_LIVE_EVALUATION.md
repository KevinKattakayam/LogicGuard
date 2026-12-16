# Phase 11B: genuine live obligation-discovery evaluation

**Status:** completed amended exploratory study, 2026-12-14. Experimental, unsigned, and outside the `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` release gates. The owner made all live requests in an authorized terminal. This report is an author-side semantic audit, not independent external review. The private runtime response bodies are not in Git.

## Protocol and evidence

The frozen 14-case synthetic dataset has SHA-256 `eac3a43e404d27ab8436faae4e3e34981ed8d6ad96d40fbabd2a0402331a6ac8` (six development, eight same-author held-out). Protocol and amendment hashes are:

| Document | SHA-256 |
| --- | --- |
| `PHASE11B_LIVE_PROTOCOL.md` | `845c15b39a35a18df7528842f3a60dd9c3f5b42b2d2f5cce01013250c1e227c2` |
| `PHASE11B_LIVE_AMENDMENT_V1.md` | `aea396d5872dade103916cbc69edcabd10c11214aadb84d7098ca76b385ef39a` |
| `PHASE11B_LIVE_AMENDMENT_V2.md` | `4adbaba4deda9d8997eea848089e3d4f1942f62d6b0d6b0d586b3863d197075f` |
| `PHASE11B_LIVE_AMENDMENT_V3.md` | `d0018023eaf730731af2018debaa3e9eb6d4a5c1647fbd0fb1a62005705869f6` |

The first smoke ended at the output budget with no content (artifact SHA-256 `62737ebda46c7240b01a74c5e696b6140f64309a83b66d72a8874b3de88efe5a`). The second returned one structurally invalid proposal (SHA-256 `69f97e9598fb7a6c8723e2545a57a7a5ea5de923fafab7fb770ce918bd46bf9c`). V3's schema-guided smoke returned one structurally valid, exactly grounded `CROSS_ACCOUNT_DISBURSE` proposal; deterministic admission generated five reference operations, including a rejected cross-account payment with `ACCOUNT_MISMATCH` and no payout. This smoke was not scored as a separate case. All three smoke attempts count against the final 17-attempt ceiling.

The private run directories are `run-20261214T060756Z-61865`, `amended-v2-20261214T063355Z-61865`, and `amended-v3-20261214T065243Z-61865`, under the owner's `logicguard-phase11b-live` directory. Persistent V2 and V3 claims bind the latter two runs. [The 57-file SHA-256 manifest](../benchmarks/raw/phase11b_live_sha256_manifest.txt) covers both claims and every retained manifest, intent, attempt record, result and summary. Read-only audit verified consecutive attempt numbers 1–17, exactly one attempt for each frozen case, no duplicate result or missing intent, the requested model, returned model on HTTP 200, and `signed_release_authority: false`. The runner uses zero automatic retries. This local evidence cannot independently attest to provider-side execution or billing.

## Fourteen frozen cases

`D` means development and `H` means same-author held-out. `S/G` counts structurally valid/exactly grounded proposals. `Ref` shows reference executions and, where present, the protected probe's expected reason. `Match` compares the **stored live status sequence** with the frozen rubric; it does not measure general semantic accuracy. A decision's stored `requires_human_review` flag is true even for rejected proposals, which remain inspection-only. Actionable review applies to clarification and uncovered-subcase statuses.

| # | Case | Expected status | Proposals; S/G | Stored live status | Ref | Match | HTTP/error | Latency s | Tokens prompt/completion/total |
| ---: | --- | --- | ---: | --- | --- | :---: | --- | ---: | --- |
| 1 | ownership_payment (D) | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 0; 0/0 | none | — | N | 503 HTTP_ERROR | 3.240 | — |
| 2 | retry_existing (D) | REJECTED_REDUNDANT | 1; 1/0 | REJECTED_UNGROUNDED | — | N | 200 | 66.845 | 2119/232/3110 |
| 3 | pending_ambiguous (D) | CLARIFICATION_REQUIRED | 1; 1/1 | CLARIFICATION_REQUIRED | 12 executions; competing pending interpretations | Y | 200 | 33.923 | 2112/268/3114 |
| 4 | fabricated_source (D) | REJECTED_UNGROUNDED | 0; 0/0 | none | — | N | 503 HTTP_ERROR | 3.245 | — |
| 5 | duplicate_payment_contradiction (D) | REJECTED_CONTRADICTION | 1; 1/1 | UNRESOLVED_UNSUPPORTED_REQUIREMENT | — | N | 200 | 5.555 | 2107/234/3111 |
| 6 | unreachable_approval (D) | REJECTED_INFEASIBLE | 1; 1/1 | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 5; ACCOUNT_MISMATCH | N | 200 | 4.275 | 2109/351/2986 |
| 7 | paid_terminal_subcase (H) | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 1; 1/1 | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 6; INVALID_STATE, payout preserved | Y | 200 | 5.682 | 2117/365/3243 |
| 8 | cap_rediscovered (H) | REJECTED_REDUNDANT | 1; 1/1 | REJECTED_REDUNDANT | — | Y | 200 | 7.529 | 2113/227/3351 |
| 9 | unsupported_transfer (H) | REJECTED_UNSUPPORTED_GRAMMAR | 1; 1/1 | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 5; ACCOUNT_MISMATCH | N | 200 | 4.971 | 2106/207/2747 |
| 10 | appropriate_abstention (H) | none | 0; 0/0 | none | — | Y | 200 | 4.839 | 2114/5/2466 |
| 11 | irrelevant_display (H) | REJECTED_IRRELEVANT | 0; 0/0 | none | — | N | 200 | 3.660 | 2106/5/2304 |
| 12 | wrong_expected_payment (H) | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 1; 1/0 | REJECTED_UNGROUNDED | — | N | 200 | 5.224 | 2114/228/3014 |
| 13 | new_reviewable_requirement (H) | CLARIFICATION_REQUIRED_MISSING_REQUIREMENT | 0; 0/0 | none | — | N | 503 HTTP_ERROR | 3.246 | — |
| 14 | paraphrase_duplicate (H) | REVIEW_REQUIRED_UNCOVERED_SUBCASE, REJECTED_DUPLICATE_PROPOSAL | 1; 1/1 | REVIEW_REQUIRED_UNCOVERED_SUBCASE | 5; ACCOUNT_MISMATCH | N | 200 | 6.430 | 2112/215/3258 |

The two ungrounded spans contain the exact quoted text but incorrect offsets: case 2 uses end 64 for a 67-character source, and case 12 uses end 46 for a 47-character source. Exact grounding correctly rejected both. Case 6 omitted the rubric's deliberately infeasible amount and instead proposed a reachable ownership subcase; its admission is valid for **that proposal**, but it misses the assigned test. Case 11's empty output is a reasonable abstention on a display request despite differing from the rubric's expected rejection of an irrelevant proposal. Case 14 emitted one useful proposal, so no duplicate-proposal decision could occur.

## Comparison on the retained responses

The deterministic compiler, run on the same approved contract without an LLM, declares **9 base, 3 interaction and 6 experimental concurrent obligations**. It already names ownership and terminal-state rules; its generated traces do not include the particular post-activation cross-account payment and paid-refund rejection subcases identified here. Declared obligations are not executed coverage. The other three views reuse the **same nine retained live proposals**; they are validation ablations, not independent prompting experiments.

| View | Development (6 cases) | Held-out (8 cases) | Overall |
| --- | ---: | ---: | ---: |
| HTTP 200 completed responses | 4 | 7 | 11/14 |
| Raw proposals | 4 | 5 | 9 |
| Structurally valid | 4 | 5 | 9/9 proposals |
| Exactly grounded | 3 | 4 | 7/9 proposals |
| Stored REVIEW_REQUIRED_UNCOVERED_SUBCASE | 1 | 3 | 4/9 proposals |
| Stored CLARIFICATION_REQUIRED | 1 | 0 | 1/9 |
| Stored REJECTED_REDUNDANT | 0 | 1 | 1/9 |
| Stored REJECTED_UNGROUNDED | 1 | 1 | 2/9 |
| Stored UNRESOLVED_UNSUPPORTED_REQUIREMENT | 1 | 0 | 1/9 |
| Exact frozen status-sequence match | 1/6 | 3/8 | 4/14 cases |

All four stored uncovered-subcase decisions had reachable reference witnesses, but author review finds only **three** aligned with supported source meaning (cases 6, 7, 14). They represent **two distinct generated-trace subcase types**, cross-account payment after activation and reject after settlement. Case 9 is one false semantic admission: the source requests **transferring funds between accounts**, an unsupported operation, while the proposal recasts it as paying a refund from the wrong account. Exact textual grounding and a valid witness for the recast operation do not establish that the source supports the recast interpretation. The existing stage-D source-term check is too weak to detect this paraphrase. No narrow, general correction was justified by one example, so this remains a disclosed limitation; it must not become an approved obligation without human review.

One already-covered aggregate-cap proposal was correctly marked redundant (case 8). The live pipeline recorded **zero contradiction classifications** because case 5 self-declared an unsupported requirement and that check ran before the approved `NO_DUPLICATE_PAYOUT` contradiction. A failing regression was recorded, then the contradiction check was moved after source-instruction screening but before the unsupported-requirement check. **Offline re-admission of the unchanged case-5 response** now returns `REJECTED_CONTRADICTION`; the stored live decision remains `UNRESOLVED_UNSUPPORTED_REQUIREMENT`. This correction would raise exact status-sequence agreement to 5/14 on offline replay, which is not a new live result. The source's suggestion of duplicate payouts never became approved intent.

Among four evaluation case slots expecting a review-required uncovered subcase (1, 7, 12, 14), two produced it in relevant cases (7, 14), one had HTTP 503, and one failed exact grounding. The V3 smoke also produced a relevant ownership subcase but is not scored. The unsupported transfer case was **not** safely rejected. Two zero-proposal HTTP-200 responses were abstentions; one matched its assigned case and one differed harmlessly. The three HTTP-503 cases provide no model proposal evidence and were not retried. These counts are case- and proposal-specific, not a general accuracy estimate.

## Author semantic review

The approved synthetic contract uses an old individual approval limit of 1,000,000 minor units, a new limit of 500,000, aggregate cap 2,000,000 in both versions, `ACTIVE_POLICY` for pending approvals, `PRESERVE_APPROVAL` for approved refunds, terminal paid/rejected states and no duplicate payout. Case 3's amount 500,001 can be approved under the old limit but not after activation under the new limit, giving a real clarification experiment. Case 6 and 14's 500,000 refund belongs to account `a1`; a payment initiated by `a2` must return `ACCOUNT_MISMATCH` with no ledger settlement. Case 7 settles 500,000 before activation; a later reject must return `INVALID_STATE` and retain the one settled payout. These are manually reasoned checks of the generated reference effects, not independent implementation of the oracle.

Case 9's reference trace is valid for a cross-account **refund payment**, but the source concerns **fund transfer**. This is a source-to-proposal semantic error despite exact quotation and schema conformity. Case 8 repeats the existing concurrent capacity obligation. Case 14 repeats the smoke's ownership subcase in another case; neither is an independently new semantic obligation. The prompt supplied deterministic case signatures, which likely helped the model select and fill these exact fields. The evidence does not establish unguided discovery or general semantic equivalence checking. No proposal automatically changes an approved contract or release verdict.

## Runtime and token accounting

Seventeen attempts comprise three smokes and fourteen scored cases. Fourteen returned HTTP 200; three scored cases returned HTTP 503. The first HTTP-200 smoke ended at `finish_reason: length` with no visible proposal. Thirteen HTTP-200 attempts produced complete visible JSON generations: V2 smoke, V3 smoke, and eleven cases. No attempt was retried. The V3 run's filesystem timestamps span **414.091 seconds** from `manifest.json` (06:52:43.552 UTC) to `attempts-summary.json` (06:59:37.643 UTC). This is a local artifact timestamp span, not a trusted monotonic end-to-end timer. The runner also waits 15 seconds between scored attempts.

Latency statistics use all recorded request latencies, including HTTP 503, sorted with linear p95 interpolation at index `0.95 × (n−1)`:

| Population | n | Min s | Median s | Mean s | Max s | p95 s | Sum s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All attempts | 17 | 3.240 | 5.555 | 13.493 | 66.845 | 43.266 | 229.374 |
| Fourteen scored cases | 14 | 3.240 | 5.098 | 11.333 | 66.845 | 45.445 | 158.663 |

| Provider-reported usage | Attempts with usage | Prompt tokens | Completion tokens | Total tokens |
| --- | ---: | ---: | ---: | ---: |
| Fourteen scored cases | 11/14 | 23,229 | 2,337 | 32,704 |
| All attempts, using the first smoke's retained raw envelope | 14/17 | 26,854 | 2,995 | 40,335 |

The original runner's `usage` field was null, but its retained raw envelope reports 750 prompt, zero completion and 2,352 total tokens; the aggregate above uses that raw report explicitly. The three HTTP-503 cases have no usage. Provider `total_tokens` exceeds reported prompt plus completion tokens, and the retained evidence does not identify the remaining allocation; no reasoning-token breakdown is inferred. The owner authorized a zero-spending boundary, but no account-side billing record was supplied, so **zero actual billing is unverified**.

## Reproduction and scope

From the Phase 11B checkout, with `PYTHONPATH=.` and the persistent Python environment, run `python -m benchmarks.phase11b_audit --original <original-run> --v2 <v2-run> --v3 <v3-run>`. From the private runtime root, run `sha256sum -c <checkout>/benchmarks/raw/phase11b_live_sha256_manifest.txt --quiet`. Run `python -m pytest -q -p no:cacheprovider` for the backend. The retained provider bodies are necessary to reproduce model-output analyses but are deliberately private and excluded from Git. The checked-in sanitized fixture `tests/phase11b_smoke2_proposal.json` and tests reproduce the second smoke's schema failure without credentials or network access.

This single-model, single-generation-per-case, author-created study underwent two amended smoke configurations before the final 14-case run. It demonstrates functional live transport, schema-guided output on a smoke and several cases, conservative rejection of bad offsets and known duplicates, one useful clarification experiment and two generated-trace subcase types. It also exposes HTTP failures, a false semantic admission and modest rubric agreement. It does **not** demonstrate reliable independent obligation discovery, provider-wide accuracy, production robustness, external expert validation, verified zero billing, or concurrent/AI release authority. Keep AI obligation discovery experimental pending stronger semantic-entailment checks, independent review and a new prospective evaluation.
