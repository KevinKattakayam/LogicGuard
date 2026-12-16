# Phase 16 integrated candidate — final local release assessment

**Decision: READY FOR THE DECLARED LOCAL DEMONSTRATION AND COMPETITION SUBMISSION SCOPE.** This is bounded synthetic-refund assurance, not production readiness, universal correctness, independent oracle validation, or authorization to publish. The protected reconstructed V1 release candidate remains separately available; the integrated Phase 16 candidate is the recommended demonstration candidate after the owner's host run and the post-fix Chromium rerun. Publication, licensing and submission remain owner actions.

## Identity and evidence

Phase 16 branched from Phase 15 commit `c20b4a85bc6926d409b3beefc64a94ee4cf2f278`. That HEAD alone is **not** the tested source identity: the owner exercised an uncommitted Phase 16 tree. [The owner-tested source manifest](PHASE16_OWNER_TESTED_SOURCE.sha256) hashes 233 implementation, build-configuration, fixture and test files in that tree; its own SHA-256 is `7a849dac4c9037edbba7c1fa0f404589483feb0ac9af525881ddb272036f403d`. [The host-evidence manifest](PHASE16_OWNER_HOST_EVIDENCE.sha256), SHA-256 `6ddf67174678444a10cf538affee37fe4570ecbe36b4bd8283e60ddfcf57af61`, covers 21 retained result, evidence and screenshot files under the owner's private `[privately retained owner path]` directory. The raw files, bootstrap token, private key and database remain outside Git.

The original signed BLOCK envelope's candidate-build manifest names the Phase 15 HEAD because it binds the allowlisted candidate source, not the whole uncommitted UI and validation-script tree. The separate source manifest records the larger tested tree. The Ed25519 envelope verified against the retained public key with matching contract, candidate build and enhanced scope. Its stored BLOCK decision was correctly **not** release eligible. Altering its decision field caused `attestation content digest mismatch`. The HOLD evidence retained two unresolved interaction entries. Signature validity proves integrity under the configured local key, not independent runtime attestation.

The exact Phase 16 UI changes are separately covered by [the post-fix source manifest](PHASE16_POSTFIX_TESTED_SOURCE.sha256), SHA-256 `f575ab8ea05d19ba966d1fa523e561aaa37dc87cb880fd4f7c188f3cd8e17e94`, and a fresh disposable Chromium run. Its [20-file evidence manifest](PHASE16_POSTFIX_HOST_EVIDENCE.sha256) has SHA-256 `828af1b02ab9ea3c0f5628de8b90c4e9eba6d55b7b43c44c27fb2dfbd5988901`; files are private under `[privately retained owner path]`. The owner artifacts were not overwritten. Original screenshots are historical pre-fix evidence.

## Capabilities and authority

| Category | Actual capability | Authority |
| --- | --- | --- |
| Authoritative | Approved synthetic two-policy refund contract, offline intent experiments, base/enhanced CTDWS, replay, diagnosis, scoped PASS/HOLD/BLOCK, Ed25519 evidence, local CI | Only eligible current contract/build/scope-bound evidence can satisfy the existing V1 gate. |
| Integrated workspace | Authenticated overview, contract review, verification, findings, evidence and Research Lab inspection | Browser journey passed; the Research Lab route is read-only and cannot promote evidence. |
| Executable experimental | Bounded concurrency, source alignment, local typed adapter, correction candidates, policy-configuration rollback | CLI/fixture scope; unsigned and never V1 release authority. |
| Historical research | Phase 11B live model study and earlier benchmarks | Reviewed summaries only; private response bodies are not served. |
| Unsupported | Arbitrary target verification, container security sandbox, production multi-user service, independent runtime attestation or oracle approval | No positive release claim. |

`POST /api/runs` still accepts only the existing scopes and controlled candidates. Neither experimental nor imported evidence can satisfy the signed V1 release gate. No production route was added for the local HTTP adapter.

## Newly executed validation

