# Optional live intent-provider validation

**Historical Phase 8C setup procedure:** Phase 8C made no external model request. The owner later completed a separate, amended [Phase 11B live obligation-discovery evaluation](PHASE11B_LIVE_EVALUATION.md). Its request limits and schema are different from the historical one-request intent-analysis procedure below. Do not reuse the old budget as current authorization. The competition demonstration uses `Run offline analysis`; its `offline-template-v1` hypotheses are deterministic templates, not LLM inference.

## Configuration and one-request limit

The optional client accepts an HTTPS OpenAI-compatible **chat-completions** URL through `LOGICGUARD_LLM_URL`, a provider-specific model identifier through `LOGICGUARD_LLM_MODEL`, and a bearer credential through `LOGICGUARD_LLM_API_KEY`. Use the complete endpoint path supplied by the provider, normally ending in `/chat/completions`. The client rejects HTTP, URL userinfo, localhost, `.local`, non-global literal IP addresses and redirects. It does not pin DNS resolution for a hostname, so configure only a provider endpoint the owner trusts.

The owner must explicitly authorize the provider, model, synthetic data transfer and spending cap before running this command. Keep the key outside the repository and shell history. For an interactive local shell, set URL and model normally, then enter the key without echo:

```bash
export LOGICGUARD_LLM_URL='https://PROVIDER_HOST/v1/chat/completions'
export LOGICGUARD_LLM_MODEL='OWNER_APPROVED_MODEL'
read -r -s -p 'Provider API key: ' LOGICGUARD_LLM_API_KEY; printf '\n'
export LOGICGUARD_LLM_API_KEY
```

Replace the two placeholders with the owner-approved endpoint and model. Do not paste the key into a command line, `.env` file, issue, screenshot, or submission artifact. The key is held only in the local process environment; `unset LOGICGUARD_LLM_API_KEY` after evaluation. The web server additionally requires `--enable-live` before its live-analysis button is enabled. The CLI command below requires `--live` explicitly and does not need the web server.

Run **one** synthetic request first, with no fallback, and inspect its exit status. This is the entire proposed Phase 8C evaluation budget; do not loop over cases without a separately approved budget:

```bash
/tmp/logicguard-judge-venv/bin/python -m scripts.logicguard intent-analyze examples/ambiguous_change_request.json --live --json > /tmp/logicguard-live-analysis.json 2> /tmp/logicguard-live-error.txt
printf 'exit=%s\n' "$?"
unset LOGICGUARD_LLM_API_KEY
```

The implementation allows at most one retry (up to **two HTTP attempts**) per invocation, with an 8-second timeout per attempt. It sends at most 20,000 bytes of validated policy metadata plus synthetic requirement text; the request asks for at most 1,000 output tokens. The client caps the HTTP response at 20,000 bytes and accepted hypotheses at eight. These are software bounds, **not a provider-side price cap**; the owner must configure a spending limit at the provider if one is required. No exact monetary ceiling can be guaranteed by this client.

## Inspecting the result

A successful response contains locally validated `hypotheses`, `ambiguities`, `conflicts`, `provider_id`, and `status`. Each model proposal must use `origin: MODEL_PROPOSAL`, `field: pending` or `approved`, a compatible enum value, and one to four source spans whose quoted text matches the supplied source. Unsupported fields, invented financial values, incompatible rules and ungrounded spans are rejected. The model cannot set policy numbers, approve a contract or decide PASS/HOLD/BLOCK. An approved reviewer must still select interpretations and approve the exact revision; distinguishing experiments run through the deterministic reference model.

Inspect `/tmp/logicguard-live-analysis.json` only if the command exited successfully. If it failed, inspect `/tmp/logicguard-live-error.txt` for a sanitized error code such as `MISSING_CONFIGURATION`, `UNSAFE_PROVIDER_URL`, `RATE_LIMITED`, `MALFORMED_RESPONSE` or `PROVIDER_TIMEOUT_OR_NETWORK`. The CLI does **not** retain the raw rejected provider response; do not claim it does. Only with a separately authorized invocation budget, an explicitly labelled diagnostic rerun may add `--offline-fallback` and omit `--json`; its output includes `provider_error` and its fallback hypotheses are offline templates. Do not count that fallback as a live result.

Before describing performance from any newly authorized intent-analysis run, independently record the actual provider/model, invocation count, elapsed time, provider-reported token usage and cost if available, each accepted or rejected hypothesis, span grounding, and comparison with `intent-analyze` (without `--live`) and `intent-experiments`. Keep any local evaluation file outside the repository until it has been reviewed and sanitized. No Phase 8C intent-analysis live result was recorded; the later Phase 11B discovery study is reported separately.
