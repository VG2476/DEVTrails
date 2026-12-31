#!/bin/sh
# One command to start everything. Safe to run again. (--env-only just creates .env)
set -eu
cd "$(dirname "$0")/.."
docker info >/dev/null 2>&1 || { echo "Please start Docker first."; exit 1; }
[ -f .env ] || { umask 077; cp .env.example .env; }
chmod 600 .env
random() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1"; }
# Fill in every secret that is missing or still says change-me. Existing values are kept.
for key in MYSQL_ROOT_PASSWORD MYSQL_PASSWORD REDIS_PASSWORD REPLICATION_PASSWORD APP_SECRET ADMIN_PASSWORD DEMO_PASSWORD WEBHOOK_SECRET; do
  current=$(sed -n "s/^$key=//p" .env | tail -1)
  if [ -z "$current" ] || [ "$current" = change-me ]; then
    size=20; [ "$key" = APP_SECRET ] && size=48
    { grep -v "^$key=" .env || true; echo "$key=$(random $size)"; } > .env.new
    cat .env.new > .env; rm .env.new
  fi
done
[ "${1:-}" = --env-only ] && exit 0
mkdir -p backups
docker compose build -q
docker compose up -d --wait --wait-timeout 300 web api-1 api-2 worker-1 worker-2 scheduler-1 scheduler-2 mysql-standby backup
docker compose up -d standby-setup
port=$(sed -n 's/^WEB_PORT=//p' .env | tail -1)
echo
echo "GigKavach is running at http://localhost:${port:-8080}"
echo "Log in as admin@gigkavach.local (password: ADMIN_PASSWORD in .env)"
echo "or as demo@gigkavach.local (password: DEMO_PASSWORD in .env)."
