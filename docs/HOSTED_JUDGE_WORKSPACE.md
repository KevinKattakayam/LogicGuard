# Hosted judge workspace

The public [Render Free guest workspace](https://logicguard-judge-workspace.onrender.com/) now serves the V11 judge interface. The owner reports deploying main commit `57d72637c81a589b3279e4198c0fdad08cb88c5b`; independent HTTPS, asset, bounded API and Chromium checks confirmed V11 behavior at that URL, although the site does not expose its commit identity. The [GitHub Pages demonstration](https://kevinkattakayam.github.io/LogicGuard/) remains the independent fallback. The [V11 judge experience](V11_JUDGE_EXPERIENCE.md) adds the guided path, business-decision illustration and four-world retained projection without changing the private verifier.

## Capability boundary

| Capability | Hosted guest workspace | Authenticated local application |
| --- | --- | --- |
| Refund approval thresholds and pending-rule comparison | Live bounded reference calculations | Full local workflow |
| Intent and counterfactual review | Finite synthetic interpretations; no signoff | Authenticated review and approval |
| Contract revision history | At most eight temporary guest drafts | Persistent exact revisions and identities |
| Trust Graph and Evidence Inspector | Sanitized retained BLOCK graph and summary; no new run | Actual local run records and inspection |
| PASS, BLOCK and HOLD | Labeled prior local synthetic outcomes | New scoped gate decisions |
| Subscription comparison and research | Reference-only calculation and curated retained findings | Existing local research views |
| Candidate verification, replay, signing, downloads | Unavailable | Existing controlled local capabilities |

Only `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` can authorize a release in the local gate. Neither scope is executed on this host. The hosted process contains no worker, arbitrary subprocess interface, signing code or signing key. The Dockerfile copies only the reference modules needed by the guest API. The PASS and HOLD summaries describe accepted V10 local behavior. The BLOCK summary is a sanitized projection of the owner's retained V10.1 local synthetic browser bundle (SHA-256 `5e9cc8609e74e816a9c137104b59206cf2ae499d9053f3fc3767e3421efbbc79`). Its original and signing material stay private. It has no independent semantic approval.

## Resource and session limits

The single-process guest API has no database or persistent storage. Session state lives only in server memory under an HttpOnly, SameSite=Strict cookie and expires after 30 minutes of inactivity or on restart. It allows 48 concurrent sessions, at most 20 new sessions per minute, 120 requests per session per minute, eight revisions, a 12 KB request body and bounded monetary and grace-day inputs. POST requires exact Origin and CSRF token; unknown routes, unsupported methods and privileged local endpoints are unavailable. Host and Origin are exact allowlists, public origins must use HTTPS, and restrictive CSP/frame/referrer headers are sent. These controls bound an illustrative public service; they do not turn the host into a sandbox or a general public verification worker.

Render Free currently offers 512 MiB RAM and 0.1 shared CPU; it spins down idle services and uses an ephemeral filesystem. Cold starts can delay the first request, and a restart clears guest drafts. The service intentionally needs no durable hosted data. The container has been locally built and exercised with Docker limits of 512 MiB and 0.1 CPU. See the branch's durable validation logs for the observed memory peak; this is local measurement, not a Render uptime or performance guarantee.

## Local deployment rehearsal

From the repository root, build and run the reviewed image:

```bash
docker build -f Dockerfile.hosted -t logicguard-judge-local .
docker run --rm --name logicguard-judge-local --memory=512m --cpus=0.1 \
  -p 127.0.0.1:8012:10000 \
  -e LOGICGUARD_HOSTED_ORIGIN=http://127.0.0.1:8012 \
  logicguard-judge-local
```

Open <http://127.0.0.1:8012/>. `GET /healthz` reports process health; `GET /readyz` checks the built frontend. No credentials or keys are needed. Reset the synthetic example in Policy Studio, or clear this site's cookie for a fresh session. A process restart also clears all guest data. Use the existing resource admission check before local test and browser workloads; do not lower its limits.

For a source run after building `frontend/hosted-dist`, set `LOGICGUARD_HOSTED_ORIGIN` to the exact loopback origin, then run `uvicorn backend.app.hosted.api:app --host 127.0.0.1 --port 8012 --workers 1`. Do not bind this source run publicly.

## Render Free deployment and recovery

`render.yaml` defines one Docker web service on the free plan, one worker, health check `/readyz` and automatic deployment disabled. Render supplies `RENDER_EXTERNAL_URL`, which the API uses as its exact HTTPS origin unless an owner-set `LOGICGUARD_HOSTED_ORIGIN` overrides it. No paid database, persistent disk, token or signing key is required. After an owner-approved update, manually trigger deployment of the merged commit in the **existing** Render service. Check the actual HTTPS URL, `/healthz`, `/readyz`, all six screens, live reference calculations, retained labels, session isolation, mobile layout and absence of privileged routes. If the service sleeps, allow its normal cold start; if a draft disappears, create a fresh guest session. If readiness fails, inspect Render logs and redeploy the last reviewed commit; the Pages fallback remains independent. Do not create a second service or point this service at the local worker startup command.

## Acceptance and evidence

The local final-source backend run passed 263 tests and skipped one sandbox-dependent loopback HTTP test; that exact test passed separately on the authorized host. The frontend run passed 39 tests. Strict TypeScript, the local application build, the existing static judge build, the hosted build and the hosted asset allowlist check passed. Chromium exercised all six hosted screens and key interactions in the final container, captured 18 screenshots at 1440, 900 and 390 px, and found no document overflow, page errors or reachable privileged routes. With the container constrained to 512 MiB and 0.1 CPU, its observed memory peak after browser acceptance was 46,600,192 bytes (44.4 MiB). This is a local serving measurement, not a Render performance guarantee.

The logs, screenshot checksums and images are stored outside this repository in durable owner-controlled validation storage. These are local V10.1 acceptance results, distinct from the later owner-triggered Render deployment. The authenticated V10.1.0 application, accepted V10 fallback, original research evidence, and GitHub Pages demonstration remain separate and unchanged.

## V11 live acceptance

The V11 merged implementation and subsequent documentation-only main commit each passed GitHub Actions CI. After the owner-triggered redeploy, HTTPS root, `/healthz`, `/readyz` and the hashed V11 JavaScript asset returned 200. The asset contained the V11 guide and four-world interface; no private-key PEM marker or owner workstation path was found in that asset. This limited check does not prove absence of all secrets. The public API returned bounded reference policy outcomes, four finite intent interpretations, isolated temporary contract revisions, retained PASS/BLOCK/HOLD, advisory Trust Graph and four sanitized stored research cases. CSRF, Origin, stale revision and sampled privileged-route checks were denied as designed.

The existing Chromium journey then ran **against the live HTTPS service** after the unchanged laptop resource gate passed. It captured 18 screenshots at 1440, 900 and 390 px across six primary screens, with no document overflow offender, page error or sampled privileged route available. The first Contract Review captures showed an honest loading state while history was pending; a separate awaited browser check confirmed completed revision history and captured settled desktop and mobile screens. These results validate the advertised synthetic guest flow, not Render availability, production load or independent semantic approval. Logs, screenshots and hashes are retained in the owner's durable `logicguard-v11-validation` directory outside the repository.
