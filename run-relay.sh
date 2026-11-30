#!/bin/sh
# Start Relay on http://localhost:3000 with the keys in .env. Keys are read, never printed.
cd "$(dirname "$0")/backend" || exit 1
# Claude features stay off unless asked for: RELAY_USE_CLAUDE=1 ./run-relay.sh
names=SARVAM_API_KEY
if [ "${RELAY_USE_CLAUDE:-}" = 1 ]; then names="ANTHROPIC_API_KEY SARVAM_API_KEY"; else unset ANTHROPIC_API_KEY; fi
for name in $names; do
  value="$(sed -n "s/^$name=//p" ../.env | tr -d "\"' \r")"
  if [ -n "$value" ]; then export "$name=$value"; echo "$name: set"; else unset "$name"; echo "$name: not set"; fi
done
# Every Claude call in the app uses the same fast, low-cost model.
export RELAY_CLAUDE_MODEL=claude-haiku-5-5
exec ../.venv/bin/uvicorn relay.main:app --port "${PORT:-3000}"
