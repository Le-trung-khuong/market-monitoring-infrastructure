#!/usr/bin/env bash
set -Eeuo pipefail
# Run on khuongserver (Edge). Set the real admin source CIDR first.
ADMIN_CIDR="<ADMIN_IP_OR_SUBNET>"
if [[ $EUID -ne 0 ]]; then echo "Run with sudo: sudo bash $0" >&2; exit 1; fi
if [[ "$ADMIN_CIDR" == *"<"* || -z "$ADMIN_CIDR" ]]; then echo "Set ADMIN_CIDR before running." >&2; exit 1; fi
ufw allow from "$ADMIN_CIDR" to any port 22 proto tcp
ufw allow 80/tcp
# Enable 443 only after TLS is configured.
# ufw allow 443/tcp
ufw default deny incoming
ufw default allow outgoing
ufw status numbered
echo "Review SSH/admin rules before running: ufw enable"
