# Phase 10D: exploratory concurrent comparison

This study tests author-created synthetic refund contracts and two intentionally injected fault mechanisms. It is an **experimental** evaluation. It does not change `BASE_TRANSITION_V1`, `ENHANCED_INTERACTION_V2`, the signed release gate or the production API. Established linearizability checking, dependency analysis and systematic concurrency testing are not claimed as inventions.

## Protocol and applicability

The original Phase 10D protocol is `benchmarks/PHASE10D_PROTOCOL.md`, SHA-256 `78aebb7624ac64da32e7f0b7400a724c67ba16171f287669bd7ff13894768a7b`. A before-outcome methodological amendment is `benchmarks/PHASE10D_AMENDMENT_V1.md`. The frozen applicability matrix is `benchmarks/raw/phase10d_applicability.json`, SHA-256 `40f8371b13144ad74759122a3c01a3501b380cb2316218f25bf649583c3c9b8f`.

The matrix contains 216 configuration, obligation and candidate entries across four development and eight same-author held-out contract configurations. It marks 12 reachable capacity-fault pairs and 12 reachable retry-fault pairs. Other category/fault combinations are unsupported by the injected mechanism. The separate ledger-mutation category aliases capacity competition; payment/activation thresholds that the bounded generator cannot construct remain unresolved. Applicability was frozen before comparative candidate execution and is never inferred from detection.

## Executed methods and cost semantics

The existing **full sequential CTDWS planner** generates its ordinary plan set, and the independent-connection adapter executes each operation against the same synthetic candidate family. This is distinct from serializing a concurrent witness. The concurrent shared-pool selectors receive the same reachable two-operation scenarios, candidate target, synchronization capability, V2 observation model and independent history checker:

As a positive adapter control outside the frozen two-mechanism comparison, the existing `stale_pending` transition mutant produced discrepancies in 3 of the 13 ordinary CTDWS plans (53 candidate operations) on the independent-connection target. Correct and both concurrency mutants produced zero serial discrepancies. This control establishes that the adapter can expose a known sequential fault; it is not counted as a third concurrency-specific mechanism.

The selector receives the approved contract and scenario only. The fault identity is passed to the execution target after schedule selection; no selector reads hidden mutant internals. The independent checker re-evaluates short histories by permutation, while both checkers share the approved reference semantics and therefore share any oracle error.

| Method | Schedule choice in Phase 10C selector |
| --- | --- |
| Seeded random | Samples serial A, serial B and controlled overlap using seeds 0, 1, 2 |
| Bounded exhaustive | Evaluates each of those three choices once |
| Contract-directed | Selects the relevant overlap boundary |
| No-priority ablation | Retains the same witness construction, evaluating the three choices without conflict ranking |

The original protocol sets ceilings of 12 histories and 120 candidate operations per row, with optional 36/360 sensitivity. A finite selector can stop below its ceiling; actual consumption is always reported. These runs therefore show detection within common *ceilings*, not equal consumed work. Each attempted history charges every fixture setup operation, two probes and final observation. Replay, reduction and diagnosis are separate overhead. One specific schedule can be repeated for fresh-fixture reproducibility, but repeated histories are not new distinct schedules or defects.

The complete end-to-end generic scenario-generation baseline was not specified sufficiently in the frozen protocol and remains pending. No claimed advantage is based on that missing comparison. Initial operation counts cannot be treated as total end-to-end cost.

## Observed comparison

The table counts **applicable configuration/mechanism pairs**, not distinct defects. A repeated random seed adds executions but does not add an authored mechanism. `First` is the number of histories through the first invalid history on the paired development configurations. All selectors detected the two authored mechanisms in every applicable configuration under the ceiling budget. The equal-consumption runs are explicitly post-development exploratory evidence under `PHASE10D_AMENDMENT_V2.md`.

