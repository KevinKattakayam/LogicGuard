# LogicGuard external evaluation — Oscar feasibility pilot

Private, standalone retrospective reproduction harness. **No LogicGuard implementation is included.** No external execution or defect finding is established by this commit.

## Scope and provenance

The source is public Django Oscar, pinned to these exact commits:

| Label | Revision | Role |
|---|---|---|
| A | 2ea0c35cfaa390d738858f13b7a32c9d46cea9d3 | Parent of PR #4260 integration |
| B | 49206906267eaba5c216cd5756b0987605a71e50 | PR #4260 per-line allocation tracking |
| C | c818efbe5bee479ff1ea93667bcdfec6e7b7c547 | PR #4315 follow-up migration and non-null field |

- [Release notes](https://docs.oscarcommerce.com/en/latest/releases/v3.2.5.html)
- [PR #4260](https://github.com/django-oscar/django-oscar/pull/4260)
- [PR #4315](https://github.com/django-oscar/django-oscar/pull/4315)
- [Upstream integration test](https://github.com/django-oscar/django-oscar/blob/49206906267eaba5c216cd5756b0987605a71e50/tests/integration/order/test_event_handler.py)

The integrated C is 37 commits ahead of B; changes between B and C are **not** isolated to #4315. C's actual first parent is 9c6cc48e166f5bc68447242063a9577ee5ba2df0. The comparison is a revision-chain observation, not causal attribution or proof of completeness. Upstream releases, patch descriptions and test code are external provenance; the specific projection expectation is locally authored and defect-informed.

The common application operation is EventHandler.cancel_stock_allocations. Authentic upstream test factories place two orders sharing one stock record (3 and 4 units, physical stock 20). After initial placement allocated stock must be 7. Cancelling A should preserve B's 4 units; a second cancellation must not release B's allocation under the proposed conservation property. The old path may decrease the aggregate to 1, which still satisfies a trivial non-negativity check. This is an unexecuted hypothesis, not a result.

The base status handler only calls order.set_status. A separate configured Paid/Cancelled pipeline permits reopening, and the composed status/cancellation history explicitly invokes the actual cancellation operation. It is **not** a claim to reproduce an unspecified production shop's dashboard customization. A status-only control checks that assumption. Native histories: single, both, repeat, status-only, reopen, partial consume then cancel. Legacy histories: place real orders in A, then migrate the actual SQLite fixture to B and C; no manufactured NULL field assignment. Two independently initialized order fixtures per revision; individual histories run on fresh copies. All snapshots identify observed line fields as available or unavailable.

## Manual admission and execution

1. Confirm the repository is private, Actions enabled, included allowance available, and a suitable spending restriction configured. No paid usage is authorized by this repository.
2. Inspect the workflow and scripts. The workflow has **only workflow_dispatch**, with an explicit confirmation input defaulting to false. No push, schedule, pull-request or repository-dispatch trigger.
3. If separately authorized, choose Actions > Oscar external revision-chain pilot > Run workflow, check the confirmation input, and run once on main. One standard hosted Ubuntu job, 20-minute job timeout, seven-day artifact retention. These limits are not a billing guarantee; verify allowance before dispatch.
4. Download the evidence artifact even if the job fails. Verify SHA256SUMS, inspect summary.json and raw JSON/logs. A successful job means observations were collected consistently, **not** that a bug or research hypothesis was proven. Operation exceptions remain unresolved; setup failures and incomplete/unstable evidence must not become semantic detections.

The first run is a compatibility and execution-admission attempt. The workflow, Python harness and dependency constraints have not yet been executed. Python 3.11 and Django 4.2.11 are chosen to match the inspected upstream test matrix. Other direct dependency constraints are based on upstream setup.py; actual resolved versions are captured in pip-freeze.txt, not a pre-validated complete hash lock. The runner installs dependencies once, imports each authentic pinned source checkout via PYTHONPATH, verifies imports and source identities, and uses the same environment for every revision. No upstream business logic is changed. A passing upstream control is required on each source revision. SQLite is sequential only; no concurrency or other database claims.

A GitHub-hosted disposable VM is the intended execution boundary, not per-process security sandboxing. The runner does not inject repository secrets or retain checkout credentials; child environments are allowlisted. Public source and dependency retrieval use network access, and this workflow does not establish egress isolation. Do not add secrets, private data, payment integrations or production credentials. Upstream code and historical packages should be treated as untrusted and reviewed before dispatch. No vendored third-party source is committed.

## Scientific boundaries

This is assisted retrospective upstream reproduction (prior exposure to issues, patches and hypotheses). It is not a blinded test, independent human assessment, four-world contract-evolution experiment, LogicGuard detection result or selector comparison. A stable-contract bug fix is not an intended policy change. The observed projections are partial; exceptions, unavailable observations and semantic ambiguity require review. A corrected comparator is not a complete oracle. Evidence is unsigned and out of authoritative scopes. No claims of production readiness, general accuracy, novelty or superiority.

No adapter, baseline comparisons, CI integration into LogicGuard or subsequent phase is authorized. The protected local LogicGuard checkpoints remain outside this repository.
