#!/bin/sh
# Replays three years of real past weather through the payout rules and rewrites the report.
# The weather is downloaded once, into .cache/weather. Nothing in the database is read or changed.
set -eu
cd "$(dirname "$0")/.."
mkdir -p .cache/weather
docker build -q --target dev -t gigkavach-dev backend >/dev/null
docker run --rm --user "$(id -u):$(id -g)" -e APP_ENV=test -v "$PWD/backend:/app:ro" -v "$PWD/.cache/weather:/data" \
  gigkavach-dev python -m tools.backtest /data > .cache/weather-replay.md
mv .cache/weather-replay.md docs/test-results/weather-replay.md
echo "Written to docs/test-results/weather-replay.md"
