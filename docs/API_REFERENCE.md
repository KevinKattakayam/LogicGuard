# Orchestration API

## Experimental V7 clarification projections

Authenticated `GET /api/changes/{id}/mcap?revision={n}` reads an exact stored refund revision and returns the four supported clause combinations, two bounded reference histories, observable outcome groups and a finite question-set plan. Authenticated `GET /api/platform/research-cases/mcap-subscription` accepts optional integer `previous_grace_days` and `proposed_grace_days` from 0 through 30 and evaluates the two supported existing-subscription interpretations. Both catalogue endpoints are read-only, unsigned and non-authoritative. The response includes `release_authority: false`, `candidate_executed: false`, catalogue and reference identities, incomplete/unresolved states and subset-budget details. Unsupported values and unknown stored revisions are rejected. See [the bounded study](MCAP_EXPERIMENT.md).

V8 adds authenticated `GET /api/changes/{id}/counterfactual?revision={n}&original={interpretation_id}&alternative={interpretation_id}` for two supported refund interpretations differing in exactly one declared assumption. `GET /api/platform/research-cases/mcap-subscription/counterfactual` accepts the two supported subscription interpretation IDs and the same bounded grace-day parameters as the catalogue endpoint. Both return fixed-case reference expectations, not candidate observations. Authenticated `POST /api/changes/{id}/semantic-reviews` requires the existing CSRF header and JSON fields `revision`, `catalogue_identity`, `interpretation_id`, `question_id`, `answer`, `stance` (`AGREE`, `DISAGREE`, `UNCERTAIN`), `rationale`, and optional `requirement_source_id`. The server derives reviewer identity from the local session and atomically rejects a stale revision. `GET /api/changes/{id}/semantic-reviews?revision={n}` reads retained advisory feedback. `GET /api/runs/{id}/dossier` and `/dossier/export` project an **unsigned** version-bound review; neither endpoint signs evidence or changes the existing gate. See [V8 advisory review](V8_ADVISORY_REVIEW.md).

The authenticated `GET /api/platform/research-cases/oscar-e1-r1` route returns a fixed, curated E1-R1 research index plus local digest availability for retained evidence. It is read-only and has no release authority. A clean checkout without the owner's external evidence directory reports unavailable digests while retaining the documented case summary. There is no POST counterpart, arbitrary path parameter or target selection. See [the case study](V2E1_R1_PUBLICATION_SUMMARY.md).
The authenticated `GET /api/platform/research-cases/four-world` route projects four selected author-created V2-C cases from the retained corrected raw artifact. It returns typed histories, final observations in all four worlds, separate property outcomes and the source artifact digest. It has no POST counterpart, execution control or release authority.
The authenticated `GET /api/platform/research-cases/oarcda-matched` route reads the retained corrected synthetic comparison, checks its local primary and comparison digests and protocol binding, and returns selection, oracle-ablation, response and specification-mutation summaries. It has no execution or release-authority counterpart. The result is unsigned author-created research; local self-computed hashes do not authenticate the run.

Phase 15 adds authenticated `GET /api/platform/capabilities`. It returns a versioned, server-owned inventory of authoritative scopes, experimental reports and local CLI workflows, historical studies, and unsupported capabilities. It accepts no parameters and has no write counterpart. Experimental and imported evidence are explicitly ineligible for V1 release authority. See [Phase 15 platform](PHASE15_PLATFORM.md).

Phase 8A: `POST /api/runs` accepts `scope_id` (`BASE_TRANSITION_V1` by default or `ENHANCED_INTERACTION_V2`), `interaction_trace_budget` (0–3, default 3), and `interaction_operation_budget` (0–100, default 100). The run row persists the scope. Enhanced `report.interaction.entries` show compound coverage, raw reference and candidate effects, fresh replay, reduction and diagnosis where applicable. Signed enhanced evidence uses bundle schema 3. `/api/interactions/evaluate` remains exploratory and unsigned. Local CI adds `--scope`, `--interaction-trace-budget`, `--interaction-operation-budget`, `--expected-scope`, and `--expected-build`. Missing approval or expected identity evidence returns HOLD (exit 2). See [release readiness](../RELEASE_READINESS.md).

