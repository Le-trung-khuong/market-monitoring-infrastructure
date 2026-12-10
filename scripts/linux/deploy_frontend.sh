#!/usr/bin/env bash
set -Eeuo pipefail
# Run on Edge only after Nginx is installed and a tested frontend dist is handed over.
DIST_DIR="${1:-}"
WEB_ROOT="${WEB_ROOT:-/var/www/market-dashboard}"
if [[ -z "$DIST_DIR" ]]; then echo "Usage: $0 /path/to/frontend/dist" >&2; exit 2; fi
if [[ ! -f "$DIST_DIR/index.html" ]]; then echo "Missing $DIST_DIR/index.html" >&2; exit 1; fi
if ! command -v rsync >/dev/null 2>&1; then echo "Install rsync: sudo apt install rsync" >&2; exit 1; fi
if ! command -v nginx >/dev/null 2>&1; then echo "Nginx is not installed; stopping before copying files." >&2; exit 1; fi
sudo install -d -o www-data -g www-data "$WEB_ROOT"
sudo rsync -a --delete "$DIST_DIR/" "$WEB_ROOT/"
sudo chown -R www-data:www-data "$WEB_ROOT"
sudo nginx -t
sudo systemctl reload nginx
echo "Frontend copied to $WEB_ROOT; verify HTTP on Edge."
