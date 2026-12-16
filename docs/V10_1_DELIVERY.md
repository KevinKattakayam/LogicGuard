# LogicGuard V10.1 delivery guide

LogicGuard checks how an approved business rule behaves across policy activation. The local workspace connects review, bounded verification, replay, and inspectable evidence. The public judge experience explains one refund approval ambiguity and displays retained synthetic outcomes.

## Modes and deployment

| Capability | Local owner workspace | Public judge site |
| --- | --- | --- |
| Approval-limit comparison | Reference tools for supported contracts | Fixed synthetic threshold comparison |
| PASS, BLOCK, HOLD | Fresh verification under the selected scope | Labeled summary of previously accepted V10 outcomes |
| Approval, candidate execution, cancellation, replay | Authenticated local operations | No API or mutable operation |
| Signed evidence, inspector, Trust Graph, dossier | Authenticated local views and downloads | No keys, payloads, uploads, or downloads |
| Persisted records | Owner-controlled SQLite | No server or persistent storage |

Build on Ubuntu with Python 3.12 and Node 22.12 or newer. The local FastAPI service binds to loopback. It owns the SQLite state and launches a host-user subprocess for supported synthetic targets. The subprocess has the host user's access. Keep FastAPI private, including on a machine used for a hosted demonstration. For another trusted operator, use an owner-managed workstation or a separately reviewed private network with TLS and access controls. Never attach the public site to the local API.

```bash
python3.12 -m venv /tmp/logicguard-v101-venv
source /tmp/logicguard-v101-venv/bin/activate
python -m pip install -e '.[test]'
python -m scripts.research_resource_admission
(cd frontend && npm ci --no-bin-links && npm run build && npm run build:judge)
umask 077
LG_STATE=$(mktemp -d /tmp/logicguard-v101-local.XXXXXX)
export LOGICGUARD_BOOTSTRAP_TOKEN_FILE="$LG_STATE/bootstrap-token"
export LOGICGUARD_SIGNING_KEY="$LG_STATE/signing.pem"
export LOGICGUARD_TRUSTED_PUBKEY="$LG_STATE/trusted-public.pem"
python -m scripts.bootstrap_token "$LOGICGUARD_BOOTSTRAP_TOKEN_FILE"
python -m scripts.security_keys --private "$LOGICGUARD_SIGNING_KEY" --public "$LOGICGUARD_TRUSTED_PUBKEY"
python -m scripts.run_web --demo --db "$LG_STATE/demo.db"
```

Open http://127.0.0.1:8000. Read the token in private and sign in before screen capture. Use test data. To retain state across restarts, choose a private directory with owner permissions and preserve the database and trust configuration together. The environment example documents paths only.

For public hosting, deploy **only** `frontend/judge-dist/` to an approved static host with HTTPS and no API proxy. Do not deploy `frontend/dist/`, a repository checkout, FastAPI, the Python environment, runtime state, or validation captures. Use `health.txt` for a static deployment probe. Verify the landing page and hashed assets after deployment and confirm that API routes return a static-host error. Serve the HTML with revalidation and hashed assets with a longer cache lifetime. The public build needs no application worker or database. Verify provider storage/build/bandwidth charges, quotas, retention and account ownership before choosing a host.

Local health is `GET /api/status` on loopback. Readiness also requires the built UI and successful authenticated access to workspace data. If startup fails, inspect the server log locally, check for an occupied port or missing build, and ensure the token/key files are owner-only on a POSIX filesystem. If a request fails, retry the workspace load or sign in after session expiry. Do not blindly repeat an approval or run after a network interruption. Check the selected revision and run history first.

## Design review

| Screen | Prior friction | Implementation focus |
| --- | --- | --- |
| Authentication | Generic failure and no session recovery from workspace requests | Clear invalid-token and ended-session messages, duplicate-submit guard |
| Overview | Four counters compete with the next action | Recent records and workflow actions, keyboard-accessible run selection |
| Change requests and intent | Policy, reference, and review information share similar emphasis | Compact forms, prominent policy headings, distinct reference labels |
| Contracts | Revision identifiers and approval compete with supporting detail | Clearer typography, wrapping and focus across the existing revision and approval flow |
| Verification | Configuration and lifecycle feedback are dense | Consistent controls and semantic status colors, retained scope, progress, and cancellation |
| Findings | Original trace pushes the business discrepancy below it | Expected and observed decisions first, original trace expandable |
| Evidence | Dense identity and relationship details | Source-record pane, failed-load retry, inspector input protection, distinct evidence checks |
| Interaction, benchmarks and research | Dense historical and experimental tables | Compact surfaces and keyboard focus, preserve negative and unresolved results |
| Settings | Long technical values and navigation compete for space | Accessible navigation and identifiers that wrap |