| Check | Actual outcome | Boundary |
| --- | --- | --- |
| Owner clean isolated host Python install, Playwright/Chromium install and frontend `npm ci --no-bin-links` | Succeeded; initial Chromium download failed then recovered | Installed from the uncommitted Phase 16 source, not from a new release commit. |
| Complete backend suite using the owner-installed venv and loopback permission | **173 passed**, no skip or warning, 60.78 s | The restricted sandbox run separately yielded 172 passed, 1 loopback skip and 6 Hypothesis cache warnings. |
| Frontend after narrow UI fixes | **7 passed** in 3 test files; strict TypeScript and Vite production build passed | Build output is generated and ignored. |
| Python source compile and Git whitespace | Passed; see final validation commands below | No historical artifact overwritten. |
| Original owner Chromium journey | PASS correct; BLOCK original transition; BLOCK compound interaction; HOLD insufficient interaction budget; CANCELLED without evidence; stale run HTTP 409; unreviewed revision HOLD/UNRESOLVED_INTENT; post-logout mutation HTTP 401 | Automated browser assertions, not independent visual or semantic review. |
| Post-fix fresh Chromium journey | Same classifications and status codes; signed attestation 657,097 bytes; narrow navigation and single lifecycle label additionally asserted | Fresh disposable database and signing key. |
| Signed evidence offline audit | Trusted signature and bindings valid for BLOCK; tampered decision rejected; HOLD bundle carried two unresolved interactions | No positive release claim for the BLOCK envelope. |
| Real socket adapter | Correct synthetic target MATCH; `stale_pending` DISCREPANCY at operation 2; three operations each; fresh-reset replay CONFIRMED; stopped target UNRESOLVED_TRANSPORT_FAILURE | `EXPERIMENTAL_LOCAL_HTTP_ONLY`, unsigned, one separately implemented synthetic target. |

The browser script also asserted offline intent experiments, approved revision, displayed interaction coverage, replay and diagnosis, signed-attestation inspection and tamper rejection, cancellation with no verdict/bundle/attestation, worker-slot recovery, persistence after reload, historical revision warning, and logout. It did not prove keyboard accessibility, arbitrary screen sizes or security against an external adversary. The original host status confirmed local-process worker, enabled signing and no live provider call. A startup connection refusal recovered under the documented curl retry.

The owner-provided enhanced PASS, BLOCK, HOLD, evidence, tablet, experiments, approval and historical-run screenshots, plus the Research Lab desktop and narrow views, were reviewed. The post-fix desktop screenshot confirms that candidate and scope selectors fit, lifecycle text is no longer repeated, base and interaction replay counts are distinguished, and an unchanged `UNREDUCED` witness does not repeat its timeline. The narrow Research Lab has no document-width overflow; an off-screen navigation item was clicked successfully. The historical-revision warning clearly separates revision 1 evidence from the current unreviewed revision 2. Diagnosis still offers a dense raw technical view in the interaction panel; the dedicated Findings & Diagnosis page provides readable world cards. This is a minor usability limit, not an altered assurance result.

## Security and dependency review

The local API uses session, CSRF, origin and body checks, controlled candidate/scope selection, persisted run states, bounded workers, revision-bound approval and measured candidate identity. The worker is an allowlisted **host-user subprocess**, not a sandbox. The local token identifies its possessor, not an externally verified reviewer. Docker restricted execution was unavailable. The Phase 12 adapter retains loopback destination, path/method, size and timeout restrictions. Real socket evidence establishes that these paths execute locally, not that arbitrary or production applications are safe.

Gitleaks full local Git history and Phase 16 worktree scans each reported the previously reviewed synthetic `key_id` digest in `benchmarks/raw/phase7_trust_validation.json`. It is derived from the public Ed25519 key, not private material; no new secret finding was reported. A scanner cannot prove absence of every secret. An offline cached `npm audit --offline` on 2026-12-14 reported zero known advisories across 125 entries in the available cache. `pip-audit` is not installed in the isolated host venv; no fresh comprehensive Python advisory result is claimed. Earlier Phase 8B dependency findings remain historical.

Runtime tokens, keys, databases, private live model responses, browser downloads, virtual environments and generated bundles are excluded from the reviewed publication files. The SHA-256 manifests contain only digest and relative-file metadata; they do not publish raw runtime content. A source-code license decision is outstanding. Remote GitHub Actions and independent external review have not run.

## Research and competition interpretation

The benchmark defects and contracts are author-created. CTDWS has not consistently outperformed fixed regression plans: Phase 12 fixed regression used fewer operations for its four faults, and Phase 14 fixed selection detected 10/10 authored pairs at the primary bound versus 8/10 for directed ordering. Concurrent assurance is bounded and experimental. Phase 11B used one model and fourteen synthetic cases under an amended exploratory protocol; author audit found a false semantic admission. Case signatures and schema guidance limit independent-discovery claims. Phase 11C alignment covers a bounded language fragment. Phase 13 correction validation does not establish universal repairs. Phase 14 rollback concerns policy configuration only. No research result independently authorizes V1 release.

The integrated Phase 16 candidate is suitable for a local competition demonstration centered on the offline authoritative workflow and compound fault. The protected V1 checkpoint remains a simpler fallback. The [judge guide](JUDGE_GUIDE.md), [host procedure](PHASE16_HOST_VALIDATION.md), [reviewer protocol](PHASE16_REVIEWER_PROTOCOL.md), and [submission checklist](../submission/SUBMISSION_CHECKLIST.md) give reproduction and remaining owner steps. Record the real video, decide the source license and review the public file list before any separately authorized publication or submission.
