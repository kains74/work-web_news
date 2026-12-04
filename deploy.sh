#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Missing .env"; exit 1; }
phase(){ printf '::NEWS_UPDATE::%s|%s\n' "$1" "$2"; }
phase 15 config
docker compose -p work-web-news config -q
# Prepare the host-side update service before Docker creates the bind mounts.
bash scripts/ensure_update_agent.sh
phase 25 api
docker compose -p work-web-news build --pull api
phase 60 web
docker compose -p work-web-news build --pull web
phase 85 deploy
docker compose -p work-web-news up -d --wait
phase 95 health
docker compose -p work-web-news ps
if [[ "${NEWS_SKIP_UPDATE_AGENT:-0}" != 1 ]]; then
  # Probe from the real API container (UID/GID and actual mounts).
  docker compose -p work-web-news exec -T api python -c 'import updater; s=updater.status(); print("[agent] API bridge: " + ("READY" if s["available"] else "UNAVAILABLE")); raise SystemExit(0 if s["available"] else 1)'
fi
