# Deployment Guide – Member 1 Infrastructure

## 1. Topology

- Edge: khuongserver, 192.168.133.130
- App: market-app, 192.168.133.11
- Data: market-data, 192.168.133.12
- Gateway: 192.168.133.2
- OS: Ubuntu Server 22.04.5 LTS

## 2. Current state

This guide is a deployment plan, not evidence that all services are installed. See docs/current-status.md and docs/server-inventory.md before making changes.

## 3. Safe order of work

1. Confirm SSH access to all VMs and keep an active recovery session.
2. Confirm the administrator source IP/CIDR before writing UFW rules. UFW is currently inactive on all VMs.
3. On Data, confirm the application database and role with the Backend owner. PostgreSQL 14 is online at 192.168.133.12:5432.
4. Narrow pg_hba.conf to the exact database and role, keeping App source 192.168.133.11/32 and SCRAM-SHA-256. Validate before reload.
5. On App, receive the actual Backend source path, service user, ASGI entrypoint, API and WebSocket paths, and environment variables. Do not assume the sample unit is correct.
6. On Edge, install Nginx only after receiving a built frontend dist and confirming the backend route contract. Nginx is not installed yet.
7. Test syntax before applying changes: nginx -t for Nginx; sshd -t for SSH; review UFW numbered rules before enabling.
8. Verify service state, TCP reachability, HTTP/API/WebSocket behavior, and PostgreSQL authentication from the intended source.
9. Record real outputs in the testing checklist. Never mark an untested item as passed.

## 4. Ownership boundaries

Member 1 manages Linux hosts, network access, SSH, firewall, Nginx, PostgreSQL service configuration, systemd integration, monitoring scripts, backup/restore procedures, and infrastructure evidence. Backend, frontend, and Collector owners must provide their actual application artifacts and run commands.

## 5. Security

Never commit real environment files, credentials, tokens, SSH private keys, database dumps, or sensitive logs. Do not expose PostgreSQL 5432 or Backend 8000 to the public Internet.
