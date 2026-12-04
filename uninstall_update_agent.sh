#!/usr/bin/env bash
set -euo pipefail
[[ "$EUID" = 0 ]] || { echo "Run with sudo"; exit 1; }
systemctl disable --now work-web-news-updater.timer
# Do not kill a running update; wait for completion before uninstalling.
if systemctl is-active --quiet work-web-news-updater.service || systemctl show -p ActiveState --value work-web-news-updater.service | grep -qx activating; then
  echo "Update in progress. Retry after completion."; exit 1
fi
rm -f /etc/systemd/system/work-web-news-updater.timer /etc/systemd/system/work-web-news-updater.service /usr/local/libexec/work-web-news-update-runner
systemctl daemon-reload
echo "Host agent removed. Data and logs retained."
