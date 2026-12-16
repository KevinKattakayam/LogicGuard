# V11 competition submission checklist

This checklist covers the live V11 judge experience, the existing authenticated local verifier and the separate static fallback. Use the [five-minute V11 presenter sequence](../docs/V11_JUDGE_EXPERIENCE.md) and [architecture boundary](../docs/COMPETITION_ARCHITECTURE.md).

## Source and evidence ready

- [x] Reviewed V11 source merged through PR #4 without rewriting history; merged tree equals approved head `7b818d735a2a5aa433fd95a3c4d048015dc0cd90`.
- [x] Both PR CI runs and post-merge CI passed. The unchanged admission gate passed on the CI runner. Backend: 265 passed; frontend: 39 passed; strict TypeScript, three production builds, hosted inventory, Docker build and bounded assurance CI passed.
- [x] Real CI Chromium journey covered six primary hosted screens at 1440, 900 and 390 px. All 18 screenshots were visually reviewed; no document overflow offenders or page errors were reported. The owner laptop's resource gate blocked local browser acceptance **before merge**; a separate live browser journey later ran after that gate passed.
- [x] Live reference calculations, temporary guest revisions, intent comparisons, retained evidence selection, Trust Graph inspection and four-world case switching were exercised in the reviewed hosted build. Sampled privileged routes were unavailable.
- [x] The authenticated local application, `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` gate, published V10.1.0 tag and GitHub Pages fallback remain separate. The guest image does not contain the local worker, signer, private keys or mutable verification database.
- [x] [Testing and benchmark evidence](TESTING_AND_BENCHMARK_EVIDENCE.md), [AI and open-source disclosure](AI_AND_OPEN_SOURCE_DISCLOSURE.md), [license](../LICENSE), [third-party notices](../THIRD_PARTY_NOTICES.md) and [research limitations](../docs/KNOWN_LIMITATIONS.md) are linked. Historical author-created and retrospective results are labeled with their limits.

## Live deployment checked

- [x] Owner manually redeployed the **existing** Render Free service and reported commit `57d72637c81a589b3279e4198c0fdad08cb88c5b` live. The website itself does not expose a commit identity.
- [x] HTTPS page, `/healthz`, `/readyz`, hashed V11 asset, six-screen navigation, policy/intent/contract interactions, retained evidence, Trust Graph and four-world selection were checked. The live Chromium journey captured 18 desktop/tablet/mobile screenshots with no document overflow or page errors; an awaited check separately confirmed the contract history at desktop and mobile widths. Sampled restricted routes remained unavailable.
- [x] README deployment status and [hosted acceptance notes](../docs/HOSTED_JUDGE_WORKSPACE.md#v11-live-acceptance) updated with the verified live URL and limitations.

## Before submission
- [ ] Record the five-minute demonstration only after inspecting the live screen. Use 1440×900 at 100% zoom, hide notifications and browser profile, keep tokens, signing keys, workstation paths and private evidence off screen. Narrate live reference calculations as expectations and PASS/BLOCK/HOLD and four-world results as retained synthetic evidence.
- [ ] Confirm the ActTrident submission form, title, repository link, live link, video, architecture, setup, testing evidence, license, AI disclosure and research limitations. Submit only after the final privacy review.

## Rollback

The published `v10.1.0` tag, pre-V11 main commit `cdcc3449dd5f131a861dc4d524f8037aa4ecec4d`, accepted local V10 candidate and static [GitHub Pages fallback](https://kevinkattakayam.github.io/LogicGuard/) remain available. If a V11 live check fails, redeploy the previously verified V10.1 commit in the existing Render service and keep the fallback link available. Do not reset or force-push Git history.
