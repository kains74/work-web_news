#!/usr/bin/env bash
# Run once on the DEV host, after reviewing code and selecting trusted deployment user.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(pwd -P)"
DEPLOY_USER="$1"
[[ "$EUID" = 0 ]] || { echo "Run with sudo"; exit 1; }
[[ "$DEPLOY_USER" =~ ^[a-zA-Z0-9_-]+$ && "$DEPLOY_USER" != root ]] || { echo "Specify non-root deployment user"; exit 1; }
[[ "$REPO" =~ ^/[a-zA-Z0-9_./-]+$ ]] || { echo "Unsupported project path"; exit 1; }
id "$DEPLOY_USER" >/dev/null
GROUP="$(id -gn "$DEPLOY_USER")"
runuser -u "$DEPLOY_USER" -- git -C "$REPO" rev-parse --is-inside-work-tree
runuser -u "$DEPLOY_USER" -- docker info >/dev/null
runuser -u "$DEPLOY_USER" -- docker compose version
command -v python3 >/dev/null
command -v flock >/dev/null
command -v systemctl >/dev/null
# The API can create only request markers; the host owns status and runner.
# Refuse symlinks in these fixed paths during setup.
for p in "$REPO/.update-state" "$REPO/.update-state/requests" "$REPO/.update-state/status"; do
  [[ ! -L "$p" ]] || { echo "Refusing symlink: $p"; exit 1; }
done
install -d -o "$DEPLOY_USER" -g "$GROUP" -m 0755 "$REPO/.update-state"
install -d -o 33 -g "$GROUP" -m 2770 "$REPO/.update-state/requests"
install -d -o "$DEPLOY_USER" -g 33 -m 2750 "$REPO/.update-state/status"
install -d -m 0755 /usr/local/libexec
install -o root -g root -m 0755 scripts/host_update.py /usr/local/libexec/work-web-news-update-runner
cat >/etc/systemd/system/work-web-news-updater.service <<EOF
[Unit]
Description=PULS fixed DEV web update
After=docker.service
Requires=docker.service
[Service]
Type=oneshot
User=$DEPLOY_USER
WorkingDirectory=$REPO
ExecStart=/usr/local/libexec/work-web-news-update-runner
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
systemctl enable --now work-web-news-updater.timer
systemctl start work-web-news-updater.service
echo "Host agent installed. Open ServerAdmin > Server update."
