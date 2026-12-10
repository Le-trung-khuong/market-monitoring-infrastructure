# Deployment Status

Last verified: 2026-12-10

## Verified complete

- Three Ubuntu 22.04.5 VMs are reachable through SSH.
- Hostnames and private IPv4 addresses were confirmed: Edge khuongserver (192.168.133.130), App market-app (192.168.133.11), Data market-data (192.168.133.12).
- PostgreSQL 14 is installed and its main cluster is online on Data.
- PostgreSQL listens on loopback and the Data VM private IP.
- The PostgreSQL host authentication rule permits TCP connections from App IP 192.168.133.11/32 using SCRAM-SHA-256.

## Not deployed or not yet verified

- Nginx is not installed on Edge; port 80/443 listeners were not observed.
- Frontend build/deployment on Edge is not verified.
- Backend application and systemd service on App are not verified.
- Collector service on Data has not yet been checked directly. market-collector was found inactive on App, which is not the designated Data VM.
- UFW is inactive on all three VMs.
- Application database and application role must be confirmed with the Backend owner before tightening the PostgreSQL rule.
- End-to-end API, WebSocket, frontend, Collector, and backup/restore tests remain pending.

## Follow-up

1. Confirm database name and database role with the Backend owner.
2. Replace the broad Data rule host all all 192.168.133.11/32 scram-sha-256 with the exact database/user rule once confirmed.
3. Before enabling UFW, define and verify the administrator source CIDR and allow SSH on each VM.
4. Install and test Nginx on Edge only after frontend build and backend API/WebSocket paths are handed over.
5. Configure systemd units only after receiving the real Backend and Collector paths, service users, and entrypoints.
6. Run and record the testing checklist using actual output; do not mark untested items as passed.
