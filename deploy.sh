#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Missing .env"; exit 1; }
phase(){ printf '::NEWS_UPDATE::%s|%s\n' "$1" "$2"; }
phase 15 config
docker compose -p work-web-news config -q
phase 25 api
docker compose -p work-web-news build --pull api
phase 60 web
docker compose -p work-web-news build --pull web
phase 85 deploy
docker compose -p work-web-news up -d --wait
phase 95 health
docker compose -p work-web-news ps
