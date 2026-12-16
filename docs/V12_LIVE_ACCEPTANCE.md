# V12 live competition acceptance

**Accepted scope:** bounded, author-controlled synthetic guest assurance at [the existing Render service](https://logicguard-judge-workspace.onrender.com/). PR [#7](https://github.com/KevinKattakayam/LogicGuard/pull/7) merged as `ab78ab11cfb5af2f6cc04239e1a923b93f1dd97e`; its tree exactly matched the reviewed candidate `cf4501041501e301700d8887870ba83a2fa941d4`. [Post-merge CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49915207226) passed 272 backend and 39 frontend tests, strict TypeScript, three production builds, Docker build, bounded assurance and 21 hosted Chromium screenshots.

After the owner manually deployed V12 to the existing service, public HTTPS `/healthz` and `/readyz` returned healthy/ready. Served HTML, JavaScript and CSS matched the approved V12 local build **byte for byte** (SHA-256: HTML `0ed03c007e458e116fd2b6ed7cdcb2f414c0a934f7125bd8216d2e1a3826f9d4`; JS `cbf5d1cc9f201ced9a4390de66e0ed2d7fe62c35e2bb9ef799b5a35ae2d0c536`; CSS `0c4790f2d8f0b3adc6f387452f588bbccf1fe1cebc8aa454981f333e17cd1533`). The public API does not expose a server commit identifier, so HTTPS alone cannot cryptographically attest the backend SHA. The owner reported the manual deployment, and V12-only API and browser behavior passed.

## Live workflow results

| Check | Observed result |
| --- | --- |
| Guest onboarding and contract | Started without private credentials, created revision 2 and guest-approved its exact hash; a new revision required approval again. |
| Policy and intent | Live reference comparison and threshold boundaries; four finite interpretations and a counterfactual comparison. These are reference expectations, not candidate observations. |
| Fresh verification | Base-scope PASS, BLOCK and zero-budget HOLD; enhanced-scope PASS. A supported policy change altered the decision, observation reason and trace count from 13 to 14. |
| Evidence and replay | BLOCK expected/observed discrepancy, CONFIRMED fresh replay, session-derived Trust Graph and unsigned JSON report download. Run records bound session, revision/hash, candidate, scope and run ID. |
| Isolation and lifecycle | Separate guest clients could not read each other's runs. A historical run became stale after revision change; old approval could not authorize the new revision. Reset removed runs and approval. |
| Error recovery | A browser-injected expired-session response cleared stale UI and allowed a new guest session. A separate 390 px test aborted one state request, retried, preserved revision 2 through refresh and reset to revision 1. The interrupted request was a controlled browser fault injection, not a recorded Render outage. |
| Security boundary | Sampled private local API, signer/key and database paths were unavailable. Invalid candidate identity and cross-session CSRF were denied. Public asset pattern checks found no private-key marker, owner workstation path or bootstrap-token assignment. These checks do not prove the absence of every sensitive value. |
| Responsive browser | Real Chromium captured seven screens at 1440, 900 and 390 px: **21 full-page screenshots**, zero page errors, zero document overflow and zero reported overflow offenders. Dense evidence tables have labeled horizontal scrolling on narrow screens. |

Live API and browser logs, all screenshots, downloaded public assets, SHA-256 inventory and a validation summary are retained in owner-controlled `logicguard-v12-live-acceptance` storage outside the repository. Local constrained Docker acceptance peaked at **80,683,008 bytes** under 512 MiB and 0.1 CPU. That is a local measurement; Render cloud memory, latency and uptime were **not** measured.

## Boundaries and fallback

The guest workspace runs only three built-in synthetic candidates and the existing `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` scopes. It has temporary in-memory sessions, unsigned evidence and session-scoped guest approval. It cannot upload code, select external targets, invoke the private host-user worker, access private signing keys or issue a production release decision. A Render Free restart loses guest state; the judge can start another session. Retained four-world research and earlier PASS/BLOCK/HOLD evidence are visibly separate from newly calculated guest runs. No independent semantic approval, production effectiveness, customer adoption or general security guarantee is claimed.

The authenticated local application and signed evidence remain on owner-controlled loopback. To roll back the hosted service, manually redeploy protected V11 commit `103e1f51bb820ff37699985a4fc1c63f9bba600d` in the **existing** Render service. The independent [GitHub Pages demonstration](https://kevinkattakayam.github.io/LogicGuard/) returned HTTP 200 after V12 deployment. No new service or paid hosting is needed.

Use the [five-minute presenter script](V12_COMPETITION_DEMO_5_MIN.md) to record a fresh, clearly labeled synthetic workflow. A competition video and final portal submission remain owner actions; neither is claimed complete here.
