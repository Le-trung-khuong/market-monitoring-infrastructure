# Market Monitoring – Ubuntu Infrastructure

Private repository for the Linux infrastructure work of the Market Monitoring project.

## Server topology (verified 2026-12-10)

| Role | Hostname | IPv4 | Main responsibility | Verified state |
|---|---|---:|---|---|
| Edge | khuongserver | 192.168.133.130/24 | Nginx / frontend / reverse proxy | Ubuntu 22.04.5; Nginx is not installed yet |
| App | market-app | 192.168.133.11/24 | FastAPI / Alert Engine / WebSocket | Ubuntu 22.04.5; PostgreSQL is not installed here |
| Data | market-data | 192.168.133.12/24 | PostgreSQL / Collector | Ubuntu 22.04.5; PostgreSQL 14 is online |

Network gateway: 192.168.133.2. All VMs are on 192.168.133.0/24.

## Repository layout

- docs/server-inventory.md: verified VM inventory.
- docs/current-status.md: deployment status and outstanding work.
- deploy/: safe configuration examples and service templates.
- scripts/linux/: operational helper scripts.

## Important status rules

This repository distinguishes verified live state from examples and planned services. A sample Nginx, systemd, UFW, or PostgreSQL file is not proof that the service has been deployed. See docs/current-status.md.

## Security

- Do not commit passwords, API tokens, private SSH keys, real .env files, database dumps, or sensitive logs.
- Use placeholders in .env.example files.
- Do not enable UFW until SSH access and required source IP rules have been checked.
- Keep PostgreSQL and backend ports restricted to the private project network.

Backend, frontend, and Collector application source code must be supplied by their respective owners; this repository documents infrastructure work and does not claim ownership of those implementations.