All routes use `/api`; OpenAPI is at `/docs` on the local backend. Errors use JSON `code` and `message` for expected state errors. Pydantic 422 errors describe invalid fields. Monetary inputs are integer minor units.

| Method | Route | Function |
|---|---|---|
| GET | `/status`, `/overview` | Safe local service status and persisted activity |
| GET/POST | `/changes` | List or create immutable revision 1 |
| GET | `/changes/{id}` | Latest revision |
| GET | `/changes/{id}/revisions/{n}` | Historical revision |
| POST | `/changes/{id}/revisions` | Create revision with `expected_revision` |
| POST | `/changes/{id}/analysis` | Offline or explicitly enabled live intent analysis |
| POST | `/changes/{id}/experiments` | Reference-executed hypothesis distinctions |
| POST | `/changes/{id}/selection` | Record hypothesis IDs by field |
| POST | `/changes/{id}/approval` | Record local reviewer action after validation |
| GET | `/candidates`, `/scenarios` | Server-controlled target allowlist and demo inputs |
| GET/POST | `/runs` | List or queue bounded run |
| GET | `/runs/{id}` | Lifecycle, stage, report and gate decision |
| GET | `/runs/{id}/coverage` | Required subcase ledger from the gate report |
| GET | `/runs/{id}/details` | Raw executions, findings, reductions and diagnoses |
| POST | `/runs/{id}/replay`, `/minimize`, `/diagnose` | Fresh bounded finding operations |
| GET | `/runs/{id}/evidence` | Versioned JSON evidence download |
| POST | `/evidence/import` | Validate and store untrusted JSON for inspection |
| GET | `/evidence/imports/{id}` | Imported record, never release authority |
| GET | `/benchmarks`, `/benchmarks/{2,3,4}` | Preserved measured artifacts |

`POST /runs` accepts a persisted change ID, exact revision, allowlisted candidate, `trace_budget` 1–100 and `operation_budget` 1–1000. Fault candidates require server `--demo` mode and explicit `demo: true`. Approval state, verdict, coverage and implementation identity are never taken from change creation payloads. Live AI requires server `--enable-live` and explicit `mode: live`; the browser cannot set the provider endpoint.

## Phase 6 authenticated routes

All `/api` routes other than `/status` and `/auth/login` require a valid local session. State-changing calls require `X-CSRF-Token`, allowed Origin when supplied, JSON for body-bearing calls, and a pre-parse 4 MB streamed-body limit. Login accepts only `{token}` and sets an HttpOnly cookie; the response supplies the session principal and CSRF token. Approval accepts only `{event_id}`; the reviewer identity comes from the session. Error codes include `AUTH_REQUIRED` (401), `CSRF_DENIED` (403), `ORIGIN_DENIED` (403), `CONTENT_TYPE_REQUIRED` (415), `REQUEST_TOO_LARGE` (413) and `BUSY` (429).

| Method | Route | Function |
|---|---|---|
| POST | `/auth/login` | Exchange configured bootstrap token for local session |
| GET | `/auth/session` | Restore principal and CSRF token |
| POST | `/auth/logout` | Invalidate current session |
| POST | `/runs/{id}/cancel` | Request bounded worker termination |
| GET | `/runs/{id}/attestation` | Download stored signed envelope, when present |
| POST | `/evidence/verify` | Inspect signed envelope with configured trusted key; never authorizes imported data |
| GET | `/audit` | Recent authenticated audit events |

Run responses now expose `manifest`, `execution_id`, `metrics`, `has_bundle` and `has_attestation`. The manifest is server-derived; browser clients cannot submit it as authority. `worker_mode` in `/status` is `local_process`; no container mode is advertised. The API will not start without a configured bootstrap token.
# Phase 7 experimental endpoint