| Development selector | Applicable pairs detected | Correct-control violations | First invalid history | Full-budget finding |
| --- | ---: | ---: | --- | --- |
| Full sequential CTDWS adapter | 0/8 | 0 | None | 12 ordinary serial plans per candidate/configuration under the 12-trace ceiling |
| Seeded random, each of 3 seeds | 8/8 per seed | 0 | 2, 5, 6 by seed; same order across the four contracts | Every seed detects both mechanisms |
| Bounded exhaustive three-choice cycle | 8/8 | 0 | 3 | All three declared choices include overlap |
| Contract-directed | 8/8 | 0 | 1 | Conflict-ranked overlap first |
| Same planner without priority | 8/8 | 0 | 3 | Same witness pool, serial choices first |

The held-out ceiling-budget partition contains eight same-author numerical/interpretation configurations. Every concurrent selector detected **16/16 applicable configuration/mechanism pairs**, all 16 first-invalid-history replays per nonrandom selector were confirmed, and each random seed's 16 replays were confirmed. The full sequential adapter reported zero discrepancies across its 24 candidate/configuration rows. No correct-control violation or disagreement with the independent short-history permutation checker was recorded in the development or held-out ceiling runs.

Under the post-development **matched-history** run, each paired method executed 12 fresh-fixture histories per row. Under **matched-operation** runs, each paired method consumed the same number of actual candidate operations within its scenario and configuration, stopping at the 120-operation ceiling. All selectors still detected all applicable development pairs, and correct controls remained conforming. The first-detection ordering remained 1 for conflict priority, 3 for fixed-order exhaustive and no-priority, and 2/5/6 for random seeds. Thus prioritization helps *time to first observed violation* in this fixed tiny schedule ordering; it does **not** improve full-budget detection. The no-priority ablation retains the same witness construction. The seeded random method also detected every applicable pair, so there is no demonstrated general detection superiority.

| Equal-consumption mode, four development contracts and both faults | Histories per selector (one random seed) | Candidate operations per selector | Detected pairs |
| --- | ---: | ---: | ---: |
| Matched history | 96 | 816 | 8/8 |
| Matched operation | 123 | 932 | 8/8 |
| Larger-budget sensitivity | 269 | 2,206 | 8/8 |

The operation total is below eight times the 120 ceiling because scenario costs differ and the final partial history is not started. The three random seeds each have those same aggregate counts; they are paired repetitions, not 24 distinct fault cases.

The finite selector space comprises only three declared choices. Repeating it does not broaden schedule coverage. Each balanced artifact contains 96 rows and 8 applicable fault/configuration pairs per selector (three correlated random seed repetitions). They should not be pooled with the held-out ceiling study as one accuracy figure. The larger sensitivity run took 288.25 seconds wall time, with 284.27 seconds candidate execution and 2.50 seconds history checking. It yielded no additional distinct mechanism detection.

Local candidate execution dominated measured cost. Development ceiling execution used 51.47 seconds of candidate time, 0.46 seconds of history checking and 0.006 seconds of selector time over 67.05 seconds wall time. Held-out ceiling execution used 104.47, 1.03 and 0.014 seconds respectively over 164.83 seconds wall time. The development matched-history study took 112.66 seconds and matched-operation study 139.33 seconds. These are separate runs, not additive algorithm benchmarks. All four reported a 305,636 KiB process peak resident set. Three bounded repetitions per contract measured median scenario-pool construction at 0.00082 seconds and original sequential CTDWS planning at 0.01028 seconds; these measurements are stored separately because the selector-time field excludes scenario construction.

## Correctness finding during evaluation

The first development run exposed an observation error in the synthetic `split_retry` mutant: a reverse *serial* history emitted an otherwise correct settlement without its required retry-policy provenance. The checker correctly rejected that response. A failing test was saved, the run was preserved as `benchmarks/raw/phase10d_development_before_retry_provenance_fix.json`, and the synthetic observation builder was corrected to emit the governing retry policy. The affected comparison was rerun as a new artifact. This is a mutant instrumentation defect, not a V1 refund-service defect. The before-correction detection counts are excluded from conclusions.

## Replay, minimization and diagnosis

