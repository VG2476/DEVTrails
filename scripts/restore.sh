#!/bin/sh
# Replaces the current data with a saved copy: scripts/restore.sh backups/gigkavach-....sql.gz
set -eu
cd "$(dirname "$0")/.."
[ -f "${1:-}" ] || { echo "Usage: scripts/restore.sh backups/<file>.sql.gz"; ls -1t backups/*.sql.gz 2>/dev/null | head -5; exit 1; }
printf 'This replaces all current data with %s. Type yes to continue: ' "$1"
read -r answer; [ "$answer" = yes ] || exit 1
apps="api-1 api-2 worker-1 worker-2 scheduler-1 scheduler-2"
docker compose stop $apps
gunzip -c "$1" | docker compose exec -T mysql sh -c 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot "$MYSQL_DATABASE"'
# Redis only holds copies and waiting jobs. MySQL is the record, so start it clean.
docker compose exec -T redis sh -c 'REDISCLI_AUTH=$REDIS_PASSWORD redis-cli FLUSHALL' >/dev/null
docker compose up -d
echo "Restored."
