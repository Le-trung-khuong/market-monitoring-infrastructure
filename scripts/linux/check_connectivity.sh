#!/usr/bin/env bash
set -Eeuo pipefail
# Usage: ./check_connectivity.sh <edge|app|data> [BACKEND_IP] [DATABASE_IP]
ROLE="${1:-}"
BACKEND_IP="${2:-192.168.133.11}"
DATABASE_IP="${3:-192.168.133.12}"

if ! command -v nc >/dev/null 2>&1; then
  echo "Missing nc. Install with: sudo apt install netcat-openbsd" >&2
  exit 2
fi
check_tcp() {
  local label="$1" host="$2" port="$3"
  printf '%-28s ' "$label"
  if nc -z -w 3 "$host" "$port"; then echo PASS; else echo FAIL; return 1; fi
}
case "$ROLE" in
  edge) check_tcp "Edge -> Backend:8000" "$BACKEND_IP" 8000 ;;
  data) check_tcp "Data -> Backend:8000" "$BACKEND_IP" 8000 ;;
  app)  check_tcp "App -> PostgreSQL:5432" "$DATABASE_IP" 5432 ;;
  *) echo "Role must be: edge | app | data" >&2; exit 2 ;;
esac
