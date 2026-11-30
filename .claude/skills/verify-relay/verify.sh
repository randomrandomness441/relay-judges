#!/usr/bin/env bash
# Install, test, build, start a throwaway server, run smoke.py against it, stop it.
#   verify.sh            uses port 3199, so a server already on 3000 is left alone
#   PORT=4000 verify.sh
set -euo pipefail

SKILL="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SKILL/../../.." && pwd)"
PORT="${PORT:-3199}"
WORK="$(mktemp -d)"
SERVER=""
cleanup() {
  [ -n "$SERVER" ] && kill "$SERVER" 2>/dev/null || true
  rm -rf "$WORK"
}
trap cleanup EXIT
step() { printf '\n######## %s\n' "$1"; }

# Keyless, whatever the shell has set.
unset ANTHROPIC_API_KEY SARVAM_API_KEY RELAY_CLAUDE_MODEL
export RELAY_DATA_DIR="$WORK/data"
cd "$ROOT"

if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is in use. Run with PORT=<free port>." >&2
  exit 1
fi

step "1/5 Python 3.12 environment"
if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null; then uv venv --python 3.12 .venv; else python3.12 -m venv .venv; fi
fi
if command -v uv >/dev/null; then
  uv pip install -q --python .venv/bin/python -r backend/requirements-dev.txt
else
  .venv/bin/pip install -q -r backend/requirements-dev.txt
fi

step "2/5 Backend tests"
(cd backend && ../.venv/bin/python -m pytest -q -p no:cacheprovider)

step "3/5 Frontend build"
(cd frontend && npm ci --no-fund --no-audit && npm run build)

step "4/5 Start server on port $PORT"
(cd backend && exec ../.venv/bin/uvicorn relay.main:app --port "$PORT" >"$WORK/server.log" 2>&1) &
SERVER=$!
if ! curl -fsS --retry 30 --retry-delay 1 --retry-connrefused "http://127.0.0.1:$PORT/api/health" >/dev/null; then
  cat "$WORK/server.log"
  exit 1
fi

step "5/5 End-to-end checks"
status=0
.venv/bin/python "$SKILL/smoke.py" "http://127.0.0.1:$PORT" || status=$?
if grep -E 'Traceback|" 5[0-9]{2}' "$WORK/server.log"; then
  echo "FAIL  server log contains errors"
  status=1
fi

step "Result"
if command -v docker >/dev/null; then
  echo "Docker is installed: 'docker compose up --build' still has to be checked (see SKILL.md)."
else
  echo "NOT CHECKED: docker compose up (Docker is not installed)."
fi
[ "$status" = 0 ] && echo "Automated checks PASSED. Browser, microphone and AI mode are not covered." || echo "Automated checks FAILED."
exit "$status"
