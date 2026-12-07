#!/usr/bin/env bash
# Deploy visu-velo on the VPS (https://velo.co-libri.org).
# Run by GitHub Actions over SSH after a push to main (.github/workflows/deploy.yml),
# or by hand on the VPS: ./deploy.sh
set -euo pipefail

cd "$(dirname "$0")"

echo "→ Fetching main"
git fetch --prune origin
git reset --hard origin/main      # the VPS clone mirrors main

echo "→ Installing dependencies"
~/.local/bin/uv pip install -q -r requirements-web.txt

echo "→ Restarting the service"
sudo systemctl restart visu-velo
sleep 2
systemctl is-active visu-velo
curl -fsS -o /dev/null http://127.0.0.1:8092/

echo "✓ Deployed $(git log -1 --format='%h %s')"
