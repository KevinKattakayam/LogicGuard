# V2-B cross-domain semantic assurance: bounded research result

**Authority:** unsigned experimental evidence only. Phase 16, V1 PASS/HOLD/BLOCK, signed release evidence and V2-A's frozen artifacts remain unchanged. The inventory contract, faults, properties and same-author held-out values are author-created synthetic material. No independent external review or production integration occurred.

## Prior work and actual differentiation

The [pre-implementation assessment](V2B_PREIMPLEMENTATION_ASSESSMENT.md) verifies that RESTler already derives stateful API sequences from dependencies ([ICSE 2019](https://www.microsoft.com/en-us/research/publication/restler-stateful-rest-api-fuzzing/)); QuickCheck state-machine testing is established ([Hughes 2010](https://doi.org/10.1007/978-3-642-17685-2_6)); and Makina explicitly composes typed, reusable state-machine models ([JLAMP 148, 2026](https://doi.org/10.1016/j.jlamp.2025.101096)). V2-A separately reviewed specification mutation and independent-property techniques. A typed graph, generated histories, and independent properties are therefore **not** claimed as novel. V2-B tests whether approved-clause provenance, bounded property checks, draft mutation discrimination and unsigned replay evidence can be carried to a second business domain without making refund semantics generic by assertion.

## Domain semantics and implementation boundary

The frozen inventory contract covers two products and two owners, zero initial stock, positive receipt and reservation quantities, confirmation before fulfilment, partial shipments, explicit completion, cancellation or release of *remaining* reserved quantity, shipment retry, and observation. It excludes returns, losses, backorders, policy versions and concurrency. Physical conservation requires `on_hand = received - shipped`; `available = on_hand - outstanding reserved`; terminal states preserve historical shipped effects. The full approved experimental fragment and its assumptions were written in the pre-implementation assessment **before fault outcomes**. It is not a V1 approved contract.

An in-memory [`InventoryReference`](../backend/app/experimental/cross_domain/reference.py) and independently coded [SQLite target](../backend/app/experimental/cross_domain/target.py) implement these rules. The [property checker](../backend/app/experimental/cross_domain/properties.py) imports neither. It independently checks physical conservation, available/reservation accounting, nonnegative stock, shipment idempotence, owner isolation and terminal-state preservation from typed observations. This is implementation separation, not independent semantic authorship: all three use the same author-declared rules. The SQLite target is disposable `:memory:` storage with explicit `BEGIN IMMEDIATE`, commit/rollback and local-only fault controls; it is not a security sandbox or external application.

The shared, bounded [`SemanticObligation`/`ObligationGraph`](../backend/app/experimental/cross_domain/models.py) binds source clause, domain, operation types, entities, dependencies, property checks and witness identity. Its related edges are inspectable planning hints, **not** proof of independence or sound schedule pruning. The generic [trace runner](../backend/app/experimental/cross_domain/runner.py) executes both refund and inventory bindings. Inventory-specific witness templates, reference semantics, target SQL, properties and mutation mappings remain domain-specific. The domain binding required eight new Python modules (621 source lines across `cross_domain`, excluding blank/comment distinctions); this is concrete integration work, not a reuse percentage. The graph has nine executable inventory nodes; the refund binding deduplicates existing plans into one node per existing obligation. There is no automatic semantic transfer.

## Frozen protocol, corrections and evidence

The pre-outcome [protocol](V2B_FROZEN_PROTOCOL.json) SHA-256 is `21ad72d582655e17a16c8184ccf16aadca93a2ede77016ed008d9b60c19c8c57`. Two numeric fixture configurations are development and same-author held-out. It fixes six application fault mechanisms, two shared/reference variants, an observation mutation, six executable draft specification mutations, three selector budgets, seeds 7/19/43, two fresh replay attempts and an unsigned classification rubric. The same-author held-out values are not independent validation. The protocol fixed mechanisms and a classification rubric but **did not explicitly preassign every fault classification**. Its comparison is exploratory rather than a confirmatory detection study; this omission was recorded after outcomes in Amendment V3.

The first runner attempt stopped **before inventory outcomes** on duplicate refund graph-node identities; [the failure record](V2B_INITIAL_RUNNER_FAILURE.md) and its empty stdout are retained. The corrected first [result](../benchmarks/raw/v2b_corrected_first_evaluation.json) has SHA-256 `f79030c39ba08d3ab766c9597fd4b3024fe4a2ee7ef8486243896c1f4b0e1cd7`. After that run, an execution-accounting defect was found: the replay helper ran an additional internal baseline beyond the recorded world and two intended repeats. [Amendment V1](V2B_PROTOCOL_AMENDMENT_V1.json) SHA-256 `6055a4c650359b6ef98c2898885b7c6c00d5e13bb5fb4ce26e5fc244a31de309` led to a separately labelled [corrected replay-accounting result](../benchmarks/raw/v2b_corrected_replay_accounting.json), SHA-256 `e364c4ca0c54ed9131aa90a4d20479ce439ecf8db35551440a2d6d707d2dec85`. [Amendment V2](V2B_PROTOCOL_AMENDMENT_V2.json) SHA-256 `d20a93e0830abbcfc59eee35f9777364cd5abc0b55d63f64f18143fce7a83d28`. It adds the prose semantic-specification hash and reference/target/property/model/planner source hashes in an [evidence-enriched rerun](../benchmarks/raw/v2b_evidence_enriched_rerun.json), SHA-256 `1455372c47e3a2bfdb002eef7e94389876dcaf7e83448f93900ddac8547a9b5e`. All 38 world records, 216 mutation rows, 20 replay classifications and two graph records are identical across the corrected and enriched files. Original artifacts were not overwritten. Costs below use the corrected replay-accounting result; neither amendment is confirmatory.

## V2-A negative-control repair

The original rejected-refund common-mode control still produces `BOUNDED_AGREEMENT` with zero original property violations. A separately versioned property set, [`check_refund_v2`](../backend/app/experimental/cross_domain/refund_terminal.py), derives `REJECTED_TERMINAL` from the approved refund invariant. It marks the authored reopening fault `VIOLATED` and leaves the legitimate `PENDING → REJECTED` transition and correct rejected-terminal witness `SATISFIED`. This post-outcome property addition does not revise V2-A's frozen detection rate or prove specification completeness.

## Inventory world outcomes

There are 18 correct-plan histories: nine obligations in each numeric configuration. **All 18** are bounded agreements with satisfied declared properties. The remaining rows use a plan applicable to the named mechanism. Each mechanism/configuration row below occurs twice, once per numeric configuration; repeated values do not create new mechanisms.

| Controlled world | Actual classification | Independent property result | Distinct interpretation |
| --- | --- | --- | --- |
| Over-reservation | `APPLICATION_DISCREPANCY` 2/2 | Negative capacity | Target fault detected |
| Release original instead of remaining quantity | `APPLICATION_DISCREPANCY` 2/2 | Available accounting | Target fault detected |
| Duplicate shipment on retry | `APPLICATION_DISCREPANCY` 2/2 | Shipment idempotence and accounting | Target fault detected |
| Cross-product stock use | `APPLICATION_DISCREPANCY` 2/2 | Negative product capacity | Target fault detected |
| Cross-owner confirmation | `APPLICATION_DISCREPANCY` 2/2 | Owner isolation | Target fault detected |
| Fulfilment before confirmation | `UNRESOLVED_DISAGREEMENT` 2/2 | Satisfied | Differential sees a response mismatch; available property set cannot attribute it |
| Correct target, release-original reference alternative | `REFERENCE_DISAGREEMENT` 2/2 | Reference violates available accounting | Controlled reference alternative, not a production reference defect |
| Shared release-original target/reference fault | `SHARED_SEMANTIC_VIOLATION` 2/2 | Both violate available accounting | Differential alone has no mismatch |
| Dropped normalized final stock | `OBSERVATION_CONFLICT` 2/2 | Missing required observation | Direct read-only SQLite state disagrees with normalization |
| Shared confirmation-bypass target/reference fault | `BOUNDED_AGREEMENT` 2/2 | Satisfied | **Incorrectly accepted common-mode failure** under these properties |

The shared confirmation-bypass miss is a deliberate negative control: the prose contract requires confirmation before shipment, but the independent property set does not check that transition. This does not invalidate the differential observation; it shows that the property set cannot establish completeness. An additional property would need its own predeclared evaluation.

The corrected evaluation executed 38 first-pass inventory histories and 168 first-pass candidate operations. Twenty noncorrect world instances received exactly two fresh replays each, adding 40 histories and 180 candidate operations; all 20 two-replay groups matched their original response, property and final-stock effects. This is application-level fresh-state replay, not arbitrary schedule replay. The first result had an extra baseline execution per replay group and is retained only as historical evidence.

## Post-outcome compound-history follow-up

The frozen pool split partial-release and retry witnesses and omitted a combined sequence. [Amendment V3](V2B_PROTOCOL_AMENDMENT_V3.json), SHA-256 `378d0ce94bfda2ec3bfd9c5a7d6beae6f8f05f83ecde20510c15f249d87a695b`, declared a seven-operation `RECEIVE → RESERVE → CONFIRM → FULFILL → RETRY → CANCEL → OBSERVE` follow-up and expected outcomes **before** executing it. The [separate exploratory artifact](../benchmarks/raw/v2b_exploratory_compound.json), SHA-256 `e2d2155b3b2a6d803c3d7c728021d4151f60759ad73a649a49fed3cdf7882021`, records six rows across two numerical configurations: correct controls were 2/2 bounded agreements; duplicate-retry and release-original faults were each 2/2 application discrepancies; all six two-attempt replay groups confirmed the relevant effects. The q=8 correct final stock was on-hand 4, available 4, shipped 4 after cancellation; the duplicate-retry fault shipped 8, while the release-original fault reported available 8. These results are not pooled into frozen selector or fault rates.

## Mutation transfer and selector comparison

Six typed inventory mutation alternatives were executable in two numeric configurations: 12 operator/configuration pairs. A required-property omission is `INVALID_MUTATION`; a policy-version-scope alternative is `UNSUPPORTED_MUTATION` because the inventory grammar has no policy versions. These two controls were checked in focused tests, outside the frozen six-mutation selector matrix. A surviving mutation is never called globally equivalent. The shared pool has nine histories per configuration. The directed selector receives the declared mutated **clause identity**; generic selectors receive the same history pool and budget but do not use that identity. This information asymmetry limits comparative claims.

| History cap | Selector | Distinguished / runs | Histories used | Reference operations |
| ---: | --- | ---: | ---: | ---: |
| 1 | Fixed order | 0 / 12 | 12 | 36 |
| 1 | Sorted bounded prefix | 1 / 12 | 12 | 54 |
| 1 | Seeded random, three seeds | 6 / 36 | 36 | 180 |
| 1 | Declared-obligation directed | 12 / 12 | 12 | 56 |
| 3 | Fixed order | 4 / 12 | 34 | 158 |
| 3 | Sorted bounded prefix | 5 / 12 | 32 | 149 |
| 3 | Seeded random, three seeds | 16 / 36 | 92 | 436 |
| 3 | Declared-obligation directed | 12 / 12 | 12 | 56 |
| 8 | Fixed order | 12 / 12 | 58 | 248 |
| 8 | Sorted bounded prefix | 12 / 12 | 54 | 242 |
| 8 | Seeded random, three seeds | 36 / 36 | 148 | 676 |
| 8 | Declared-obligation directed | 12 / 12 | 12 | 56 |

These are reference-simulation operations for **specification discrimination**, separate from candidate execution and application fault detection. The sorted method explores only a finite prefix; it is not exhaustive over all histories. At cap eight, every method distinguishes all applicable alternatives. Thus the clause-informed method helps in this small, constructed pool at low budgets but does not establish general selector superiority or semantic transfer.

## Cost, security and research decision

In the corrected run, control execution took 0.0156 s, fault execution 0.0172 s, mutation simulation 0.0673 s, replay 0.0354 s, total wall time 0.1644 s, peak RSS 46,575,616 bytes (Linux `ru_maxrss`). The enriched rerun has its own timing; these tiny single-process measurements are not scalability results. There were 514 mutation-history simulations and 2,347 reference operations across all budgets and repeated seeds. No real HTTP, concurrent execution, external model, paid resource or production service was used.

**Decision:** retain the typed obligation binding and generic runner as experimental infrastructure, but revise claims about semantic portability. Reusable trace/evidence structure was demonstrated; inventory meaning, properties, reference, target, mutation mapping and witness templates required substantial new domain code and human interpretation. The property layer caught one authored common-mode inventory fault and missed another. No inventory or V2-A evidence may authorize V1 release. Do not begin cross-domain product integration or claim universal domain portability on this evidence.

## Reproduction

From the isolated V2-B worktree, using the Phase 16 host Python environment:

```bash
sha256sum -c docs/V2B_FROZEN_PROTOCOL.sha256 docs/V2B_PROTOCOL_AMENDMENT_V1.sha256 docs/V2B_PROTOCOL_AMENDMENT_V2.sha256 docs/V2B_PROTOCOL_AMENDMENT_V3.sha256
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] -m pytest -q -p no:cacheprovider
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] scripts/v2b_cross_domain_experiment.py > /tmp/v2b-local-reproduction.json
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] scripts/v2b_exploratory_compound.py > /tmp/v2b-compound-reproduction.json
```

Compare classifications and identities, not timing or output hashes. The runner checks frozen protocol and amendment hashes. Reviewers should report any disagreement without editing preserved raw results.
