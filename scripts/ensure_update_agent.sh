#!/usr/bin/env bash
# Called from host deployment, never from the browser/container.
set -euo pipefail
NEWS_SKIP_UPDATE_AGENT="${NEWS_SKIP_UPDATE_AGENT:-0}"
NEWS_UPDATE_FROM_AGENT="${NEWS_UPDATE_FROM_AGENT:-0}"
INVOCATION_ID="${INVOCATION_ID:-}"
cd "$(dirname "$0")/.."
REPO="$(pwd -P)"
SERVICE=work-web-news-updater.service
TIMER=work-web-news-updater.timer

if [[ "$NEWS_SKIP_UPDATE_AGENT" = 1 ]]; then
  echo "[agent] Explicitly skipped by host operator."
  exit 0
fi
if [[ "$NEWS_UPDATE_FROM_AGENT" = 1 || ( -n "$INVOCATION_ID" && ! -t 0 ) ]]; then
  echo "[agent] Running inside systemd update; no sudo or service changes."
  exit 0
fi
DEPLOY_USER="$(id -un)"
if [[ "$EUID" = 0 ]]; then DEPLOY_USER="${SUDO_USER:-}"; fi
[[ -n "$DEPLOY_USER" && "$DEPLOY_USER" != root ]] || {
  echo "[agent] Run deployment from a trusted non-root host account with Docker access."
  exit 1
}
command -v systemctl >/dev/null || { echo "[agent] Linux systemd required."; exit 1; }
uid="$(id -u "$DEPLOY_USER")"
gid="$(id -g "$DEPLOY_USER")"
# Check the installed unit (not just whether its timer happens to exist).
ready() {
  local last now
  systemctl is-enabled --quiet "$TIMER" &&
  systemctl is-active --quiet "$TIMER" &&
  [[ "$(systemctl show -p User --value "$SERVICE")" = "$DEPLOY_USER" ]] &&
  [[ "$(systemctl show -p WorkingDirectory --value "$SERVICE")" = "$REPO" ]] &&
  systemctl cat "$SERVICE" | grep -Fxq "ExecStart=/usr/bin/python3 $REPO/scripts/host_update.py" &&
  [[ "$(stat -c '%u:%g:%a' .update-state/requests 2>/dev/null)" = "33:$gid:2770" ]] &&
  [[ "$(stat -c '%u:%g:%a' .update-state/status 2>/dev/null)" = "$uid:33:2750" ]] || return 1
  last="$(stat -c %Y .update-state/status/heartbeat 2>/dev/null)" || return 1
  now="$(date +%s)"
  (( now >= last && now - last < 30 ))
}
if ready; then
  echo "[agent] Installed, enabled and healthy."
  exit 0
fi
echo "[agent] Installing or repairing the host service."
echo "[agent] One host sudo authorization may be required; Docker permissions are not granted automatically."
if [[ "$EUID" = 0 ]]; then
  bash install_update_agent.sh "$DEPLOY_USER"
else
  command -v sudo >/dev/null || { echo "[agent] sudo unavailable; ask the host administrator to authorize setup."; exit 1; }
  if [[ -t 0 ]]; then
    sudo bash "$REPO/install_update_agent.sh" "$DEPLOY_USER"
  else
    sudo -n bash "$REPO/install_update_agent.sh" "$DEPLOY_USER" || {
      echo "[agent] Run bash update_dev.sh in an interactive host terminal with sudo access."
      exit 1
    }
  fi
fi
ready || { echo "[agent] Installation finished but the timer/heartbeat or permissions check failed."; exit 1; }
echo "[agent] Ready."
