# V4 Business Change Decision Studio

LogicGuard's supported local workflow now connects a proposed synthetic refund policy to reference-only comparison, human approval, bounded candidate verification, exact evidence links and a portable release review. It remains a local authenticated prototype for the existing refund contract grammar.

## Policy comparison

Intent Review displays authoritative old/new policy snapshots and supported obligation links. The Interactive Policy Simulator uses the existing `ReferenceModel(simulation=True)` under a validated draft contract. It compares (1) a fresh synthetic refund under each snapshot and (2) a refund pending when the new policy activates. Inputs are integer minor units, with a one-trillion-minor-unit bound and a selected supported pending rule. The browser converts decimal strings exactly through `toMinor`; the server independently validates limits and interpretation values. An optional alternative approval limit changes only the simulated proposed policy. It does **not** edit the persisted draft, select an interpretation, approve a contract, execute a candidate or satisfy release obligations. The simulation returns each operation decision, status and approval provenance.

The simulator supports approval-limit changes, including increases and decreases. It holds the account cap and roles from the validated snapshots. It does not simulate arbitrary role models, user code, external targets or all possible financial histories. Existing reference-derived distinguishing experiments remain the appropriate place to compare competing approved-grammar interpretations across activation and prior-approval semantics.

## Contract evolution

The revision history endpoint reads existing SQLite revision rows; no migration was needed. It shows policy values, source hashes, selected interpretation IDs, approval contract hashes and runs bound to each revision. Older runs remain attached to their original revision. Comparison is limited to two recorded revisions of the same change request. A draft revision cannot borrow an earlier revision's approval or PASS.

## Traceability and evidence gaps

The traceability endpoint joins the exact historical run revision to its retained gate report and, when available, its evidence bundle. It provides typed nodes and edges for source identity, revision, contract, obligation, required subcase, recorded execution observation, confirmed finding, evidence artifact and copied gate decision. Links are either exact stored identities or explicitly labeled supported-grammar links. Source text grounding does not prove every implied business obligation.

The hierarchy distinguishes gate-classified subcases from the availability of complete linked observations. It reports both denominators. A missing trace, absent candidate observation or incomplete step sequence remains missing. Inapplicable and unevaluated subcases remain separate. A BLOCK can leave unrelated subcases unevaluated after a replay-confirmed violation; those rows stay visible but are not presented as tasks needed to resolve a HOLD. An unsigned review summary describes approval, revision, missing required evidence and replay-record availability without recomputing the gate.

## Release readiness passport

Evidence & Reports presents the existing V3 unsigned review JSON as a Release Readiness Passport: business change, historical revision, approved contract identity, bounded scope, copied PASS/HOLD/BLOCK decision, linked coverage, gaps, finding fingerprints and signed-artifact availability. It can be printed using the existing print style or downloaded as JSON. The Passport is a discussion and pull-request review aid, **not** cryptographically authenticated evidence. The separate signed assurance envelope and trusted public-key verification retain their existing rules. Research Lab and Oscar records remain read-only and have no release authority.

## API and trust boundary

- `POST /api/changes/{id}/simulate`: authenticated and CSRF-protected, with typed bounded input. No candidate execution or persisted mutation.
- `GET /api/changes/{id}/history`: authenticated read of actual stored revisions and their run identities.
- `GET /api/runs/{id}/traceability`: authenticated read of a historical run, exact revision, gate report and optional retained bundle.

The simulator, history, traceability graph and Passport cannot set approval or release decisions. Only the existing authenticated approval workflow and deterministic gates for `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` do so. The host subprocess worker is not a container sandbox. Trusted signatures authenticate local evidence relative to a configured key; they do not prove honest execution or independently validated business semantics.

## Adoption boundary

A backend team can attach the unsigned Passport JSON to a pull request for review; QA can inspect which bounded subcases have linked observations; a policy owner can compare supported threshold effects and approve the exact interpretation; a release reviewer can inspect the separate signed evidence and the existing gate decision. These are proposed uses of the local prototype, not measured adoption or customer validation. The current adapter and grammar target synthetic refund workflows. Integrating another business domain would require a typed contract, independent oracle reasoning, candidate adapter and separate validation before it could receive release authority.

## Judge walkthrough

Use the Guided Judge Workspace on Overview as navigation through the existing workflow. Create a synthetic ₹10,000 to ₹4,300 limit change; compare a ₹4,300.01 refund under active and creation-policy interpretations; inspect the generated reference experiment; approve the chosen semantics; run the correct and controlled stale-pending candidates; inspect the replayed finding and traceability map; download the unsigned Passport and separate signed evidence; then visit the retained Research Lab. No step auto-approves or fabricates a run.
