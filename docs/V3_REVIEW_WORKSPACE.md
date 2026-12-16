# V3 review workspace

V3 adds read-only review projections to the existing authenticated refund workflow. It does not change contract approval, candidate execution, evidence signing or the `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` release gates.

## Business policy impact

`GET /api/changes/{id}/impact` reads a validated change revision. It compares the old and new approval limit, aggregate cap and approver roles as typed values. Obligation links are derived from the existing supported planner specification; the response labels them `SUPPORTED_CONTRACT_FIELD`. Other business dependencies remain unknown. It also returns source identities, protected rule IDs, selected hypotheses and reference-derived experiments where present. Those experiments are simulations of contract interpretations, not candidate executions.

The Intent Review screen displays the policy comparison beside the original requirement, competing interpretations and approval controls. Offline analysis is deterministic. Optional provider suggestions remain unapproved until an authenticated reviewer selects supported interpretations and approves the revision. No arbitrary policy simulator or external target execution is exposed.

## Assurance coverage and evidence gaps

`GET /api/runs/{id}/review` looks up the exact historical change revision used by a run and projects the retained gate report. Each base required subcase appears separately. If a required subcase record is absent, its state is `NOT_EVALUATED`, never satisfied. Enhanced runs also show retained interaction entries or an explicit missing interaction report. Replay-confirmed findings appear as violated finding rows. The view does not reclassify the gate decision.

The evidence-gap text is deterministic. It identifies missing approval, approval/run identity mismatch, missing completed report and unresolved required subcases. Suggested next steps are limited to existing review and bounded verification workflows. Several gaps may coexist. A confirmed BLOCK remains BLOCK even if other evidence is incomplete.

`GET /api/runs/{id}/review/export` downloads the same projection as JSON with `kind=UNSIGNED_REVIEW_SUMMARY` and `release_authority=false`. It is a discussion aid, **not** a signed attestation or an imported trusted release decision. Use the existing evidence and attestation endpoints for the version-bound machine-readable assurance artifact. Content hashes establish local integrity, while trusted Ed25519 keys establish origin relative to the configured trust root; neither independently proves honest execution.

## Supported and unsupported scope

The current policy explorer supports the existing refund grammar. It does not infer arbitrary business impact, execute user-supplied logic, or claim universal contract coverage. The existing distinguishing experiments supply bounded offline policy comparison for supported ambiguity classes; a general interactive what-if simulator is not implemented. Coverage counts are denominated in retained required rows and do not establish complete correctness. Research Lab remains unsigned, read-only and non-authoritative. The external Oscar study remains a custom-harness observation with zero LogicGuard-attributable detections.

## Local checks

```bash
python3 -m scripts.research_resource_admission
[privately retained owner path] -m pytest -q tests/test_v3_review.py
the privately retained host validation procedure (unavailable in this package)
```

The guarded script checks memory and disk before copying source to a private `/tmp` directory and running the full backend, frontend and browser sequence. Review its retained log paths before claiming acceptance of a particular source revision.
