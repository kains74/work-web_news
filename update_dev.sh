#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Missing .env"; exit 1; }
git diff --quiet && git diff --cached --quiet || { echo "Local tracked changes; aborting"; exit 1; }
git pull --ff-only
bash deploy.sh
