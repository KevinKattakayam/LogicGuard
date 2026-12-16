# Matched synthetic selection and oracle comparison

**Unsigned research, not release assurance.** The [frozen protocol](../benchmarks/OARCDA_MATCHED_PROTOCOL.json) has SHA-256 `7f963202cc402af19963e4378fa3ae1c540294673e7e9376ac378d68534c05e8`. It reuses the author-created V2-C refund and inventory contracts, 20 authored case types, two configurations per domain, finite typed-history pools and the existing four-world executor. The same-author held-out values are not independently authored defects. No production accuracy or statistical significance is inferred.

The first runner attempt stopped before publishing results because in-memory tuple findings were compared with list case metadata. A corrected attempt then published [first raw results](../benchmarks/raw/logicguard-oarcda-matched-v1-20261215/comparison.json), but inspection found that four change-coverage gaps had been marked `NO_DEFECT` by a second tuple/list comparison. Hypothesis's seed was also attached to the outer wrapper rather than its generated test, so its first schedules were not reproducible. The [post-result amendment](../benchmarks/OARCDA_MATCHED_AMENDMENT_V1.json), SHA-256 `a06a0bab40470acc5be55d7c5c8ec372d2f49eb40d669238502e1fbca51cdd88`, records both corrections. The original results remain intact. All tables below use the separately retained [corrected comparison](../benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215/comparison.json). The original frozen case register, target code, contracts and oracle source were not changed.

## Experiment A: history selection under one evaluator

Six selectors saw the same finite domain-specific typed-history pool and public witness family. None saw the injected fault identity. Every selected history ran the same existing four-world `run_case`. The four target-fault case types across two configurations are **eight authored fault/configuration runs**; the two expected-change control types across two configurations are **four controls**. Hypothesis and seeded random each used three seeds, giving 24 positive and 12 control *seed-runs*; these are not independent faults or controls. The Hypothesis `RuleBasedStateMachine` samples eight schedules and uses its final schedule without seeing target outcomes. It schedules predeclared business histories; it does **not** synthesize business operations freely. Schedule generation time is retained separately.

| Selector, history budget 3 | Target-fault finding recognized | Authorized change recognized | Histories executed | Candidate operations |
| --- | ---: | ---: | ---: | ---: |
| Fixed relevant plans | 8/8 | 4/4 | 20 | 144 |
| Seeded random | 10/24 seed-runs | 6/12 seed-runs | 92 | 744 |
| Hypothesis stateful pool | 18/24 seed-runs | 10/12 seed-runs | 78 | 552 |
| Bounded pool order | 5/8 | 2/4 | 33 | 292 |
| Obligation-directed | 6/8 | 4/4 | 26 | 240 |
| Delta-directed | 6/8 | 4/4 | 20 | 164 |

Reference-operation counts equal candidate-operation counts for this four-world runner. At budget six, all selectors recognized all applicable target-fault *runs*: fixed 8/8 with 144 candidate operations, bounded pool 8/8 with 352, obligation-directed 8/8 with 262, delta-directed 8/8 with 186, seeded random 24/24 with 1,032 and Hypothesis pool 24/24 with 640. Their control denominators differ in the same way. Fixed relevant plans are the strongest selection baseline on this small authored pool. Neither delta direction nor the Hypothesis pool scheduler shows a general advantage. The bounded pool order is not exhaustive application-state exploration.

## Experiment B: semantic evidence on identical histories

The 40 case/configuration rows use the **same** frozen histories: 16 author-designated updated-target semantic-fault rows and 24 target-correct rows. Reference-output and observation faults are target-correct controls for the binary target-defect question. The five ablations inspect different evidence from the same retained executions; their per-method runtime is not an independently measured fresh target run. A `UNRESOLVED` result is neither a true negative nor a PASS.

| Semantic evaluator | True positives / 16 | True negatives / 24 | False positives | False negatives | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Updated reference comparison | 12 | 16 | 8 | 4 | 0 |
| Independent properties alone | 14 | 20 | 2 | 2 | 2 |
| Comparison plus properties | 16 | 16 | 8 | 0 | 0 |
| Four-world relational, without audit | 12 | 16 | 8 | 4 | 0 |
| Oracle-audited relational | 16 | 12 | 0 | 0 | 12 |

