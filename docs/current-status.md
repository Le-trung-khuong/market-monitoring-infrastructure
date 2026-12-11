# Deployment Status

Last verified: 2026-12-11

This document separates verified live deployment from work that is still pending. A firewall allow rule or configuration example does not prove that an application is deployed or listening.

## Verified complete

### Virtual machines and network
- Three Ubuntu Server 22.04.5 LTS VMs are reachable through SSH.
- Hostnames and private IPv4 addresses:
  - Edge: `khuongserver` — `192.168.133.130/24`
  - App: `market-app` — `192.168.133.11/24`
  - Data: `market-data` — `192.168.133.12/24`
- Private subnet: `192.168.133.0/24`; gateway: `192.168.133.2`.
- UFW is active on all three VMs with default incoming deny and outgoing allow.
- Firewall rules currently permit:
  - Edge: SSH/22 from admin host `192.168.133.1`; HTTP/80 from the private subnet.
  - App: SSH/22 from admin host; TCP/8000 from Edge `.130` and Data `.12`.
  - Data: SSH/22 from admin host; PostgreSQL/5432 from App `.11` only.
- SSH access to all three hosts was checked after enabling UFW.
- App-to-Data TCP connectivity on port 5432 was verified. This is a network reachability check, not proof of successful PostgreSQL application authentication.

### PostgreSQL and backup/restore
- PostgreSQL 14.25 is installed on Data; cluster `14/main` is online.
- PostgreSQL listens on `127.0.0.1:5432` and `192.168.133.12:5432`.
- The PostgreSQL host authentication rule for App `192.168.133.11/32` uses `scram-sha-256`.
- Backup directory `/var/backups/postgresql` exists with owner `postgres:postgres` and mode `700`.
- A custom-format `pg_dump` backup of the lab database was created successfully.
- The archive was restored into a separate restore-test database. Three test rows and the table structure (including primary key and sequence default) were verified.
- The test archive and lab databases are intentionally retained as evidence.

### Nginx on Edge
- Nginx package is installed and `nginx.service` is enabled and active.
- `nginx -t` passes.
- Nginx listens on TCP/80; `curl -I http://localhost` returned HTTP 200.
- The default Nginx welcome page was confirmed from the Windows browser. This is a base-service check only, not the project frontend deployment.

### Health script
- `/usr/local/sbin/server_health.sh` is installed on Edge, App, and Data.
- `sudo bash -n /usr/local/sbin/server_health.sh` passes on all three hosts.
- The script was executed on all three hosts and reported their host/system data, resources, listening TCP ports, UFW state, service states, and systemd timers.
- App's Backend API port TCP/8000 is not listening yet. This is expected because the Backend application has not been handed over/deployed.

## Not deployed or pending handoff

- Backend API on App: not deployed; TCP/8000 is not listening; `market-api.service` is not yet configured.
- Collector on Data: application service and timer are not yet deployed. Confirm the actual entrypoint, working directory, service user, environment, run interval, and quota with the Collector owner before writing systemd units.
- Frontend on Edge: project build has not been deployed to the web root.
- Production Nginx configuration: project virtual host, `/api/` reverse proxy, and `/ws/` WebSocket proxy are pending the frontend/backend contract.
- Application database, application role, and schema: pending confirmation from the Backend owner. Do not invent database names or credentials, and do not use the PostgreSQL superuser for the application.
- `check_connectivity.sh`: not yet implemented/verified.
- End-to-end tests across frontend, API, WebSocket, Collector, and database: pending application handoffs.
- SSH key-based authentication and a complete blocked-path firewall test matrix: still require evidence.
- Monitoring report retention, connectivity evidence, final handover documentation, and infrastructure PR: pending.

## Next steps

1. Review and merge the server inventory and current status documentation updates.
2. Implement and run `check_connectivity.sh` from the appropriate hosts, recording source, destination, port, and result.
3. Confirm the Backend database contract (database, role, schema, API port and health endpoint) with the Backend owner.
4. Confirm the Collector entrypoint, environment, service user, schedule and quota with the Collector owner.
5. Deploy the actual Backend and Collector services only after receiving their confirmed run instructions.
6. Deploy the frontend and configure the production Nginx site after receiving the build output and API/WebSocket paths.
7. Run end-to-end tests and capture reproducible command output as evidence.
8. Complete security checks, operational documentation, and the infrastructure pull request.

## Evidence and reporting rules

- Record the date, host, exact command, and relevant output for each verification.
- Distinguish `PASS`, `FAIL`, and `NOT DEPLOYED / NOT APPLICABLE`; do not report a missing application listener as a successful application test.
- Do not commit credentials, private keys, real `.env` files, database dumps, or sensitive logs.
