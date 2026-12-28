#!/usr/bin/env bash
# Boot the local compose stack and check that its services stay wired.
#
# Needs Docker and a .env file (CI copies .env.example). Uses no credentials, and
# every live action stays off by default.
set -euo pipefail

cd "$(dirname "$0")/../.."

fail() {
  echo "stack boot check failed: $1" >&2
  docker compose ps -a >&2 || true
  docker compose logs --tail 80 api orchestrator state-init >&2 || true
  exit 1
}

health() {
  local container
  container="$(docker compose ps -q "$1")"
  [ -n "$container" ] && docker inspect -f '{{.State.Health.Status}}' "$container" || echo missing
}

docker compose up --detach --build

for attempt in $(seq 1 60); do
  [ "$(health api)" = healthy ] && [ "$(health orchestrator)" = healthy ] && break
  [ "$attempt" -eq 60 ] && fail "api=$(health api) orchestrator=$(health orchestrator) after 5 minutes"
  sleep 5
done

curl --fail --silent --show-error --max-time 10 http://127.0.0.1:3000/ready >/dev/null \
  || fail "/ready did not answer"

# Let a few ticks run so that state is written and the logs have something to say.
sleep 60

errors='Permission denied|Conflicting lock|unable to open database file|routes unavailable|could not convert string'
# Read the logs first: a pipe into `head` would be cut short by a noisy fault, and
# pipefail would then report that as "nothing found".
logs="$(docker compose logs --no-color api orchestrator)"
if found="$(grep -E "$errors" <<<"$logs")"; then
  sed -n '1,10p' <<<"$found"
  fail "a service logged a wiring error"
fi

orchestrator="$(docker compose ps -q orchestrator)"
docker compose stop orchestrator
code="$(docker inspect -f '{{.State.ExitCode}}' "$orchestrator")"
[ "$code" = 0 ] || fail "orchestrator exited with $code on stop"
[ -s state/state.db ] || fail "no checkpoint in state/state.db after stop"

echo "stack boot check passed"