## Boundaries and sequence

```mermaid
sequenceDiagram
  actor Reviewer
  participant UI as Local workspace
  participant API as Authenticated FastAPI
  participant Gate as Existing scoped gate
  Reviewer->>UI: Select interpretation and approve revision
  UI->>API: Request bounded verification
  API->>Gate: Evaluate retained reference and candidate observations
  Gate-->>API: PASS, HOLD or BLOCK
  API-->>UI: Stored decision and evidence
  Reviewer->>UI: Review graph, inspector or dossier
  Note over UI,API: Advisory views do not issue decisions
```

Only BASE_TRANSITION_V1 and ENHANCED_INTERACTION_V2 confer release authority. Feedback is a local authenticated interaction. It does not establish independent semantic signoff. Reference experiments are separate from observed candidate execution. The judge mode is a separate static entry point with no orchestration imports.

## Acceptance

Install dependencies first, then use the guarded runner. It checks available memory, swap and free disk before tests and again before browser work. It requires system Chromium with Playwright, available loopback ports 8000 and 8010 (override with LG_LOCAL_PORT and LG_JUDGE_PORT), and a writable private artifact destination. Logs and screenshots may include workstation paths. Review before any sharing.

```bash
LG_PYTHON=/tmp/logicguard-v101-venv/bin/python \
LG_ARTIFACTS=/absolute/private/validation-path \
bash scripts/validate_v101.sh
```

Previously accepted V10 recorded 261 backend and 39 frontend passes and both browser journeys. The V10 publication candidate recorded 260 backend passes with one sandbox skip and 39 frontend passes. The skipped loopback test subsequently passed on the authorized host. Neither result is V10.1 acceptance. This release also requires fresh results, visual review, and a verified static demonstration.

## Presenter and jury

1. Spend 45 seconds on the old and proposed refund limits. Show why a pending refund crosses the policy boundary.
2. Spend 50 seconds on offline interpretation review and explicit approval of the exact revision.
3. Spend 80 seconds on synthetic PASS and controlled BLOCK in the local verification workspace. Show the discrepancy and confirmed replay.
4. Spend 70 seconds on Trust Graph source records, the Independent Evidence Inspector and the distinction between signed evidence and an unsigned dossier.
5. Spend the remaining 55 seconds on HOLD, bounded scope and the separate judge site. Reference simulation is not candidate execution. Label any retained capture.

**Who decides?** The authorized gate evaluates the approved revision using the selected scope. Graph, inspector, dossier and research have advisory roles.

**What can be hosted?** The separate static judge build. The existing FastAPI worker boundary was designed for trusted local operation.

**What does the research establish?** Results are bounded to the retained synthetic experiments and their authored cases. Preserve unresolved controls and negative findings. General detection performance, independent business-semantic approval and production scalability remain unmeasured.

**Are AI tools required?** The local offline demonstration and static site run without a model provider. ChatGPT and Codex assisted design, planning, implementation and documentation as described in the submission disclosure. The owner reviews and approves release decisions and publication.

## Publication

See the [existing GitHub repository and Pages runbook](V10_1_GITHUB_PAGES.md) for the inspected branch, exact publication commands, and manual deployment. The local judge acceptance check serves the static artifact beneath `/LogicGuard/`.

Use the manifest outside the candidate as the exact staging input. After accepting V10.1 and approving rights, university requirements, attribution and licensing, refresh the hashes for any approved file changes. Keep runtime files and generated dependencies excluded. Confirm the GitHub owner, repository visibility and static hosting account before authorizing Git initialization, staging, commit, push, release tag or deployment. No hosted endpoint is claimed.

After owner authorization, initialize the separate checkout with `git init -b main`. Use `git --literal-pathspecs add --pathspec-from-file=../logicguard-v10.1-validation/INCLUDED.txt` and compare `git diff --cached --name-only` with that inventory. Inspect the staged diff and run `git diff --cached --check` before committing. Create or select the approved `LogicGuard` remote, add its confirmed URL as `origin`, and push only after publication approval. Use an owner-approved V10.1 release tag only after browser acceptance. Deploy `judge-dist` through the selected host separately. Do not connect the public deployment to local FastAPI.
