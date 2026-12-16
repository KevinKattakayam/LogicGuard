# V12 ActTrident submission checklist

## Verified and ready

- [x] [Live hosted application](https://logicguard-judge-workspace.onrender.com/) passed the [bounded V12 HTTPS workflow](../docs/V12_LIVE_ACCEPTANCE.md). It requires no judge credential and supports fresh synthetic PASS/BLOCK/HOLD, exact guest revision, replay, Trust Graph, unsigned report, retained research and reset.
- [x] [PR #7](https://github.com/KevinKattakayam/LogicGuard/pull/7) preserved history. The approved merge `ab78ab11cfb5af2f6cc04239e1a923b93f1dd97e` passed [post-merge CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49915207226): 272 backend and 39 frontend tests, TypeScript, three builds, Docker and Chromium.
- [x] Seven hosted screens were captured at desktop, tablet and mobile widths: 21 live screenshots, no page errors or document overflow. Local constrained-container peak was 80,683,008 bytes under 512 MiB and 0.1 CPU; this is not a Render cloud measurement.
- [x] [Architecture and security boundary](../docs/V12_HOSTED_PARITY_CANDIDATE.md), [setup](../README.md), [testing evidence](TESTING_AND_BENCHMARK_EVIDENCE.md), [research limitations](../docs/V12_LIVE_ACCEPTANCE.md#boundaries-and-fallback), [AI disclosure](AI_AND_OPEN_SOURCE_DISCLOSURE.md), [Apache 2.0 license](../LICENSE) and [third-party notices](../THIRD_PARTY_NOTICES.md) are linked.
- [x] The authenticated local prototype, protected V11 rollback commit `103e1f51bb820ff37699985a4fc1c63f9bba600d`, and [GitHub Pages fallback](https://kevinkattakayam.github.io/LogicGuard/) remain available.

## Owner recording and submission actions

- [ ] Rehearse the [five-minute V12 script](../docs/V12_COMPETITION_DEMO_5_MIN.md) at 1440×900 and 100% browser zoom. Allow the free service to wake before recording.
- [ ] Record actual fresh synthetic guest runs. Show PASS, BLOCK, HOLD, confirmed replay and unsigned evidence; label four-world and earlier evidence as retained research. Do not imply a live LLM, independent semantic approval, signed guest evidence or production effectiveness.
- [ ] Review the full recording frame by frame for browser profile, notifications, personal paths, tokens, keys, private configuration and unrelated files. No private local worker or credentials belong in the video.
- [ ] Submit the repository, live URL, architecture, testing evidence and video through the competition portal. Record the final submitted links and time. Neither a video nor portal submission is claimed complete by this checklist.
