# Phase 9: bounded concurrent transition experiment

Phase 10B adds [versioned observation and client semantics](CONCURRENT_CONTRACT_SEMANTICS.md) and a [separate V2 history checker](CONCURRENT_HISTORY_CHECKING.md). The Phase 9 artifacts and legacy atomic-snapshot interpretation remain preserved.

**Status:** experimental Python harness. V1 `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`, their release gate, browser workflow and signed bundles are unchanged. A Phase 9 conforming history never authorizes a release.

## Supported model

The local experiment assumes each supported refund operation, including `ACTIVATE`, is an atomic operation linearizable against the approved `TransitionContract` and independent `ReferenceModel`. An operation has one harness-ordered invocation and one completion. A completed A must precede B if A's completion event precedes B's invocation. Overlapping operations may be ordered either way. An activation takes effect at its linearization point; an overlapping approval or payout may use old or new policy only if one full reference-model ordering explains its response, policy provenance and effects. A payment must observe the active policy selected by that order. Account ownership, authorization, aggregate cap, terminal status and one-payout idempotency are inherited from the approved sequential contract. This is an **explicit assumption for the synthetic service**, not a requirement imposed on arbitrary external systems.

`OperationHistory` schema version 1 contains contract and fixture identity, typed setup operations and their observations, logical clients, typed candidate operations, invocation and completion events, a schedule with synchronization events, an explicit activation record when activation occurs among the concurrent operations, and a final `OBSERVE` business-state result. Completions distinguish returned, timed out and failed. The harness event index is a local monotonic counter under a lock; wall-clock timestamps do not decide precedence. A timed-out operation is unresolved because it may have changed state. Setup disagreement or a failed candidate call is an infrastructure error. Unsupported approval or visibility semantics are unsupported, not a violation.

The checker enumerates topological orders under real-time precedence, replays each order through a fresh approved reference model and compares **every operation response** plus the final record and ledger observation. It returns a legal explanation, complete-search counterexample, budget unresolved, incomplete history, unsupported semantics or infrastructure error. The search is intentionally exhaustive without memoization or partial-order reduction. With at most four concurrent operations, worst-case order count is 4! before pruning; each explored prefix reconstructs the reference state, so time also depends on setup length and model cost. `max_states` is explicit. No valid order found before budget exhaustion is **unresolved**. A legal order explains only that observed history.

## Contract direction and numerical construction

The compiler identifies six shared-state dependencies: competing same-account payouts, same-refund retries, approval/activation, payment/activation, payment/ledger mutation and independent-account isolation. Only the first has an executable generator in this phase. The other five remain `UNRESOLVED`; their obligation records are research targets, not coverage claims. The first generator uses the approved old/new approval limits and caps. It constructs an old settled balance and two new-policy approvals such that each payout independently fits remaining capacity R but their sum exceeds R. Every setup operation and each isolated payout is checked with the independent reference model. If no bounded reachable state is found, the generator records `UNRESOLVED` instead of fabricating a witness.

For the repository's approved example, old settled payouts total 1,500,000 minor units, the active cap is 2,000,000, and R is 500,000. The preserved generator constructs approved payouts of 500,000 and 1 minor unit. Each is individually eligible; together they exceed remaining capacity. In an atomic ordering, exactly one may pay and the other must return `AGGREGATE_CAP`.

## Actual service boundary and injected fault

`RefundService` holds one SQLite connection with `check_same_thread=False`, a process-local `RLock`, and `BEGIN IMMEDIATE` through `COMMIT` around each business operation. Its payment read/check/write and idempotency update are inside that critical section. It supports overlapping thread invocations, but serializes business operations in one process. It is **not evidence of parallel internal execution**. The normal FastAPI route is `async` and calls the synchronous service method directly; this is another reason not to infer parallel request processing from HTTP alone. Multi-process deployments are outside this experiment's measured model.

The isolated Python harness opens a fresh temporary SQLite database per history and launches two actual threads. A barrier makes their invocation intervals overlap. The correct control calls the unmodified service. A **test-only** mutant opens independent SQLite connections, reads the account balance and checks capacity before the barrier, then acquires write transactions separately without rechecking. Both writes can succeed from the same stale balance. This fault is intentionally injected in the experimental harness; it is not a discovered defect in the V1 service and is not reachable from normal application routes. The mutant's serial path conforms. A final service `OBSERVE` checks the authoritative ledger.

