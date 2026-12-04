#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -f .env || { echo "Create .env from .env.example first"; exit 1; }
docker compose -p work-web-news config -q
# Build and check both images before replacing running containers.
docker compose -p work-web-news build
docker compose -p work-web-news up -d --wait
docker compose -p work-web-news ps
