# MCAP: bounded clarification planning

**Status:** experimental, author-created, reference-only and advisory. The accepted V6 refund release path is unchanged. MCAP does not approve a clause, run a candidate, sign evidence or decide PASS/HOLD/BLOCK.

## Supported catalogue

The refund catalogue combines the two existing `pending` interpretations (`ACTIVE_POLICY`, `CREATION_POLICY`) with the two existing `approved` interpretations (`PRESERVE_APPROVAL`, `RECHECK_ON_PAYMENT`). It evaluates four clause combinations on two fixed activation histories using `ReferenceModel`. Amounts are derived from the stored policy thresholds in integer minor units. The subscription catalogue compares `ACTIVE_POLICY` and `CREATION_POLICY` for an existing PLUS member at a check day just outside the shorter of two grace periods, using the V6 `MembershipReference`. These are supported *reference expectations*, not application observations. The stored refund revision, contract content and evaluator source, or the two subscription policy identities and evaluator source, bind each catalogue identity.

The browser displays this analysis beside the existing policy simulator in Intent Review and beside the V6 subscription comparison in Research Lab. Both routes are authenticated GET operations. The refund route reads a stored revision; no browser-supplied executable, target, verdict or approval is accepted. Question answers are not persisted as reviewer feedback. Existing source-grounded hypothesis selection and explicit approval remain the only contract-review path. An actual independent semantic response is still [pending](INDEPENDENT_SEMANTICS_REVIEW_PACKET.md).

## Finite formulation

Let `I` be the admissible supported interpretations, `C` the declared synthetic cases and `Q` the declared reviewer questions. The observable vector of `i ∈ I` is the ordered set of reference outcomes for every `c ∈ C`. For refund, the relation includes operation acceptance and reason, refund status, approval and payout provenance, and ledger. For subscription, it includes decision, reason, status and paid-through day. The policy and reference identities bind the catalogue but are not used as outcome differences. A case is stable only if every applicable interpretation has a complete equal observation; missing or unsupported values yield an incomplete classification.

For each pair of complete, unequal vectors, a question covers the pair only when its declared answers differ. MCAP enumerates subsets by cardinality and then lexical question identity. The first covering subset is minimum within the finite catalogue. It counts all equally small sets at that cardinality. Pairs no question can separate remain explicitly unresolved. If the subset budget is exhausted, no optimality claim is returned. Original order, fixed relevant order and greedy uncovered-pair selection use the same catalogue and stopping rule. This is conventional finite partition/set-cover search integrated with typed business-policy observations; the name does not establish a new general algorithm.

Limits: at most eight interpretations, eight cases, eight questions and 256 examined subsets. The current domain catalogues contain four/two interpretations and two/one cases. Outcome agreement on these histories is not general semantic equivalence. Separately authored business semantics and independent policy-owner approval remain absent.

## Frozen author-controlled engineering result

The [frozen protocol](../benchmarks/MCAP_PROTOCOL_V1.json) and its [SHA-256](../benchmarks/MCAP_PROTOCOL_V1.sha256) preceded the measured study. The [first raw result](../benchmarks/raw/mcap_study_v1_20261216.json) is retained. The [first](../benchmarks/MCAP_POST_RESULT_AMENDMENT_V1.json) and [second](../benchmarks/MCAP_POST_RESULT_AMENDMENT_V2.json) amendments preserve it while recording corrections to identity binding and the subscription increase case. A further [protocol amendment](../benchmarks/MCAP_PROTOCOL_AMENDMENT_V1.json) discloses that the registered domain cases execute ten interpretation–history pairs, exceeding the original protocol's literal nine-execution bound. Earlier result files are measured observations but **did not satisfy that frozen bound**. The [amended result](../benchmarks/raw/mcap_study_v1_amended_20261216.json) explicitly reports ten reference histories and 34 reference business operations, **9/9 authored control classifications agreeing** and repeat identity/status agreement. One local amended run took **8.134968 ms** and peaked at **57,063 traced Python bytes**; these are single-process observations, not scalability evidence.

| Control | Exact result | Original order | Fixed relevant | Greedy |
| --- | ---: | ---: | ---: | ---: |
| One question | 1 | 1 | 1 | 1 |
| Two questions | 2 | 2 | 2 | 2 |
| Two tied minimum sets | 1 | 1 | 1 | 1 |
| Irrelevant first question | 1 | 2 | 1 | 1 |
| Already stable | 0 | 0 | 0 | 0 |

Missing observation, unsupported response, unanswerable distinction and exhausted budget were retained as incomplete or unresolved, not counted as successful selections. The refund catalogue needed both questions; subscription needed one. Thus the exact search improved only on the deliberately irrelevant-first ordering in this tiny authored pool; it tied the fixed relevant and greedy baselines. No general question-reduction advantage or scientific novelty is established.

Reproduce without external services:

```bash
cd /path/to/LogicGuard
(cd benchmarks && sha256sum -c MCAP_PROTOCOL_V1.sha256)
python -m pytest -q tests/test_mcap.py -p no:cacheprovider
python -m benchmarks.mcap_study
(cd benchmarks && sha256sum -c MCAP_PROTOCOL_AMENDMENT_V1.sha256)
(cd benchmarks/raw && sha256sum -c mcap_study_v1_amended_20261216.sha256)
```

The live script output contains timing and memory values that may vary. Compare classifications and catalogue identities separately from those measurements. Neither this study nor the Research Lab has release authority.
