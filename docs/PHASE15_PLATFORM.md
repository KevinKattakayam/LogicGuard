# Phase 15 integrated development workspace

This document describes the **Phase 15 development worktree**. The protected V1 competition candidate and its signed scope definitions remain unchanged. Phase 15 adds navigation, reviewed capability metadata and safer presentation of existing results; it does not add a release algorithm or promote research evidence.

## Architecture and authority

Before Phase 15, FastAPI already provided authenticated change/revision management, offline and opt-in intent analysis, approval, allowlisted verification runs, cancellation, coverage, replay, diagnosis, signed evidence and import inspection. React exposed those workflows across ten destinations. Research from Phases 9–14 lived in separate CLI packages and documents. The experimental Interaction Lab was already an authenticated on-demand route.

Phase 15 adds an authenticated, server-owned **read-only** `GET /api/platform/capabilities` catalog and a Research Lab view. The catalog carries reviewed summaries, exact report paths and explicit access modes; it does not expose raw private provider responses or accept execution configuration. Existing run and evidence routes remain the only paths for authoritative operations. No catalog item can submit an approval, verdict, coverage record or signable bundle. The frontend groups assurance, research and workspace navigation, but the backend still enforces the trust boundary.

```mermaid
flowchart LR
  UI[React workspace] --> API[Authenticated FastAPI]
  API --> RUN[Approved V1 scoped run lifecycle]
  RUN --> GATE[Existing PASS / HOLD / BLOCK gate]
  GATE --> SIGN[Existing eligible signed evidence]
  API --> CATALOG[Read-only capability catalog]
  CATALOG --> LAB[Research Lab inspection]
  API --> PROBE[Existing bounded Interaction Lab]
  PROBE -. unsigned, no release authority .-> LAB
  CLI[Isolated local research CLIs] -. reviewed summaries only .-> CATALOG
  IMPORT[Imported evidence] -. inspection only .-> API
```

## Capability and authority matrix

| Capability | Operational status | User access | Release authority |
| --- | --- | --- | --- |
| Approved two-policy base verification | Validated V1 | Authenticated scoped run | Eligible only through existing gate and signing checks |
| Enhanced compound verification | Validated V1 | Authenticated enhanced scoped run | Eligible only when required base and interaction evidence is complete |
| On-demand Interaction Lab | Experimental | Approved revision, bounded local probe | None; separate from enhanced run |
| Concurrent histories and conflict analysis | Experimental | Local CLI and read-only report | None |
| AI-guided obligation discovery and live evaluation | Experimental, owner-authorized historical study | Read-only reviewed summary; no live call in Research Lab | None; proposals require human review |
| Source-to-contract alignment | Experimental bounded language fragment | Local CLI and read-only report | None |
| Independent application adapter | Experimental in-process ASGI target | Local CLI and read-only report | None |
| Corrective recommendation verification | Experimental authored variants | Local CLI and read-only report | None |
| Multi-version policy rollback | Experimental synthetic history | Local CLI and read-only report | None |
| Original CTDWS and compound comparative artifacts | Historical research | Read-only summaries; preserved raw artifacts in checkout | None by themselves |
| Arbitrary application discovery, unrestricted targets or production repair | Unsupported | No route | None |

The Research Lab explicitly retains negative findings: full-budget concurrent conflict priority had no demonstrated detection advantage, Phase 12 fixed plans were efficient, Phase 13 directed validation had no robust efficiency advantage, and Phase 14 fixed plans outperformed directed ordering at the primary bound. The cited studies use author-created synthetic data. Repeated seeds and candidate/configuration pairs are not independent authored defects.

## Workspace journey

1. Create a supported synthetic refund policy change or select a server-provided preset. The saved revision is immutable.
2. In **Intent Review**, run deterministic offline analysis, inspect reference-generated distinguishing experiments and record every required supported interpretation. A configured live provider is optional and requires an explicit user action.
3. In **Contracts**, review policy values, invariants and the exact revision-bound contract hash, then authenticate and approve.
4. In **Verification Runs**, choose a supported V1 assurance scope and bounded budgets. The server controls CTDWS witness selection; fixed, random and bounded exhaustive selectors are comparative research methods, not selectable release strategies. Observe progress and cancel if needed.
5. Inspect required base and interaction coverage, unresolved reasons, expected and observed business effects, replay and diagnosis. A confirmed violation is BLOCK; insufficient required evidence is HOLD.
6. In **Evidence & Reports**, inspect the actual scoped result, measured build, bundle and optional signature. Imported bundles and signature inspection never authorize release automatically.
7. In **Research Lab**, compare reviewed research summaries and open the existing bounded Interaction Lab when an approved revision is available. Other research uses the documented local CLI; there is no general experiment-execution API.

## Reliability and security notes

The Research Lab endpoint is authenticated and read-only. Its document paths are display text, not user-supplied filesystem paths; the API accepts no path, command, endpoint or executable configuration. Backend allowlists still reject experimental candidate names in `/api/runs`, and experimental JSON cannot be imported as an eligible V1 bundle. The frontend clears run-specific details when selection changes and ignores late responses from an earlier run. Native navigation controls expose `aria-current` and keyboard-visible focus. The external Google Fonts import was removed so this view remains offline.

The existing target worker remains a **host-user subprocess, not a sandbox**. Existing CSRF, origin, body-size, authentication, stale-approval, candidate-build, cancellation and evidence verification controls were not relaxed. Signed evidence establishes integrity and origin relative to the configured trust key; it is not independent runtime attestation. The local bootstrap token does not verify a person's real-world identity.

## Reproduction

The supported judge installation and startup steps remain in [JUDGE_GUIDE.md](JUDGE_GUIDE.md). From this development worktree, with the existing persistent environment:

```bash
PYTHONPATH=. [privately retained owner path] -m pytest tests -q -p no:cacheprovider
# On a normal Linux checkout with frontend dependencies installed:
cd frontend && npm test -- --run && npm run typecheck && npm run build
```

This shared filesystem restricts symlinks; for frontend checks here, copy `frontend` to a disposable Linux filesystem directory and use the documented dependency-install workaround. No release scope, signing schema or authoritative database migration was added. Full real-browser Phase 15 validation was blocked because loopback socket creation and Chromium's sandbox host both returned `Operation not permitted`; the frontend was verified with component tests, TypeScript and production build, while historical V1 screenshots were inspected only for layout context. This is **not** a claim that the new Research Lab was visually validated in a running browser.

## Phase 15 validation record

From the separate Phase 15 worktree, `PYTHONPATH=. [privately retained owner path] -m pytest -q -p no:cacheprovider` returned **172 passed, 1 skipped**. The skipped HTTP integration test requires loopback socket permission. A focused authority/security selection returned **15 passed**. The frontend copy under `/tmp` returned **7 passed**, a successful strict TypeScript check and a successful production Vite build. In-memory compilation of 102 backend and test Python source files succeeded. Bytecode-generating `compileall` could not write to the protected worktree (`Read-only file system`); this is an environment failure, not a syntax failure. `git diff --check` succeeded. A redacted Gitleaks scan of the 12 changed files reported zero findings. These checks do not replace a running-browser review.
