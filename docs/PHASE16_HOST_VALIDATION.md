# Phase 16 local-host verification gate

This procedure is for the workspace owner on an authorized Linux host with loopback sockets and Chromium available. The owner executed it successfully in an authorized local terminal on 2026-12-14. The post-fix Chromium journey was also rerun with fresh disposable state. The instructions remain reproducible commands, not a claim that every future host will behave identically. It uses synthetic data, no external AI provider, and a disposable runtime directory. Run it against the Phase 16 worktree, including its uncommitted validation changes; do not run the historical screenshot script without the output-directory variables below.

## Preflight and isolated installation

Python 3.12+, Node 22.12+, npm, curl and Git are required. Playwright and its Chromium browser are needed only for automated browser validation. Use a terminal that can install dependencies normally. From a fresh shell:

```bash
set -euo pipefail
export LG16_SOURCE=[privately retained owner path]
cd "$LG16_SOURCE"
git branch --show-current
git rev-parse HEAD
export LG16_RUN
LG16_RUN=$(mktemp -d "$HOME/logicguard-phase16-host-XXXXXX")
chmod 700 "$LG16_RUN"
python3.12 -m venv "$LG16_RUN/venv"
"$LG16_RUN/venv/bin/python" -m pip install -e '.[test]'
"$LG16_RUN/venv/bin/python" -m pip install playwright
"$LG16_RUN/venv/bin/python" -m playwright install chromium
cd frontend
npm ci --no-bin-links
npm test -- --run
npm run typecheck
npm run build
cd ..
```

Keep `LG16_RUN` private. The frontend build and dependencies are ignored generated files in this worktree; they do not alter the protected V1 branch. If installation fails, retain the command output and stop. Do not substitute another package source silently.

## Authentication, signing and browser journey

The generators refuse to overwrite existing token or key files. The browser script reads the token file without printing it. Start the backend and execute the bounded browser script in the same terminal:

```bash
cd "$LG16_SOURCE"
umask 077
"$LG16_RUN/venv/bin/python" -m scripts.bootstrap_token "$LG16_RUN/bootstrap.token"
"$LG16_RUN/venv/bin/python" -m scripts.security_keys --private "$LG16_RUN/signing.pem" --public "$LG16_RUN/trusted.pem"
export LOGICGUARD_BOOTSTRAP_TOKEN_FILE="$LG16_RUN/bootstrap.token"
export LOGICGUARD_SIGNING_KEY="$LG16_RUN/signing.pem"
export LOGICGUARD_TRUSTED_PUBKEY="$LG16_RUN/trusted.pem"
export LOGICGUARD_BROWSER_URL=http://127.0.0.1:8765
export LOGICGUARD_E2E_SCREENSHOT_DIR="$LG16_RUN/screenshots"
export LOGICGUARD_E2E_RUNTIME_DIR="$LG16_RUN/artifacts"
"$LG16_RUN/venv/bin/python" -m scripts.run_web --demo --demo-worker-delay 3 --db "$LG16_RUN/workspace.db" --port 8765 > "$LG16_RUN/server.log" 2>&1 &
LG16_SERVER_PID=$!
trap 'kill "$LG16_SERVER_PID" 2>/dev/null || true; wait "$LG16_SERVER_PID" 2>/dev/null || true' EXIT
curl --retry 15 --retry-connrefused --retry-delay 1 --fail --silent --show-error http://127.0.0.1:8765/api/status > "$LG16_RUN/status.json"
"$LG16_RUN/venv/bin/python" -m scripts.e2e_phase8b > "$LG16_RUN/browser-result.json"
```

The local application URL is <http://127.0.0.1:8765>. The script checks authenticated Research Lab inspection and narrow navigation reachability, correct enhanced PASS, original and compound BLOCK, HOLD with exported unresolved interaction evidence, signed evidence and tamper rejection, cancellation and slot recovery, stale approval, persisted history, logout and denied mutation. It captures desktop and narrow Research Lab views plus the historical journey screenshots **inside `LG16_RUN/screenshots`**, leaving checked-in screenshots unchanged. It stores downloaded test evidence in `LG16_RUN/artifacts`. Review both screenshots manually for clipping, contrast, focus visibility and status clarity; automation cannot establish those qualities by itself. A failed browser assertion is a failed validation, not a reason to edit expected output.

Stop the backend with `kill "$LG16_SERVER_PID"` and `wait "$LG16_SERVER_PID"` or exit the shell to trigger the trap. Keep `server.log`, `browser-result.json`, `status.json`, screenshots and the disposable database together for review. Treat the token, signing key, database and browser evidence as private runtime state; do not stage them.

## Isolated real-socket adapter check

After the browser server has stopped, run the separately bounded Phase 12 adapter check. It starts only the reviewed synthetic FastAPI target on `127.0.0.1:18765`, first as a correct control and then with the authored `stale_pending` fault. Each target is terminated before the next run. The script requires `MATCH`, `DISCREPANCY`, confirmed fresh-reset replay, and an unresolved transport classification after shutdown. It is experimental and unsigned.

```bash
cd "$LG16_SOURCE"
"$LG16_RUN/venv/bin/python" -m scripts.phase16_http_adapter > "$LG16_RUN/http-adapter-result.json"
```

If the port is occupied or socket operations are denied, stop and record the actual exception. This test demonstrates only local HTTP transport for the supported synthetic contract, not general external-application compatibility. Preserve the result and the exact source commit identity. Do not turn its result into V1 signed release evidence.

## Final regression and evidence verification

The owner-host run succeeded after a transient Chromium download failure and startup connection refusal. The agent subsequently reran the Chromium journey against the narrow UI fixes using a fresh disposable database; both runs are kept separately. To repeat the final checks on an authorized host, use the already installed isolated venv and worktree:

```bash
cd [privately retained owner path]
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 [privately retained owner path] -m pytest -q -p no:cacheprovider
cd frontend
npm test -- --run
npm run typecheck
npm run build
cd ..
git diff --check
sha256sum -c docs/PHASE16_POSTFIX_TESTED_SOURCE.sha256
cd [privately retained owner path]
sha256sum -c [privately retained owner path]
cd postfix-rerun-20261214T143216Z
sha256sum -c [privately retained owner path]
```

The original owner-tested source manifest is intentionally not checked against the later post-fix tree. Its digest binds the pre-fix execution; the post-fix manifest binds the final application source and browser rerun. Keep both sets of runtime artifacts private. Do not stage the token, private key, database, browser download or raw attestation.
