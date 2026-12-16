# Phase 6 security evaluation

The measurements below are from synthetic local fixtures on 2026-12-12. Raw summaries are in [`benchmarks/raw/phase6_security.json`](../benchmarks/raw/phase6_security.json). They do not establish production scalability or independent runtime attestation.

| Browser run | Decision | Worker wall time | Worker startup | Signing | Signed evidence | Signature verification median (3 samples) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Correct candidate | PASS | 0.724 s | 0.386 s | 0.026 s | 102,601 bytes | 0.011 s |
| Controlled stale pending candidate | BLOCK | 0.649 s | 0.276 s | 0.025 s | 278,788 bytes | 0.018 s |
| Unreviewed revision | HOLD | 0.563 s | 0.276 s | none | none | none |

The measured PASS envelope verified under the independently configured local public key and matched its contract and measured build manifest. The signed BLOCK envelope verified as authentic evidence of a BLOCK, but was not release eligible. A rehashed, altered verdict, a signature from an untrusted key, a copied signature, incomplete mandatory evidence, and an altered signed observation were rejected in the automated suite. Inspection of imported material never grants release authority.

The ASGI streaming middleware rejected requests above 4 MiB even without `Content-Length`. Authenticated API tests rejected missing sessions, forged reviewer fields, cross-origin mutations and invalid CSRF tokens. Worker tests exercised running cancellation, timeout, crash, and restart interruption; a terminated or failed worker did not publish PASS evidence. The full Chromium journey also confirmed logout followed by a state-changing request returned HTTP 401.

Execution uses an allowlisted subprocess under the same host user. Separate synthetic SQLite fixtures and bounded jobs prevent the tested reset races; they are not a container sandbox. Docker daemon access was available with environment escalation, but no pinned controlled Python base image was available and no restricted container execution was validated. A prior browser rerun intentionally started the server without `--demo`, and the controlled faulty candidate was unavailable. Another rerun omitted the documented trusted public-key environment setting, so signature inspection returned 403. Both configuration errors were corrected for the final successful browser run. The browser script also gained a wait for asynchronous revision saving after a navigation race.

The normal frontend suite uses mock API responses only for component tests. The end-to-end script used real Chromium, the built frontend, the loopback FastAPI application, SQLite persistence and the existing verification engine. The only external provider evidence remains Phase 4 local mock-transport testing. No billable LLM call was made. `npm audit` reported zero advisories when queried; no Python advisory-source audit was completed. The GitHub Actions configuration was parsed locally but was not run on GitHub.

Actual screenshots: [login](screenshots/login.png), [intent review](screenshots/intent-review-phase6.png), [PASS](screenshots/pass-report-phase6.png), [BLOCK finding](screenshots/block-finding-phase6.png), [signed evidence](screenshots/signed-evidence.png).
