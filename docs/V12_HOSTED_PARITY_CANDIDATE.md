# V12 bounded hosted assurance candidate

**Status:** This branch is a local development candidate. The existing Render URL still serves the accepted V11 workspace until the owner reviews the V12 inventory and acceptance report, approves a merge, and manually redeploys the existing service. The V10.1.0 release, authenticated local application and GitHub Pages fallback remain separate.

## What a judge can do in the V12 candidate

1. Open a temporary guest session without credentials; compare a bounded refund approval-limit change and finite intent interpretations.
2. Save up to eight synthetic contract revisions and explicitly approve the exact current revision **for this guest session only**. A new revision starts unapproved. The guest approval is not authenticated semantic signoff.
3. Choose one of three built-in, author-controlled SQLite candidates (`correct`, `stale_pending`, `revoke_approval`), either `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2`, and a trace budget of 0, 3 or 20. Run the existing planner, reference model, candidate adapter, gate and replay logic. The selected input affects fresh observations, coverage and PASS/BLOCK/HOLD.
4. Inspect expected and observed decisions, the trace timeline, confirmed discrepancies, enhanced interaction obligations, exact contract/candidate/scope/run binding and the advisory Trust Graph. Rerun an executed base trace on fresh fixtures and download unsigned JSON evidence.
5. Explore the retained four-world author-created research cases, retrospective case summary and subscription reference comparison. These are labeled separately from fresh guest runs. Reset the session at any time.

| Capability | Accepted V11 live service | V12 candidate after approval and redeploy | Authenticated local application |
| --- | --- | --- | --- |
| Policy and intent calculations | Live bounded reference calculations | Same calculations | Full local workflow |
| Contract | Temporary drafts only | Temporary exact revisions and guest-scoped approval | Authenticated reviewer and durable revision identity |
| Candidate execution | Unavailable | Three built-in synthetic candidates through the existing engine | Controlled owner-operated worker and supported candidates |
| Gate scopes | Unavailable | Fresh bounded base and enhanced guest results | Both scopes can supply local release evidence |
| Replay, findings, graph and report | Retained read-only evidence | Fresh session records, deterministic synthetic replay and unsigned JSON download; retained records separate | Full local evidence and optional signed envelope |
| Four-world and research | Retained author-created projection | Same retained, interactive projection; not a new V12 experiment | Preserved research tools and records |
| Release authority | None | None | Only authenticated local scoped gate |

## Architecture and limits

```mermaid
flowchart LR
  Browser[Guest React workspace] --> API[Bounded FastAPI routes]
  API --> Session[Ephemeral isolated session]
  Session --> Contract[Exact guest revision and approval hash]
  Contract --> Planner[Existing bounded planner]
  Planner --> Reference[Existing ReferenceModel]
  Planner --> Candidate[Built-in in-memory SQLite candidate]
  Reference --> Gate[Existing base or enhanced gate]
  Candidate --> Gate
  Gate --> Evidence[Unsigned session evidence and replay]
  Evidence --> Browser
  Private[Authenticated local worker and signer] -. not in hosted image .-> API
```

The hosted Dockerfile copies the contract, planner, reference, built-in synthetic service, verification and selected assurance modules. It does **not** copy the local orchestration worker, signer, signing key, mutable local database, external reproduction harness or private research store. The only accepted candidate identities and policy inputs are declared in server models; requests cannot upload code, choose an external target or run shell commands. The candidate SQLite database is created in memory for each execution trace. The host-user local worker remains private and is not a security sandbox.

The single-process service admits at most 48 active sessions, 20 new sessions per minute, 120 requests per session per minute, eight revisions, 12 runs per session, three manual replays per run, one executing run or replay globally, a 25-second cooperative run deadline, 12 KB request bodies, 64 KB generated run evidence and fixed monetary/trace bounds. Idle sessions expire after 30 minutes; reset clears their revisions, runs and approvals. POST requires exact Origin, HttpOnly SameSite cookie and CSRF token. The public origin must be HTTPS. A service restart or Render Free idle spin-down loses every guest session; judges can start again without private credentials.

All hosted results identify the session pseudonym, exact contract hash and revision, built-in candidate, selected scope, run ID and budgets. Historical run views are marked stale after a new revision and cannot approve it. Guest approval and evidence are unsigned and cannot authorize local or production release. The four-world projection is retained research, not a fresh candidate run; its negative findings and independent-review limits remain unchanged.

