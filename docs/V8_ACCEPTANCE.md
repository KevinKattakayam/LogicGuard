# V8 guarded acceptance and evidence scope

The owner-authorized guarded run retained at `/tmp/logicguard-final-validation.Wum9yf/artifacts` completed against a copied source tree in `/tmp/logicguard-final-validation.Wum9yf/source`. The worktree HEAD was `0a73bd389b6847d1e47091b93b05bcf995a32048`; V3–V8 changes were uncommitted. The runner used resource admission, offline npm installation, a loopback server and both real Chromium scripts. The run's successful completion, test counts and reported browser values are supported by its retained logs. The retained copy and selected matching SHA-256 values provide **source-byte provenance for those selected files**, not a signed whole-tree attestation, independent execution attestation or proof of an uncompromised host.

| Selected source in retained copy | SHA-256 |
| --- | --- |
| `backend/app/intent/counterfactual.py` | `cb15fc646aa1ee04bc5acc4dbaa731a8e0803161be76eeb0bb525aa59228e438` |
| `backend/app/orchestration/dossier.py` | `86d36f780dc683903e00d96846385eeb53c70a0c74939ed84f0fa294d8633c42` |
| `backend/app/orchestration/api.py` | `a10131400fa6b7bc6471a1090a73c322e2e896cfb0e4ff54aa753b205eb79692` |
| `frontend/src/mcap.tsx` | `6db869e1786a752af0056814393f830515f77ac2d8f7428925049239d9f19f71` |
| `scripts/e2e_web.py` | `4cefbf382199dd0ca853d9139bc2aadfc7f710035dca7f566b7e74abb130273f` |
| `scripts/e2e_research_lab.py` | `c4dda796044af72ffc797c7c938ba2f4813ef5c8944d3d7be6517b977d23bf63` |

## Observed acceptance

| Check | Retained result |
| --- | --- |
| Backend `pytest -q` | 255 passed in 43.42 s; no skip shown in the retained summary |
| Frontend | 32 passed across 11 files |
| TypeScript and production build | Both passed; 340.17 kB JS and 24.47 kB CSS reported by Vite |
| Core Chromium | Completed: correct PASS, controlled BLOCK, unresolved HOLD, cancellation, confirmed interaction replay, signed evidence, downloads and logout mutation HTTP 401 |
| Research Lab Chromium | Completed: matched table, four-world case, retained Oscar case and reference-only subscription comparison |
| Responsive checks | Boundary Explorer, Intent Review, version review and Research Lab each reported 1440/1440, 900/900 and 390/390 viewport/document pixels; no offenders |

The core browser script selected two refund interpretation IDs, waited for the rendered counterfactual outcome region and changed-assumption text, posted advisory feedback, and waited for its recorded rationale. The server log independently records the corresponding GET (200), POST (201) and review-history GET (200). The script then waited for a dossier within the BLOCK run review and downloaded its unsigned JSON; the server log records dossier GET and export GET (both 200). The Research Lab script selected both subscription interpretation IDs, waited for the reference comparison, and asserted that no feedback button exists there; the server log records its counterfactual GET (200). These observations establish that the **scripted local workflow completed**, not that every possible reviewer interaction was tested. The dossier explicitly reports that MCAP feedback has no established link to the separately approved contract.

The core log (historical local artifact unavailable in this package), research log (historical local artifact unavailable in this package), backend log (historical local artifact unavailable in this package), frontend log (historical local artifact unavailable in this package) and server log (historical local artifact unavailable in this package) are the retained raw validation record. The three V8 Intent Review screenshots (historical local artifact unavailable in this package) include desktop, tablet and narrow variants with the actual counterfactual and local feedback. Research Lab and version-review captures are in the same artifact directory. No image was generated for this record.

Earlier failed attempts, frozen E1-R1/OARCDA/V6/MCAP protocols, original and amended results remain unchanged. The accepted run does not provide independent business-semantics approval, production scalability, Docker isolation, remote CI execution or honest-runtime attestation.
