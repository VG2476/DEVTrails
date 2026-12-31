#!/bin/sh
# Presses every button that changes something and checks the database after each one.
# It runs on a separate copy (http://localhost:8090) that is thrown away afterwards, so your own data and your Telegram bot are never touched.
# Arguments go to Playwright. KEEP=1 leaves the copy running.
set -e
cd "$(dirname "$0")/.."
export WEB_PORT=8090 MYSQL_PORT=3317 REDIS_PORT=6390
copy() { docker compose -p gkcopy -f docker-compose.yml -f scripts/test-copy.yml "$@"; }
[ -n "$KEEP" ] || trap 'copy down --volumes --remove-orphans >/dev/null 2>&1' EXIT
copy up -d --build --wait web api-1 api-2 worker-1 worker-2 scheduler-1
(cd frontend && npx playwright test -c playwright.copy.config.js "$@")
