#!/usr/bin/env bash
set -uo pipefail
SERVICES=(nginx postgresql market-api market-collector)
printf '=== HOST: %s ===\n' "$(hostname -f 2>/dev/null || hostname)"
printf '=== TIME: %s ===\n' "$(date -Is)"
printf '\n=== UPTIME / LOAD ===\n'; uptime || true
printf '\n=== MEMORY ===\n'; free -h || true
printf '\n=== DISK ===\n'; df -h / || true
printf '\n=== CPU ===\n'; nproc 2>/dev/null || true
printf '\n=== LISTENING PORTS ===\n'
if command -v ss >/dev/null 2>&1; then
  if [[ $EUID -eq 0 ]]; then ss -lntup || true; else sudo ss -lntup 2>/dev/null || ss -lntu || true; fi
fi
printf '\n=== SERVICE STATUS ===\n'
for service in "${SERVICES[@]}"; do
  load_state="$(systemctl show -p LoadState --value "$service" 2>/dev/null || echo unknown)"
  if [[ "$load_state" == not-found || -z "$load_state" ]]; then state=not-found; else state="$(systemctl is-active "$service" 2>/dev/null || true)"; [[ -n "$state" ]] || state=unknown; fi
  printf '%-20s %s\n' "$service" "$state"
done
printf '\n=== FAILED UNITS ===\n'; systemctl --failed --no-pager || true
