#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Create .env from .env.example first"; exit 1; }
docker compose -p work-web-news config -q
docker compose -p work-web-news up -d --build --wait
docker compose -p work-web-news ps
