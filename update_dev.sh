#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Missing .env"; exit 1; }
exec 9>.update.lock
flock -n 9 || { echo "Another update is in progress"; exit 1; }
git diff --quiet && git diff --cached --quiet || { echo "Local tracked changes; aborting"; exit 1; }
test "$(git branch --show-current)" = main || { echo "Expected branch main"; exit 1; }
printf '::NEWS_UPDATE::5|git\n'
export GIT_TERMINAL_PROMPT=0
export BUILDKIT_PROGRESS=plain
git pull --ff-only origin main
git rev-parse HEAD
bash deploy.sh
