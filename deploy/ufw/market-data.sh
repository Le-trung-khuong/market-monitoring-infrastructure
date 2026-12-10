#!/usr/bin/env bash
set -Eeuo pipefail
# Run on market-data. Confirm admin CIDR and backend source first.
ADMIN_CIDR="<ADMIN_IP_OR_SUBNET>"
BACKEND_IP="192.168.133.11"
if [[ $EUID -ne 0 ]]; then echo "Run with sudo: sudo bash $0" >&2; exit 1; fi
if [[ "$ADMIN_CIDR" == *"<"* || -z "$ADMIN_CIDR" ]]; then echo "Set ADMIN_CIDR before running." >&2; exit 1; fi
ufw allow from "$ADMIN_CIDR" to any port 22 proto tcp
ufw allow from "$BACKEND_IP" to any port 5432 proto tcp
ufw default deny incoming
ufw default allow outgoing
ufw status numbered
echo "Review SSH/admin rules before running: ufw enable"
