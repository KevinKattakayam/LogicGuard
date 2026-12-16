# V10 release acceptance and provenance

> **Final accepted local synthetic validation:** 261 backend and 39 frontend tests (300 total), strict TypeScript, production build, both Chromium journeys, and 21 responsive measurements passed. These are previously accepted results; the original temporary validation logs are no longer available. Historical failed or partial attempts below are retained for chronology.


The **Assurance Trust Graph subset** was accepted by an owner-authorized guarded host run. The retained validation source is `/tmp/logicguard-final-validation.hIJ6gl/source`; logs and screenshots are under its `artifacts` sibling. The following source SHA-256 values matched the recovery worktree at review time:

| File | SHA-256 |
| --- | --- |
| `backend/app/orchestration/trust_graph.py` | `5ef7849bff0747ec123062fc347f830bfb01902799831af36822a14aa4e83657` |
| `backend/app/orchestration/api.py` | `bb19922a3d46d4b5f1105a3200cf643acdf813f3ea08dbb6396cc156561fdf10` |
| `frontend/src/v10_trust_graph.tsx` | `b1119f3496f0d9fc5242c11479b3699be7313948a24a539dbdff9a6dff71f06a` |
| `scripts/e2e_web.py` | `9ea7e63de7a4adf5cc041b782b2b1be97fc3f0e3fcf831ad54d11e770831aaa3` |

This is a four-file identity check, not a whole-source attestation. A checksum-verified owner-controlled backup of the complete dirty V10 subset exists outside the checkout; the earlier V9.1 backup remains separate. Neither backup is a commit or a public release.

The accepted run passed **261 backend tests** in 41.19 seconds and **37 frontend tests** in 12 files. Strict TypeScript and production build passed. Both Chromium journeys completed. Boundary, Intent Review, version review, Assurance Trust Graph and Research Lab each measured document/viewport widths of **1440/1440, 900/900 and 390/390**; no overflow offender was reported. The core journey also asserted refund PASS, controlled BLOCK, unresolved HOLD, cancellation, confirmed replay, signed downloads and HTTP 401 after logout. The graph route returned HTTP 200, the browser selected a retained run node and checked its source record, and the unsigned dossier export contained a graph summary. The selected BLOCK run projected 52 nodes, 55 links and five advisory review issues; these are record counts, not correctness metrics.

The graph is an advisory identity and evidence projection. Its links cite retained records, and it copies the existing stored gate verdict. It cannot approve a contract, execute a target or issue a verdict. On the captured BLOCK run, four pending subcases remained not evaluated and one feedback record lacked a confirmed clause association. The screenshot shows those distinctions. The record inspector is readable at all three captured widths, although expanding a high-degree run node creates a long page; a later presentation-only change places links beyond the first five behind a disclosure control.

After that accepted run, a separate **independent evidence inspector UI** and browser assertions were added. The existing `verify_envelope` implementation, signed format and authoritative gate were not changed. Focused frontend checks passed **39/39**, TypeScript and build passed. A guarded rerun against this later source passed **260 backend tests, one skipped** and **39 frontend tests**, TypeScript and build, then stopped before Chromium because the sandbox could not bind `127.0.0.1:8000`. Its retained directory is `/tmp/logicguard-final-validation.lMgC80/`. The inspector UI, its new browser assertions and the later graph disclosure are therefore **not browser-accepted**. Run `the privately retained host validation procedure (unavailable in this package)` on an authorized host with loopback access before presenting them as validated product features. Preserve both host attempts and all earlier frozen research evidence.

The inspector requires a signed file and separately entered expected signer, contract, build and scope identities. It reports missing or mismatched expectations, but its result is always inspection-only. The configured public key is not by itself an independent trust source, and a valid signature does not prove honest execution. This layer cannot grant release eligibility. The only authoritative local scopes remain `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`.

## Final authorized host acceptance

The paragraphs above retain the earlier graph-only acceptance and failed sandbox attempt as historical records. A subsequent authorized guarded run completed against `/tmp/logicguard-final-validation.FPiBKh/source`, with logs and captures in `/tmp/logicguard-final-validation.FPiBKh/artifacts`. Its sampled source SHA-256 values matched the recovery worktree at this audit:

| File | SHA-256 |
| --- | --- |
| `frontend/src/v10_inspector.tsx` | `d4a1615d682c78d7c81f375d319482112b8f7e8357b4dfdff287edd6fc1ec145` |
| `frontend/src/v10_trust_graph.tsx` | `4befea89c45d663e019ebfb6b3107769c6d8eb74ba3748a17ad0796313fa4024` |
| `scripts/e2e_web.py` | `96a55b108a8937123c795af1250436e27d025d2a0113f68a5de63f4b15a3912d` |
| `backend/app/orchestration/api.py` | `bb19922a3d46d4b5f1105a3200cf643acdf813f3ea08dbb6396cc156561fdf10` |
| `backend/app/orchestration/trust_graph.py` | `5ef7849bff0747ec123062fc347f830bfb01902799831af36822a14aa4e83657` |

The source copy is a retained validation snapshot and this is a five-file consistency check, not proof of honest execution. The existing `v10_inspector_final_pending_backup` patch and untracked archive passed their SHA-256 checks and matched the current worktree byte-for-byte before this documentation-only update. V9.1 and earlier V10 graph backups also passed checksum verification. No checkpoint is committed.

`backend-tests.log` reports **261 passed in 38.58 s**, with no reported skips. `frontend-tests.log` reports **39 passed in 13 files**. TypeScript and production build completed; Vite emitted 350.26 kB JavaScript (97.60 kB gzip) and 25.72 kB CSS (6.01 kB gzip). Both Chromium scripts completed. The core log reports refund PASS, controlled BLOCK, unresolved HOLD, cancellation, confirmed interaction replay, signed download and post-logout HTTP 401. Its six layout groups plus the Research Lab group measured **18 + 3 = 21** document/viewport pairs at 1440/1440, 900/900 and 390/390, with empty overflow-offender lists.

Feature-level evidence is narrower than those aggregate totals. The browser selected a graph run node and found its source-record detail, exported an unsigned dossier and asserted that its graph summary had nodes, was unsigned and had no release authority. The browser uploaded a signed attestation to the new inspector, supplied four expected identities, observed a matching result, changed the expected contract and observed a mismatch result. Server logs show both inspection POSTs returned HTTP 200. The browser also exercised the separate existing trusted-key inspection, signed download and rejection of a tampered envelope. It did **not** assert the graph's extended-link disclosure was opened, missing inspector expectations, or that changing an expected field immediately removes a prior result; those behaviors have source/component or backend coverage only. The browser's matching signer/build expectations were read from the test envelope, so this interaction verifies UI behavior, **not** independent trust provisioning.

The final graph screenshots show five links initially and a disclosure for sixteen more; the selected record, reasons, source identifiers and advisory label remain readable at desktop, tablet and narrow widths. The inspector screenshots show all four entered expectations and no overflow. They were captured **after** the browser reset an expected field, so they do not display a positive inspection-result panel. The page is long on narrow screens, but meaningful text is accessible. The older signed-attestation upload remains a separate inspection path; its proximity to the new inspector may warrant later consolidation, but did not break the accepted journey.

No V10 preregistered effectiveness study was performed. The graph and inspector are engineering integration, not a proven new graph algorithm or independent semantic oracle. Preserve all earlier OARCDA, MCAP, subscription and Oscar evidence and negative results unchanged.
