#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Missing .env"; exit 1; }
phase(){ printf '::NEWS_UPDATE::%s|%s\n' "$1" "$2"; }
compose(){ docker compose -p work-web-news "$@"; }
diagnostics(){
  echo "[deploy] Startup/health check failed. Container state and recent logs:"
  compose ps -a || true
  compose logs --no-color --tail=100 api web || true
  echo "[deploy] Persistent data and .env were not removed."
}
phase 15 config
compose config -q
bash scripts/ensure_update_agent.sh
phase 25 api
compose build --pull api
phase 60 web
compose build --pull web
phase 85 deploy
if compose up -d --wait; then
  :
else
  rc=$?
  diagnostics
  exit "$rc"
fi
phase 95 health
compose ps
if ! compose exec -T web wget -q -O /dev/null http://127.0.0.1/ ||
   ! compose exec -T web wget -q -O /dev/null http://127.0.0.1/api/health; then
  diagnostics
  exit 1
fi
if [[ "${NEWS_SKIP_UPDATE_AGENT:-0}" != 1 ]]; then
  if ! compose exec -T api python -c 'import updater; s=updater.status(); print("[agent] API bridge: " + ("READY" if s["available"] else "UNAVAILABLE")); raise SystemExit(0 if s["available"] else 1)'; then
    diagnostics
    exit 1
  fi
fi
echo "[deploy] Portal and API health checks passed."
