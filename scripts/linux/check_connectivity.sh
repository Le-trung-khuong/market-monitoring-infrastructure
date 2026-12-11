#!/usr/bin/env bash
set -uo pipefail

# Check TCP paths against the current Market Monitoring UFW policy.
# Usage: sudo bash check_connectivity.sh <edge|app|data>
# Optional overrides: BACKEND_IP=... DATABASE_IP=... EDGE_IP=...
ROLE="${1:-}"
EDGE_IP="${EDGE_IP:-192.168.133.130}"
BACKEND_IP="${BACKEND_IP:-192.168.133.11}"
DATABASE_IP="${DATABASE_IP:-192.168.133.12}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-3}"

PASS_COUNT=0
FAIL_COUNT=0
SKIP_COUNT=0

usage() {
  echo "Usage: $0 <edge|app|data>"
  echo "Optional environment: EDGE_IP, BACKEND_IP, DATABASE_IP, TIMEOUT_SECONDS"
}

tcp_open() {
  local host="$1" port="$2"
  timeout "${TIMEOUT_SECONDS}s" bash -c ':</dev/tcp/$1/$2' _ "$host" "$port" >/dev/null 2>&1
}

expect_open() {
  local label="$1" host="$2" port="$3" note="${4:-}"
  printf '%-36s ' "$label"
  if tcp_open "$host" "$port"; then
    echo "PASS (TCP reachable)"
    ((PASS_COUNT+=1))
  else
    echo "FAIL (expected TCP reachable)"
    [[ -n "$note" ]] && echo "  Note: $note"
    ((FAIL_COUNT+=1))
  fi
}

expect_blocked() {
  local label="$1" host="$2" port="$3"
  printf '%-36s ' "$label"
  if tcp_open "$host" "$port"; then
    echo "FAIL (connection unexpectedly reachable)"
    ((FAIL_COUNT+=1))
  else
    echo "PASS (connection blocked/unavailable)"
    ((PASS_COUNT+=1))
  fi
}

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

if ! command -v timeout >/dev/null 2>&1; then
  echo "ERROR: timeout command is required (provided by coreutils)." >&2
  exit 2
fi

echo "=== Market Monitoring connectivity check ==="
echo "Host: $(hostname)"
echo "Role: $ROLE"
echo "Time: $(date -Is)"
echo "Targets: Edge=$EDGE_IP App=$BACKEND_IP Data=$DATABASE_IP"
echo

case "$ROLE" in
  edge)
    # Edge UFW allows HTTP from the private subnet and App UFW allows
    # Backend TCP/8000 from Edge. Backend is not deployed yet, so this
    # test is expected to fail until the API starts listening.
    expect_open "Edge -> App Backend TCP/8000" "$BACKEND_IP" 8000 \
      "Backend API is not deployed/listening yet; a failure is currently expected."
    # Data UFW allows PostgreSQL only from App, never directly from Edge.
    expect_blocked "Edge -> Data PostgreSQL TCP/5432" "$DATABASE_IP" 5432
    ;;
  app)
    # App is the only permitted remote client for PostgreSQL.
    expect_open "App -> Data PostgreSQL TCP/5432" "$DATABASE_IP" 5432
    # Edge HTTP is allowed from the private subnet.
    expect_open "App -> Edge Nginx HTTP TCP/80" "$EDGE_IP" 80
    ;;
  data)
    # Collector on Data is permitted to post to the Backend API.
    # This will fail until the Backend API is deployed.
    expect_open "Data -> App Backend TCP/8000" "$BACKEND_IP" 8000 \
      "Backend API is not deployed/listening yet; a failure is currently expected."
    expect_open "Data -> Edge Nginx HTTP TCP/80" "$EDGE_IP" 80
    ;;
  *)
    usage
    exit 2
    ;;
esac

echo
printf 'Summary: %d PASS, %d FAIL, %d SKIP\n' "$PASS_COUNT" "$FAIL_COUNT" "$SKIP_COUNT"
if (( FAIL_COUNT > 0 )); then
  exit 1
fi
exit 0