Reference comparison missed four shared reference/target violations, two refund and two inventory. Properties found those shared violations, but properties alone missed the inventory missing-change pair and misclassified the refund missing-ledger observation pair. Combining comparison and properties reached 16/16 authored target faults but also raised eight false positives on reference or observation controls. The audited classification changed those unsupported defect claims to **unresolved** where reference/property disagreement, incomplete or conflicting observations, or unexercised change coverage prevented a supported target-defect conclusion. Its zero false positives came with only 12/24 target-correct rows accepted; the other twelve abstained. It is not an accuracy estimate outside this authored matrix.

Four-world comparison adds **diagnostic distinctions** such as inherited versus newly introduced difference, resolved prior difference, and aligned intended change. On this binary target-defect matrix it produced no extra true positives over updated reference comparison by itself. The additional shared-violation detections came from the separately coded properties, not four worlds alone. The retained V2-C record lacks the direct raw final ledger value, so a PAID record with an empty reported ledger remains ambiguous between an observation defect and a real ledger defect. The original V2-C `OBSERVATION_CONFLICT` classification used the controlled fault configuration; the ablation does not treat that privileged label as independent evidence.

## Response semantics and specification discrimination

The separate [read-only supplement](../benchmarks/raw/oarcda_supplement_20261215.json) assesses the retained six-operation repeated-`COMPLETE` negative control. The old final response was denied `INVALID_STATE`; the updated reference and target both returned accepted `COMPLETED`. All four final reservation, stock and shipment states were identical, and property v2 said `SATISFIED`. Property v3 reported `COMPLETE_UNAUTHORIZED_RESPONSE` under the explicitly authored strict response rule; under the explicitly declared `IDEMPOTENT_SUCCESS` alternative it reported `SATISFIED`. State-only observation misses this response difference. The rule choice remains business intent, not something the candidate or model can settle.

The retained mutation-discrimination study at history budget three distinguished 4/6 author-defined alternatives with fixed, bounded-pool, obligation-directed and delta-directed orders; seeded random distinguished 16/18 seed-runs. Mutation-assisted distinguished 6/6, but it **saw the mutated clause identity** and is not an equal-information baseline. Discrimination within a finite pool does not prove the selected contract is correct.

## Cost, replay and integrity

The corrected primary study executed 40 first-pass four-world cases, 40 agreeing two-attempt replay groups, 304 candidate and 304 reference first-pass operations, and 608 candidate and 608 reference replay operations. Primary witness length ranged 3–7 operations, median 4. Experiment A recorded 717 selected histories and 5,766 candidate plus 5,766 reference operations across all budgets and seeds. Four properties were evaluated per four-world execution; the primary case layer alone made 160 property evaluations. The complete corrected benchmark command took **1.763 s** with Linux peak RSS **58,777,600 bytes**. Hypothesis schedule generation consumed 0.243 s and generated 96 nonexecuted schedules. These small local measurements do not establish scalability. [Primary](../benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215/primary.json), [comparison](../benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215/comparison.json) and their [digest manifest](../benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215/SHA256SUMS) are retained. The first completed result and its manifest are retained beside them. Digests check local content only; they do not authenticate execution.

## Reproduction

From the isolated recovery worktree, with the documented Python test environment and admitted resources:

```bash
cd benchmarks
sha256sum -c OARCDA_MATCHED_PROTOCOL.sha256
sha256sum -c OARCDA_MATCHED_AMENDMENT_V1.sha256
cd ..
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. [privately retained owner path] -m benchmarks.oarcda_matched --output-dir /tmp/oarcda-fresh-unique-directory
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. [privately retained owner path] -m benchmarks.oarcda_supplement --output /tmp/oarcda-supplement-fresh.json
cd benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215
sha256sum -c SHA256SUMS
```

Both runners refuse an existing output path. Their results are unsigned research and cannot satisfy `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2`.
