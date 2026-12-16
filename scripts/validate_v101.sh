#!/usr/bin/env bash
# Local Ubuntu validation. Keep this directory and all logs private.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
: "${LG_PYTHON:?Set LG_PYTHON to the installed Python virtual environment executable}"
: "${LG_ARTIFACTS:?Set LG_ARTIFACTS to an absolute owner-controlled path outside the candidate}"
local_port=${LG_LOCAL_PORT:-8000}
judge_port=${LG_JUDGE_PORT:-8010}
mode=${1:-full}
case "$mode" in full|--browser-only) ;; *) echo "Unknown mode: $mode" >&2; exit 2;; esac
BROWSER_PYTHON=${LG_BROWSER_PYTHON:-/usr/bin/python3}
test "${LG_ARTIFACTS#/}" != "$LG_ARTIFACTS"
umask 077
mkdir -p "$LG_ARTIFACTS"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD"
"$LG_PYTHON" -m scripts.research_resource_admission | tee "$LG_ARTIFACTS/admission.log"
export LOGICGUARD_E2E_OUTPUT_DIR="$LG_ARTIFACTS"
secret_dir=$(mktemp -d /tmp/logicguard-v101.XXXXXX)
local_pid=
judge_pid=
cleanup() {
  for pid in "$local_pid" "$judge_pid"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
  done
  rm -rf -- "$secret_dir"
}
trap cleanup EXIT
export HYPOTHESIS_STORAGE_DIRECTORY="$secret_dir/hypothesis"
if [[ "$mode" == full ]]; then
  timeout 180s "$LG_PYTHON" -m pytest -q -rs -p no:cacheprovider | tee "$LG_ARTIFACTS/backend.log"
  (
    cd frontend
    timeout 120s npm test -- --run | tee "$LG_ARTIFACTS/frontend.log"
    npm run typecheck | tee "$LG_ARTIFACTS/typescript.log"
    npm run build | tee "$LG_ARTIFACTS/build.log"
    npm run build:judge | tee "$LG_ARTIFACTS/judge-build.log"
  )
fi
"$LG_PYTHON" -m scripts.research_resource_admission | tee "$LG_ARTIFACTS/browser-admission.log"
"$LG_PYTHON" - "$local_port" "$judge_port" <<'PORTS'
import socket
import sys

ports = [int(port) for port in sys.argv[1:]]
if len(set(ports)) != 2 or any(not 1024 <= port <= 65535 for port in ports):
    sys.exit("Choose two distinct loopback ports between 1024 and 65535.")
for port in ports:
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    except OSError as error:
        sys.exit(f"Cannot bind validation port {port}: {error}")
PORTS
export LOGICGUARD_LOCAL_URL="http://127.0.0.1:$local_port"
export LOGICGUARD_JUDGE_URL="http://127.0.0.1:$judge_port/LogicGuard"
export LOGICGUARD_BOOTSTRAP_TOKEN_FILE="$secret_dir/token"
export LOGICGUARD_SIGNING_KEY="$secret_dir/key.pem"
export LOGICGUARD_TRUSTED_PUBKEY="$secret_dir/public.pem"
unset LOGICGUARD_BOOTSTRAP_TOKEN
"$LG_PYTHON" -m scripts.bootstrap_token "$LOGICGUARD_BOOTSTRAP_TOKEN_FILE" >/dev/null
"$LG_PYTHON" -m scripts.security_keys --private "$LOGICGUARD_SIGNING_KEY" --public "$LOGICGUARD_TRUSTED_PUBKEY" >/dev/null
"$LG_PYTHON" -m scripts.run_web --demo --port "$local_port" --db "$secret_dir/demo.db" >"$LG_ARTIFACTS/server.log" 2>&1 &
local_pid=$!
wait_for() {
  local url=$1 pid=$2 ready_log=${3:-}
  for _ in $(seq 1 40); do
    kill -0 "$pid" 2>/dev/null || return 1
    if [[ -z "$ready_log" ]] || grep -q "Uvicorn running on" "$ready_log"; then
      if curl -fsS --max-time 1 "$url" >/dev/null 2>&1; then kill -0 "$pid"; return; fi
    fi
    sleep .5
  done
  return 1
}
wait_for "$LOGICGUARD_LOCAL_URL/api/status" "$local_pid" "$LG_ARTIFACTS/server.log"
timeout 240s "$BROWSER_PYTHON" -m scripts.e2e_web 2>&1 | tee "$LG_ARTIFACTS/core-browser.log"
timeout 150s "$BROWSER_PYTHON" -m scripts.e2e_research_lab 2>&1 | tee "$LG_ARTIFACTS/research-browser.log"
kill "$local_pid"
wait "$local_pid" || true
local_pid=
"$LG_PYTHON" scripts/check_judge_dist.py frontend/judge-dist | tee "$LG_ARTIFACTS/judge-artifact.log"
mkdir "$secret_dir/site"
ln -s "$PWD/frontend/judge-dist" "$secret_dir/site/LogicGuard"
"$LG_PYTHON" -m http.server "$judge_port" --bind 127.0.0.1 --directory "$secret_dir/site" >"$LG_ARTIFACTS/judge-server.log" 2>&1 &
judge_pid=$!
wait_for "$LOGICGUARD_JUDGE_URL/health.txt" "$judge_pid"
timeout 90s "$BROWSER_PYTHON" -m scripts.e2e_judge 2>&1 | tee "$LG_ARTIFACTS/judge-browser.log"
