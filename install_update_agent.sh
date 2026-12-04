#!/usr/bin/env bash
# Idempotent host setup; invoked by deploy.sh with explicit host sudo authorization.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(pwd -P)"
DEPLOY_USER="$1"
SERVICE=work-web-news-updater.service
TIMER=work-web-news-updater.timer
[[ "$EUID" = 0 ]] || { echo "Run with sudo"; exit 1; }
[[ "$DEPLOY_USER" =~ ^[a-zA-Z0-9_-]+$ && "$DEPLOY_USER" != root ]] || { echo "Specify non-root deployment user"; exit 1; }
[[ "$REPO" =~ ^/[a-zA-Z0-9_./-]+$ ]] || { echo "Unsupported project path"; exit 1; }
id "$DEPLOY_USER" >/dev/null
GROUP="$(id -gn "$DEPLOY_USER")"
runuser -u "$DEPLOY_USER" -- git -C "$REPO" rev-parse --is-inside-work-tree
runuser -u "$DEPLOY_USER" -- test -r "$REPO/.env"
runuser -u "$DEPLOY_USER" -- test -w "$REPO"
runuser -u "$DEPLOY_USER" -- docker info >/dev/null
runuser -u "$DEPLOY_USER" -- docker compose version
test -x /usr/bin/python3
command -v flock >/dev/null
command -v systemctl >/dev/null
# Refuse unsafe paths; don't recursively chown the repository or any data.
for p in "$REPO/.update-state" "$REPO/.update-state/requests" "$REPO/.update-state/status"; do
  [[ ! -L "$p" ]] || { echo "Refusing symlink: $p"; exit 1; }
done
assert_idle() {
  local state
  state="$(systemctl show -p ActiveState --value "$SERVICE" 2>/dev/null || true)"
  case "$state" in
    active|activating|deactivating|reloading) echo "Host agent is busy; do not reinstall during an update."; return 1 ;;
  esac
}
assert_idle
if systemctl is-active --quiet "$TIMER"; then
  systemctl stop "$TIMER"
  if ! assert_idle; then systemctl start "$TIMER"; exit 1; fi
fi
# Request markers are writable by API UID 33 and the deployment group.
# Status is owned by the deployment account and readable by API GID 33.
install -d -o "$DEPLOY_USER" -g "$GROUP" -m 0755 "$REPO/.update-state"
install -d -o 33 -g "$GROUP" -m 2770 "$REPO/.update-state/requests"
install -d -o "$DEPLOY_USER" -g 33 -m 2750 "$REPO/.update-state/status"
# Stable unit, runs reviewed checkout code ONLY as deployment user, not root.
# Later Git updates refresh the runner without reinstalling a root-owned executable.
cat >/etc/systemd/system/work-web-news-updater.service <<EOF
[Unit]
Description=PULS fixed DEV web update
After=docker.service
Requires=docker.service
[Service]
Type=oneshot
User=$DEPLOY_USER
WorkingDirectory=$REPO
ExecStart=/usr/bin/python3 $REPO/scripts/host_update.py
Environment=NEWS_UPDATE_FROM_AGENT=1
TimeoutStartSec=45min
UMask=0027
EOF
cat >/etc/systemd/system/work-web-news-updater.timer <<'EOF'
[Unit]
Description=Poll for PULS web update request
[Timer]
OnBootSec=5s
OnUnitInactiveSec=5s
AccuracySec=1s
Unit=work-web-news-updater.service
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl reset-failed "$SERVICE" 2>/dev/null || true
# Prime status as the deployment account. Do not wait on a queued web update
# while the manual deployment owns the update lock.
if [[ ! -e "$REPO/.update-state/requests/request" && ! -L "$REPO/.update-state/requests/request" ]]; then
  systemctl start "$SERVICE"
fi
systemctl enable --now "$TIMER"
echo "Host agent configured."