Render's [Free compute plan](https://render.com/docs/compute-plans) currently specifies 0.1 CPU and 512 MB RAM. Its [Free service limits](https://render.com/docs/free) include a 15-minute idle spin-down, an ephemeral filesystem, possible restarts and 750 shared instance-hours per month. A first request can take about a minute to wake. No paid disk or database is needed for intentionally temporary guest data. Local Docker measurements at the same CPU and memory limits are release evidence, not a guarantee of Render performance or availability.

The final local Docker acceptance image peaked at 80,683,008 bytes (about 77.0 MiB) while the guest API and Chromium journeys ran under `--memory=512m --cpus=0.1`. Both journeys passed after the container became healthy. One initial request during startup reset its connection; the health probe then returned HTTP 200 and the complete workflow passed on retry. This is a cold-start/recovery observation, not evidence of continuous availability.

The [final acceptance audit](V12_FINAL_ACCEPTANCE_AUDIT.md) records the corrected revision race, expired-session recovery, report download handling, regression results, screenshot review and remaining release gates. Its local container measurements must not be read as deployed Render measurements.

## Reproducible local acceptance

Use the unchanged resource gate before heavyweight work. From the repository root:

```bash
python3 -m scripts.research_resource_admission
python3 -m venv /tmp/logicguard-v12-venv
/tmp/logicguard-v12-venv/bin/pip install -e '.[test]' 'playwright==1.57.0'
cd frontend
npm ci
npm run typecheck
npm test -- --reporter=dot
npm run build
npm run build:judge
npm run build:hosted
cd ..
/tmp/logicguard-v12-venv/bin/python -m pytest -q
python3 scripts/check_hosted_dist.py frontend/hosted-dist
docker build -f Dockerfile.hosted -t logicguard-v12-candidate .
docker run --rm --name logicguard-v12-loopback --memory=512m --cpus=0.1 \
  -p 127.0.0.1:8013:10000 \
  -e LOGICGUARD_HOSTED_ORIGIN=http://127.0.0.1:8013 logicguard-v12-candidate
```

In a second terminal, set `LOGICGUARD_HOSTED_TEST_URL=http://127.0.0.1:8013` and `LOGICGUARD_HOSTED_ARTIFACTS` to an owner-controlled directory outside the repository. Then run `/tmp/logicguard-v12-venv/bin/python -m scripts.e2e_v12_hosted_api` and `/tmp/logicguard-v12-venv/bin/python -m scripts.e2e_hosted_judge`. The latter captures seven screens at 1440, 900 and 390 px. Inspect screenshots and `/sys/fs/cgroup/memory.peak`; check the final evidence report before any merge.

## Five-minute judge route

The [spoken presenter script](V12_COMPETITION_DEMO_5_MIN.md) gives the exact screen sequence and provenance language. Rehearse locally; record the public V12 site only after live acceptance.

Use 1440×900 at 100% zoom and hide browser profiles, notifications, tokens, keys and workstation paths. **0:00–0:35:** Explain the pending-refund policy problem in Overview. **0:35–1:15:** Change the proposed limit, show a new reference calculation and boundary. **1:15–1:55:** Compare intent interpretations, inspect the exact revision and click guest synthetic approval, explaining that it is not human semantic signoff. **1:55–3:35:** Run the correct built-in candidate for fresh PASS, the stale-pending variant for BLOCK, and a zero-budget run for HOLD. Show the actual expected/observed discrepancy and click replay on its trace. **3:35–4:20:** Inspect the run binding and Trust Graph; download the unsigned report. **4:20–5:00:** Show the retained four-world case and negative research findings, then restate the private local release-authority boundary. If Render is cold, allow wake-up before recording; never substitute a retained result for a fresh run.

## Release decision

V12 is eligible for a review PR only after full regression, all three production builds, Docker measurement, the real API/browser journeys, screenshot inspection, and security inventory pass. It is **not** deployed or a production multi-tenant service. The owner must approve the reviewed PR and redeployment separately. If any mandatory check remains incomplete at submission time, keep the accepted V11 live service and GitHub Pages fallback as the competition candidate.