Invalid histories are replayed twice from fresh isolated SQLite fixtures. Confirmation requires the same operation decisions, reasons, ledger and active policy, not just any invalid classification. The reduction experiment attempts setup-operation deletion only within a bound of 12; it accepts a change only if reachability, real overlap, the specific financial violation, definitive invalidity and two fresh replays remain. No global minimum is claimed. The experiment does not remove required final observations.

The compatible diagnosis worlds are (1) serializing the same faulty candidate and (2) overlapping the same scenario on the correct target. They change one declared condition each. In all eight development fault cases, invalid original histories were recorded, **no setup deletion was accepted**, and both intervention worlds conformed. The fresh-fixture adaptive sequence and exhaustive comparison each used two additional executions per case and agreed; there is **no diagnostic execution saving**. A conforming intervention is a behavioural association, not proof of a code-level root cause. Other proposed intervention types remain unimplemented.

## Reproduction

Run from the Phase 10D worktree with Python imports resolving to that checkout:

```bash
sha256sum -c benchmarks/PHASE10D_PROTOCOL.sha256
sha256sum -c benchmarks/PHASE10D_AMENDMENT_V1.sha256
[privately retained owner path] -m benchmarks.phase10d_compare --partition development --output /tmp/phase10d-development-reproduction.json
[privately retained owner path] -m benchmarks.phase10d_compare --partition heldout --output /tmp/phase10d-heldout-reproduction.json
[privately retained owner path] -m benchmarks.phase10d_balanced --mode matched_history --output /tmp/phase10d-matched-history.json
[privately retained owner path] -m benchmarks.phase10d_balanced --mode matched_operation --output /tmp/phase10d-matched-operations.json
[privately retained owner path] -m benchmarks.phase10d_balanced --mode sensitivity --output /tmp/phase10d-sensitivity.json
[privately retained owner path] -m benchmarks.phase10d_diagnosis --output /tmp/phase10d-diagnosis-reproduction.json
[privately retained owner path] -m benchmarks.phase10d_validate
```

The checked-in matrix must not be regenerated after results without verifying its original hash. Reproduction files under `/tmp` are disposable; checked-in raw artifacts are preserved. The existing host-user subprocess and local SQLite harness are **not** security sandboxes for arbitrary applications. Only synthetic fixtures and Python-only fault controls are supported.

The raw artifacts are `benchmarks/raw/phase10d_applicability.json`, `phase10d_development_before_retry_provenance_fix.json`, `phase10d_development_corrected.json`, `phase10d_heldout_matched.json`, `phase10d_balanced_history.json`, `phase10d_balanced_operations.json`, `phase10d_balanced_sensitivity.json`, `phase10d_reduction_diagnosis.json` and `phase10d_planning.json`. Their hashes are recorded in `benchmarks/PHASE10D_RESULTS.sha256`; verify with `sha256sum -c benchmarks/PHASE10D_RESULTS.sha256`.

Final local validation in this Phase 10D worktree: 105 backend tests passed with loopback permission after the final adapter change. An earlier restricted-sandbox run passed 104 and skipped the HTTP test; that HTTP test also passed separately with loopback permission. Five frontend tests passed after an offline locked `npm ci`; TypeScript checking and the Vite production build passed. Python `compileall` passed when the isolated worktree's ignored bytecode cache was writable. `git diff --check` passed. The comparison artifact validator reported 640 development ceiling histories, 1,184 held-out ceiling histories, 1,152 matched-history repetitions, 1,476 matched-operation repetitions and 3,228 sensitivity repetitions, with zero checker disagreements, unresolved histories or execution errors in those completed files. These are repeated executions, not independent fault mechanisms.

## Interpretation limits

The two mechanisms are authored, controlled faults, and seeds or numerical variants do not create independent defect mechanisms. The approved reference model is shared by both history checkers, so checker agreement does not independently validate the business oracle. Candidate operations may overlap while SQLite serializes actual write transactions. Barrier replay controls application-level synchronization, not arbitrary operating-system scheduling. Timing is local and sensitive to host activity. Held-out numerical values were authored by the same project team. No production-scale, arbitrary-application or universal correctness claim follows.
