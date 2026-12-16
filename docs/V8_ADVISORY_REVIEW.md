# V8 advisory policy review

The accepted V7 refund verification path and two authoritative scopes are unchanged. V8 adds three advisory projections over existing finite reference semantics and retained records. The authenticated Intent Review compares two supported refund interpretation IDs over the same authored histories, requiring exactly one declared assumption to differ. The Research Lab offers the same bounded comparison for its two subscription interpretations, without feedback or approval controls. Both display expected decisions, outcome dependence and missing observations. These are **reference expectations**, not observations of a candidate or predictions for a deployed application. The subscription MCAP catalogue remains separate, reference-only and unsigned.

An authenticated local principal may record a question answer, `AGREE`, `DISAGREE` or `UNCERTAIN`, a rationale and an optional source reference. The server derives the principal from the session; it validates the current stored revision, catalogue digest, declared question answer and source binding. The SQLite insert checks the latest revision inside an immediate transaction, so an intervening revision cannot receive stale feedback. Records are append-only and historical revisions remain inspectable. The local bootstrap identity identifies a token possessor and **does not establish independent human review**. Feedback does not select an authoritative contract interpretation or approve a contract.

For a retained refund run, the unsigned policy assurance dossier projects the exact run revision, catalogue, clarification plan, local feedback, current-revision relationship, gate decision, traceability and evidence applicability. It explicitly marks the MCAP-feedback-to-approved-contract mapping **not established**: the existing approval uses a separate grounded-hypothesis selection. It rejects mismatched run, revision and catalogue inputs. It copies the existing gate verdict; it cannot issue a new one. Its JSON export is not signed. The separate Ed25519 assurance artifact remains the only supported locally signed evidence envelope, subject to independently configured trust and semantic checks.

```mermaid
flowchart LR
  R[Stored refund revision] --> C[Finite MCAP catalogue]
  C --> X[One-assumption reference comparison]
  C --> Q[Declared clarification questions]
  Q --> H[Authenticated local feedback]
  R --> A[Existing exact-revision approval]
  A --> V[Existing bounded refund verification]
  V --> G[Existing scoped release gate]
  R --> D[Unsigned advisory dossier]
  H --> D
  V --> D
  G --> D
  D -. cannot approve or change .-> G
```

## Frozen abstract clarification study

The [protocol](../benchmarks/v8_mcap_protocol.json) and [digest](../benchmarks/v8_mcap_protocol.sha256) preceded the [retained result](../benchmarks/v8_mcap_result.json). The [runner](../benchmarks/v8_mcap_study.py) verifies the protocol digest before evaluating eight author-created **abstract question partitions**. This is separate from the V7 refund/subscription domain-grounded study. It makes no claim about business-semantic accuracy.

| Authored case | Exact question count | Original order | Fixed relevant | Greedy | Finding |
| --- | ---: | ---: | ---: | ---: | --- |
| Stable outcomes | 0 | 0 | 0 | 0 | No clarification needed for declared observations |
| Irrelevant first | 1 | 2 | 1 | 1 | One question saved only against irrelevant-first order |
| Two tied questions | 1 | 1 | 1 | 1 | Two equally small exact sets |
| Two required | 2 | 2 | 2 | 2 | Tie |
| Unequal outcome groups | 2 | 2 | 2 | 2 | Tie |
| Missing observation | unresolved | unresolved | unresolved | unresolved | Equivalence withheld |
| Unanswerable distinction | 0 partial | 0 partial | 0 partial | 0 partial | One relevant pair remains unresolved; zero is not sufficient |
| Exact budget exhausted | no optimum | 1 | 1 | 1 | Baselines finish; exact result is incomplete under its declared subset cap |

All eight preregistered status/cardinality controls matched and the deterministic semantic outputs reproduced. The runner retains per-case subsets examined, one elapsed-time observation and Python traced allocation peak. These small authored cases show no advantage over fixed relevant or greedy selection except the deliberately irrelevant-first ordering. Exact enumeration has a visible computational budget; exhaustion blocks an optimality claim. Neither this study nor MCAP establishes a new general algorithm or independently validated interpretation.

Reproduce without a target or network request:

```bash
(cd benchmarks && sha256sum -c v8_mcap_protocol.sha256 && sha256sum -c v8_mcap_result.sha256)
python3 -m benchmarks.v8_mcap_study
```

The Python path is this host's retained offline validation environment; use an equivalently installed project environment elsewhere. Timings will differ by host. Independent semantic review, authenticated external identity, container isolation and any broader clarification-saving claim remain open.
