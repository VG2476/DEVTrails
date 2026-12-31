#!/bin/sh
# Stress tests the bot with many people at once. Uses its own database and never contacts Telegram.
# Usage: scripts/stress-bot.sh [people] [how many at once]
set -e
cd "$(dirname "$0")/.."
docker compose up -d --wait mysql redis >/dev/null 2>&1
docker build -q --target dev -t gigkavach-dev backend >/dev/null
exec docker run --rm --network gigkavach_default --env-file .env -v "$PWD/backend:/app:ro" gigkavach-dev python -m tools.stress_bot "$@"
