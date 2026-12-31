#!/bin/sh
# Measures speed, then reloads the demo data. Asks first, because it replaces what is there.
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" != --yes ]; then
  printf 'This fills the database with test payouts and then resets the demo data. Type yes to continue: '
  read -r answer; [ "$answer" = yes ] || exit 1
fi
run() { docker compose exec -T api-2 python -m tools.load_test "$@"; }
run pages
docker compose stop worker-2 >/dev/null 2>&1; run payouts "1 worker process"
docker compose up -d worker-2 >/dev/null 2>&1; sleep 6; run payouts "2 worker processes"
docker compose up -d --scale worker-2=3 worker-2 >/dev/null 2>&1; sleep 6; run payouts "4 worker processes"
docker compose up -d --scale worker-2=1 worker-2 >/dev/null 2>&1
docker compose exec -T api-2 python -m db.seed --reset
