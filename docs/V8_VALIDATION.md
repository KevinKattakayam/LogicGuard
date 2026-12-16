# V8 validation status · 2026-12-16

**Historical incomplete attempt.** The later guarded run completed both Chromium journeys; see [V8 acceptance](V8_ACCEPTANCE.md). The failed loopback attempt and its negative evidence below remain retained.

The [accepted V7 baseline](V8_BASELINE.md) remains the browser-validated fallback. V8 adds an advisory reference comparison, local feedback records and an unsigned dossier; it does not alter the refund gate or signed evidence schema.

Executed from the recovery worktree with the retained offline backend environment:

```bash
python3 -m pytest -q -p no:cacheprovider tests/test_v8.py tests/test_mcap.py tests/test_v3_review.py tests/test_v5_evidence.py
```

Result: **22 passed in 1.75 s**. V8 tests cover one-assumption counterfactual comparison, missing observations, authenticated and CSRF-protected feedback, unsupported answer rejection, stale revision rejection, atomic store binding, unsigned dossier identity checks, historical-revision status and repeat agreement of the frozen abstract study. An initial test expected HTTP 400 for an unsupported answer; the API's established conflict mapping returns HTTP 409. The test was corrected to match that contract; no release or authentication behavior changed.

An isolated `/tmp` frontend source copy reused the accepted offline dependency tree. After adding the subscription counterfactual view, `npm test -- --run` passed **32 tests across 11 files**. `npm run typecheck` passed. `npm run build` passed with Vite output 339.67 kB JS and 24.47 kB CSS. An initial focused run exposed two UI integration issues: the advisory comparison lacked a landmark role, and a malformed dossier response from an existing mock could crash the review component. Both were corrected; the focused rerun passed 8/8 tests. `git diff --check` and both V8 SHA-256 manifest checks passed. Browser script syntax was checked without executing it.

The existing resource admission check initially returned `admitted: false` (4,102,504 KiB available memory, below the 4 GiB threshold). On a later check it returned `admitted: true` (4,206,580 KiB available memory, 38% swap used, 24,034,944 KiB free disk). The guarded procedure then ran against an isolated source copy and passed **254 backend tests, one skipped in 38.58 s**, **32 frontend tests**, strict TypeScript and production build (339.67 kB JS; 24.47 kB CSS). It exited with status **1 before either browser journey** because the loopback server could not bind `127.0.0.1:8000`. The retained server log shows successful application startup followed by `could not bind on any address out of [('127.0.0.1', 8000)]`. A local socket listing was itself denied netlink access, so the exact cause of the bind failure is not independently established in this sandbox. The run is at `/tmp/logicguard-final-validation.8bzdCX/artifacts`. Subsequent advisory dossier metadata and presentation additions were verified with **10 focused backend tests**, **9 focused frontend tests**, strict TypeScript, a final production build (340.17 kB JS; 24.47 kB CSS) and `git diff --check`, without another full guarded run. No V8 Chromium screenshot or responsive measurement exists yet. The V7 screenshots in `/tmp/logicguard-final-validation.RLk9Pk/artifacts` cannot validate V8 source.

When the existing gate admits, run exactly:

```bash
cd <LogicGuard recovery worktree>
the privately retained host validation procedure (unavailable in this package)
```

The guarded script retains logs/screenshots under a new `/tmp/logicguard-final-validation.XXXXXX/artifacts` directory. Its extended core browser journey checks V8 refund counterfactual comparison, feedback recording, unsigned dossier download and all existing PASS/BLOCK/HOLD, replay, auth and 1440/900/390 px document-width assertions. The Research Lab script now also selects the two subscription reference interpretations, verifies their counterfactual result and confirms there is no feedback action. Both scripts passed syntax parsing, but **neither V8 journey executed** in this environment. Treat V8 browser acceptance as pending until an authorized host run completes and fresh screenshots are inspected.