Replay starts from a new fixture and repeats the application barrier. It compares checker classification, response multiset and final ledger. It does **not** reproduce arbitrary operating-system scheduling or exact instruction interleavings. Threads, clients, operation count, action count, checker states and wait duration are bounded. The harness accepts only the approved synthetic contract and fixed typed operations; it is not a sandbox for arbitrary candidate programs.

## Evaluation and interpretation

Run `python -m benchmarks.phase9_concurrent` from the repository root using the installed backend environment. The frozen [protocol](../benchmarks/PHASE9_PROTOCOL.md) describes the four tiny schedule-selection controls and three repetitions. Raw results and a sample actual event history are in [phase9_concurrent_development.json](../benchmarks/raw/phase9_concurrent_development.json). The comparison uses one author-created fault and one numerical contract, and random schedules are seeded; it is development evidence only. The sequential control is a serial execution of the same fault path, not an equally expressive V1 planner benchmark. Candidate operation counts include setup and final observation. Candidate execution, checker, planning and replay times are reported separately. No signed release evidence or external application claim is made.

| Candidate | Schedule selection | Invalid histories / executed | Candidate operations | Checker states |
| --- | --- | ---: | ---: | ---: |
| Correct | Serial control | 0 / 3 | 42 | 9 |
| Correct | Seeded random | 0 / 9 | 126 | 28 |
| Correct | Bounded exhaustive | 0 / 9 | 126 | 30 |
| Correct | Contract directed | 0 / 3 | 42 | 12 |
| Injected split check/write | Serial control | 0 / 3 | 42 | 9 |
| Injected split check/write | Seeded random | 1 / 9 | 126 | 28 |
| Injected split check/write | Bounded exhaustive | 3 / 9 | 126 | 30 |
| Injected split check/write | Contract directed | 3 / 3 | 42 | 12 |

All measured histories were resolved. The three invalid-history replay checks reproduced their business effects from new fixtures. The raw artifact records actual execution, checker, planning and replay times; these schedule groups have different operation budgets and cannot be compared as an equal-budget detection rate. The observed correct history had invocation indices 1 and 3, completion indices 5 and 6, and responses `PAID` and `AGGREGATE_CAP`. The injected history had invocation indices 1 and 2, completion indices 5 and 6, and two `PAID` responses. The event indices and response ordering are from the raw run; thread completion order may differ on another machine.

Final local validation from this checkout: `python -m pytest -q` with local loopback permission passed **85 tests**; the default socket-restricted sandbox run passed 84 and skipped the pre-existing HTTP integration test, which passed separately with loopback permission. Frontend Vitest passed **5 tests**; strict TypeScript checking and the production build succeeded. `git diff --check` and Python compilation succeeded. The benchmark process took 3.43 seconds wall time and reached 44,588 KiB maximum resident size in the recorded run ([resource log](../benchmarks/raw/phase9_resource.txt)). These are local resource observations, not scale estimates.

Established background includes [Wing and Gong's linearizability work](https://www.cs.cmu.edu/~wing/publications/WingGong93.pdf), [CHESS systematic concurrency testing](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr-2007-149.pdf), [Porcupine](https://github.com/anishathalye/porcupine), and [stateful differential testing in *Vive la Différence*](https://dblp.uni-trier.de/rec/journals/pvldb/ZhuWPGG25.html). Phase 9 investigates whether approved evolving contracts and numerical transition dependencies usefully guide these established forms of history testing. It does not claim to invent linearizability checking, controlled concurrency or differential testing.

## Next research steps

Implement and independently validate the other five obligation generators, especially activation overlap and concurrent idempotency against actual controlled candidate calls. Compare more than one fault mechanism and author-created numerical configuration, including held-out values, with equal execution budgets. Improve candidate adaptation to independent multi-process connections only after specifying their approved consistency contract. Add a separately versioned release scope only after those semantics and evidence are independently reviewed; Phase 9 results remain inspection-only.
