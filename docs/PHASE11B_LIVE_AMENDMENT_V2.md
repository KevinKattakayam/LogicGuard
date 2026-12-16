# Phase 11B amendment V2: bounded Gemini generation compatibility

Status: **prepared offline; no request under this amendment has been made**. The original [frozen protocol](PHASE11B_LIVE_PROTOCOL.md) (SHA-256 `845c15b39a35a18df7528842f3a60dd9c3f5b42b2d2f5cce01013250c1e227c2`) and [Amendment V1](PHASE11B_LIVE_AMENDMENT_V1.md) remain unchanged. This amendment describes an **exploratory** continuation after the first smoke response ended with `finish_reason: "length"` and no visible content. It does not establish that the revised parameters will produce usable proposals.

## Prior attempt and cumulative budget

The owner-made first attempt is retained at `[privately retained owner path]`, SHA-256 `62737ebda46c7240b01a74c5e696b6140f64309a83b66d72a8874b3de88efe5a`. Its directory also contains one `00-attempt-intent.json` and the original protocol manifest. The amended runner must inspect these files read-only and bind their identity and hash into the new manifest. It must refuse any extra prior attempt, missing prior evidence, or changed hash. Creating a new directory does **not** reset the count.

The proposed ceiling is **16 cumulative generation attempts**: original failed smoke #1, one amended smoke #2, and fourteen frozen cases #3–#16. Exactly six development and eight same-author held-out cases remain in their original order with unchanged labels and dataset SHA-256 `eac3a43e404d27ab8436faae4e3e34981ed8d6ad96d40fbabd2a0402331a6ac8`. The owner must separately and explicitly authorize the revised parameters, 16-attempt total, and continued zero-spending condition before any amended request. The command-line acknowledgement flag is an additional guard, not authorization by itself. No automatic retries are permitted. A failed second smoke ends the run; its attempt remains consumed.

## Exact amended request profile

Only the experimental obligation-discovery call uses this profile. The authoritative V1 intent path and default `APIProvider` limits remain unchanged.

| Field | Amended value |
| --- | --- |
| Provider/model | Google Gemini Developer API, `gemini-4-hydrogen` |
| Endpoint | `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` |
| `max_tokens` | 8192 |
| `reasoning_effort` | `low` |
| Other reasoning fields | none; no `thinking_level` or `thinking_budget` |
| `temperature` and response format | `0`, `{"type":"json_object"}` |
| Per-request timeout | 90 seconds |
| Retries and tools | zero retries, no external tools |
| Data | checked-in synthetic requirement source and approved synthetic contract metadata only |
| Spending ceiling | zero; account-level free-tier eligibility must be confirmed by the owner |

[Google's OpenAI compatibility documentation](https://aistudio.google.com/docs/openai) shows `reasoning_effort: "low"` for Gemini 4 Hydrogen and says it must not be combined with `thinking_level` or `thinking_budget`. The larger token allowance is an experimental response to the observed output-budget termination; it is **not** evidence of improved model quality.

The input bound stays 20,000 bytes. The amended profile allows at most **32,768 response-envelope bytes** and **20,000 content characters**, compared with the original 20,000-byte envelope and 16,000-character content limits. This narrowly accommodates JSON envelope escaping around a response that can consume more of an 8192-token allowance. The independent `admit_batch` limit remains **20,000 serialized proposal bytes**, at most eight proposals, and the original strict declarative schema. Oversized, malformed, ungrounded, contradictory, unsupported, redundant, unreachable and unreviewed proposals retain their conservative classifications. No response can change a contract, release decision or signing authority.

## Execution and stopping

Use a distinct private output directory beside the original run, with a manifest binding this amendment's SHA-256, the original failed artifact SHA-256 and one prior attempt. Before making the amended smoke request, the runner atomically creates `phase11b-amendment-v2-claim.json` in that shared parent directory. The claim binds the one amended output path to the original artifact and amendment. A second amended directory is refused even if the first smoke fails or is interrupted. Preserve the claim as request-accounting evidence; a stale or interrupted claim requires owner review, not automatic deletion or retry. The owner first runs only `--smoke-only` under `--amendment-v2 --amendment-v2-authorized` and explicitly reviews the sanitized result. Only a successful smoke permits `--continue-evaluation` for the fourteen cases. The runner writes an intent record before each attempt, checks cumulative attempt numbers, refuses duplicate execution in an existing directory, and waits 15 seconds between case attempts. If interrupted after an intent record, count that attempt conservatively; do not retry it under a new directory. If the second smoke fails, stop and preserve its actual response without further parameter changes.

Report the original and amended artifacts together. Keep provider latency and usage separate from deterministic admission costs. A successful HTTP response or a valid JSON envelope is not proof of a useful obligation; admitted proposals still require independent reference evaluation and human review. This experimental study remains unsigned and outside `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2` release authority.