`POST /api/interactions/evaluate` requires the authenticated session, CSRF
token, an approved latest change revision, and a server-allowlisted candidate.
The input is `{change_id, revision, candidate, trace_budget: 0..3,
operation_budget: 0..100}`. Controlled faults require server `--demo` mode.
The response includes each compound obligation, typed trace, reference and
candidate observations, replay status, and an **experimental** verdict. It is
not a signed release report and cannot authorize release. Unsupported targets,
unapproved intent and stale revisions are rejected.

## V3 authenticated review projections

| Method | Route | Result |
|---|---|---|
| GET | `/changes/{id}/impact` | Typed old/new supported policy fields, linked obligations, protected rules, reference experiments and approval identity |
| GET | `/runs/{id}/review` | Historical run revision, copied gate decision, required subcase map, confirmed findings and deterministic evidence-gap explanations |
| GET | `/runs/{id}/review/export` | Download of that same **unsigned** JSON projection |

The review endpoints are read-only and require the existing session. They neither execute a target nor recalculate PASS/HOLD/BLOCK. A missing required subcase is `NOT_EVALUATED`. The export has `release_authority=false`; use `/runs/{id}/attestation` for the separate signed local assurance envelope. See [V3 review workspace](V3_REVIEW_WORKSPACE.md).

## V4 decision-studio routes

| Method | Route | Input or result |
|---|---|---|
| POST | `/changes/{id}/simulate` | `{revision, amount_minor, pending_rule, proposed_limit_minor?}`; bounded reference-only decisions, no persisted change |
| GET | `/changes/{id}/history` | Existing revision identities, policy snapshots, approval hashes and revision-bound run summaries |
| GET | `/runs/{id}/traceability` | Exact historical change and run links, required subcase states, observation availability, finding and artifact identities |

All three routes require the existing session. Simulation additionally requires the CSRF header because it uses POST. The simulator accepts only `ACTIVE_POLICY` or `CREATION_POLICY`, positive integer minor units up to `10**12`, and an optional alternative approval limit in the same range. It does not execute a candidate. History and traceability do not mutate records. The traceability response labels exact identity links separately from supported-grammar links. All V4 responses have `release_authority=false` where applicable. See [V4 Decision Studio](V4_DECISION_STUDIO.md).

## V5 advisory review routes

| Method | Route | Input or result |
|---|---|---|
| POST | `/changes/{id}/boundaries` | `{revision, pending_rule, proposed_limit_minor?}`; at most six threshold amounts and 24 reference worlds; CSRF required |
| GET | `/changes/{id}/evidence-applicability` | Current approved revision and retained same-change run applicability classifications |
| GET | `/runs/{id}/review-plan` | Ordered advisory items grounded in retained review and traceability projections |
| GET | `/runs/{id}/compare/{other_id}` | Same-change run summaries; subcases compared only with exact approved contract and scope binding |

All routes require the existing authenticated session. The POST uses the validated policy grammar and never executes a candidate. None writes application state or decides release. Responses carry `release_authority=false`; comparisons across different contracts do not equate subcase semantics. See [V5 evidence review](V5_EVIDENCE_REVIEW.md).
# V6 experimental subscription comparison

`GET /api/platform/research-cases/subscription?previous_grace_days=7&proposed_grace_days=2&existing_rule=ACTIVE_POLICY` requires the existing local authenticated session. Grace values are integers `0..30`; `existing_rule` is `ACTIVE_POLICY` or `CREATION_POLICY`. The response contains seven fixed synthetic membership histories with complete operation outcomes, old/proposed policy identities and explicit `release_authority: false`, `candidate_executed: false`. Invalid or missing interpretation values return 422. The route has no state-changing method and does not feed the refund approval, worker, evidence signer or release gate. See [V6 semantics](V6_SUBSCRIPTION_EXPERIMENT.md).
