#!/bin/sh
# Runs the backend tests against real MySQL and Redis containers. Arguments go to pytest.
set -e
cd "$(dirname "$0")/.."
docker compose up -d --wait mysql redis
docker compose exec -T mysql sh -c 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot -e "GRANT ALL ON \`gigkavach\_test\_%\`.* TO \`$MYSQL_USER\`@\`%\`"'
docker build -q --target dev -t gigkavach-dev backend >/dev/null
[ $# -eq 0 ] && set -- -n 4 -q
exec docker run --rm --network gigkavach_default --env-file .env -v "$PWD/backend:/app:ro" gigkavach-dev python -m pytest "$@"
