#!/bin/bash
# Copies the main database to the standby once, then keeps it following along.
set -euo pipefail
main() { mysql -hmysql -uroot "$@"; }
standby() { mysql -hmysql-standby -uroot "$@"; }
if standby -N -e "SELECT service_state FROM performance_schema.replication_connection_status" 2>/dev/null | grep -q ON ||
   standby -e "SHOW REPLICA STATUS\G" | grep -q "Replica_IO_Running: Yes"; then
  echo "standby is already following the main database"; exit 0
fi
main -e "CREATE USER IF NOT EXISTS 'replicator'@'%' IDENTIFIED BY '$REPLICATION_PASSWORD';
         ALTER USER 'replicator'@'%' IDENTIFIED BY '$REPLICATION_PASSWORD';
         GRANT REPLICATION SLAVE ON *.* TO 'replicator'@'%';"
standby -e "STOP REPLICA; SET GLOBAL super_read_only = OFF; SET GLOBAL read_only = OFF; RESET REPLICA ALL; RESET BINARY LOGS AND GTIDS;"
mysqldump -hmysql -uroot --all-databases --single-transaction --set-gtid-purged=ON --triggers --routines --events | standby
standby -e "FLUSH PRIVILEGES;
  CHANGE REPLICATION SOURCE TO SOURCE_HOST='mysql', SOURCE_USER='replicator', SOURCE_PASSWORD='$REPLICATION_PASSWORD',
    SOURCE_AUTO_POSITION=1, GET_SOURCE_PUBLIC_KEY=1, SOURCE_CONNECT_RETRY=5, SOURCE_RETRY_COUNT=86400;
  START REPLICA;
  SET PERSIST read_only = ON; SET PERSIST super_read_only = ON;"
echo "standby is now following the main database"
