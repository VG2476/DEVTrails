#!/bin/bash
# Runs inside the backup container.
set -uo pipefail
while true; do
  file="/backups/gigkavach-$(date -u +%Y%m%d-%H%M).sql.gz"
  if mysqldump -hmysql -uroot --single-transaction --set-gtid-purged=OFF --triggers "$MYSQL_DATABASE" | gzip > "$file.part"; then
    mv "$file.part" "$file"; echo "saved $file"
  else
    rm -f "$file.part"; echo "backup failed; trying again in an hour"
  fi
  ls -1t /backups/gigkavach-*.sql.gz 2>/dev/null | tail -n +25 | xargs -r rm --
  sleep 3600
done
