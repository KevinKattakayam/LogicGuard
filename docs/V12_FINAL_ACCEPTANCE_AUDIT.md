# V12 final acceptance audit

**Status:** Reviewed local candidate for PR #7. V11 remains the deployed and accepted fallback. V12 has no live HTTPS acceptance and must not be merged or redeployed without owner approval of the exact final commit and fresh CI.

## Confirmed corrections

| Demonstrated problem | Cause and correction | Regression evidence |
| --- | --- | --- |
| An expired guest session could leave the old approval and runs visible. | The API emitted a session-ended event on HTTP 401, but the hosted workspace did not consume it. The workspace now clears session state, returns to Overview and offers a new guest session. | Real Chromium fault injection and recovery on the final candidate. |
| A completed run could be returned as current even if a new contract revision was saved during execution. | The run response always set `stale` to false. It now compares the stored run revision with the current revision under the session lock. | Focused race regression; full backend suite. |
| A report download after session expiry could navigate to an unhelpful JSON error. | The raw anchor bypassed hosted API error handling. The download now checks the HTTP status, triggers session expiry recovery, preserves the attachment filename and reports other failures. | Chromium download and session expiry checks; frontend suite and TypeScript check. |
| A V11 disclosure sentence could be read as claiming V12 had no fresh synthetic execution. | Historical V11 and proposed V12 capabilities are now stated separately. | Documentation review. |

## Local acceptance of the corrected candidate

- Resource admission passed unchanged before heavy work; available memory exceeded the 4 GiB threshold.
- Backend: **271 passed, one skipped** in the laptop sandbox. The skipped HTTP integration test requires loopback permission; the prior CI runner executed it, and this corrected commit still requires fresh CI.
- Frontend: **39 passed**. Strict TypeScript and all three production builds passed.
- The real hosted API journey passed: fresh PASS, BLOCK and HOLD; both scopes; a change in policy input changed the decision, observations and executed trace count; replay was CONFIRMED; revision 1 evidence became stale after revision 2; session isolation, unsigned report download, reset and sampled privileged-route denial passed.
- The constrained image built and the API and Chromium journeys passed under **512 MiB and 0.1 CPU**. Cgroup peak was **80,683,008 bytes** (about 77.0 MiB). This is a local container measurement, not Render telemetry. A readiness probe initially met an incomplete startup and then passed; no uptime or cold-start guarantee follows.
- Chromium visited seven hosted screens at **1440, 900 and 390 px**, saving 21 screenshots for the source build and 21 for the final container. Its layout checks found no document overflow or page errors. Visual review found consistent navigation, readable typography, aligned controls and bounded horizontal scrolling for dense tables. The smaller screen requires scrolling to reach detailed evidence; the table regions provide scroll instructions. No release-blocking visual defect was found.
- The earlier protected V11 local application and GitHub Pages site were not changed. This final audit reran the backend/frontend regressions but did not rerun the authenticated local Chromium journey; it must not be described as newly browser accepted here.

## Boundaries and known limitations

The guest service admits only three built-in author-controlled candidates and the two existing scopes. It retains no sessions through a service restart, has a single-process run semaphore, and uses unsigned, session-scoped approval and evidence. Fresh hosted results do not supply authenticated human semantic approval, independent research validation, signed local evidence or production release authority. Retained four-world research and the retrospective external case remain separate from fresh runs. The external case has one direct API-level candidate, two repeat observations and zero LogicGuard-attributable detections. The private host-user worker, signer, keys, local database, external targets and arbitrary code are absent from the hosted image. Pattern checks and route probes do not establish a comprehensive security guarantee.

The official [ActTrident rules](https://unstop.com/hackathons/acttrident-ai-hackathon-2026-trident-shield-2026-acttrident-1830923/) request a working prototype, source, architecture, documentation, testing evidence and a video of at most five minutes. They permit AI tools with disclosure; the reviewed requirements do not explicitly mandate a live LLM. LogicGuard's hosted reasoning is deterministic and bounded, not a live LLM claim.

## Release gate and rollback

1. Review the exact final PR #7 commit and successful fresh CI. Obtain owner approval before merge.
2. Verify the merge tree and post-merge CI. The owner manually redeploys that commit to the **existing** Render service.
3. Run the same complete guest workflow through the public HTTPS URL at desktop and mobile widths. Until it passes, the V11 service remains the accepted competition candidate.
4. For rollback, redeploy protected V11 main commit `103e1f51bb820ff37699985a4fc1c63f9bba600d` to the existing service. The independent GitHub Pages judge demonstration remains available.
