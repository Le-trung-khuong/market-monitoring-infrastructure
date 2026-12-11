# Server Inventory – Market Monitoring

Last verified: 2026-12-11  
Source: live command output from `server_health.sh`, service checks, network configuration, and PostgreSQL verification.

## VM inventory

| Property | Edge | App | Data |
|---|---|---|---|
| Hostname | `khuongserver` | `market-app` | `market-data` |
| IPv4 | `192.168.133.130/24` | `192.168.133.11/24` | `192.168.133.12/24` |
| Gateway | `192.168.133.2` | `192.168.133.2` | `192.168.133.2` |
| OS | Ubuntu Server 22.04.5 LTS | Ubuntu Server 22.04.5 LTS | Ubuntu Server 22.04.5 LTS |
| vCPU | 12 | 2 | 2 |
| RAM | 3.8 GiB | 1.9 GiB | 1.9 GiB |
| Root disk | 18 GB | 18 GB | 18 GB |
| UFW | Active | Active | Active |
| Main service state | Nginx active; default site only | Backend API not deployed; port 8000 not listening | PostgreSQL 14 cluster online |

All three VMs are on the private network `192.168.133.0/24`. The Windows administration host uses `192.168.133.1`. Time zone: `Asia/Ho_Chi_Minh`.

## Service and listening-port observations

| Host | Verified listeners / services | Not yet deployed |
|---|---|---|
| Edge | SSH TCP/22; Nginx TCP/80 (IPv4 and IPv6); `nginx.service` active | Frontend build, production Nginx site, API and WebSocket reverse proxy |
| App | SSH TCP/22; `ssh.service` active | Backend API TCP/8000 and its systemd service |
| Data | SSH TCP/22; PostgreSQL TCP/5432; `postgresql@14-main.service` active | Collector service/timer |

Netdata was observed listening on TCP/19999 on the VMs. UFW has no inbound allow rule for that port, so it remains blocked to inbound network clients by the current firewall policy.

## UFW policy

Default policy on all three VMs: deny incoming, allow outgoing, routed traffic disabled.

| Host | Allowed inbound traffic |
|---|---|
| Edge | TCP/22 from admin host `192.168.133.1`; TCP/80 from `192.168.133.0/24` |
| App | TCP/22 from admin host `192.168.133.1`; TCP/8000 from Edge `192.168.133.130` and Data `192.168.133.12` |
| Data | TCP/22 from admin host `192.168.133.1`; TCP/5432 from App `192.168.133.11` only |

These are firewall allow rules; they do not imply that an application is currently listening on the allowed port. In particular, App TCP/8000 is allowed from the specified hosts but no Backend listener was present during the latest health check.

## PostgreSQL on Data

- PostgreSQL version: 14.25; cluster: `14/main`; status: online.
- Listening on `127.0.0.1:5432` and `192.168.133.12:5432`.
- `listen_addresses` includes `localhost,192.168.133.12`.
- `pg_hba.conf` permits App host `192.168.133.11/32` with `scram-sha-256`.
- TCP connectivity from App to Data TCP/5432 was verified. This confirms network reachability only; application database authentication has not yet been verified.
- The application database, application role, and schema are pending confirmation from the Backend owner. Do not use the PostgreSQL superuser as the application account.

## Backup and restore verification

- Backup directory: `/var/backups/postgresql` (owner `postgres:postgres`, mode `700`).
- A custom-format `pg_dump` archive was created for the lab database `market_backup_lab`.
- The archive was restored into `market_backup_restore_lab`.
- Restore verification confirmed all three test rows and the table structure, including its primary key and sequence-backed default.
- The verified test archive is retained on Data; do not remove the lab databases or archive until the project evidence has been collected.

## Operational script

- `/usr/local/sbin/server_health.sh` is installed and has passed `bash -n` and execution checks on all three VMs.
- It reports host information, CPU/load, memory, root filesystem, addresses, listening TCP ports, UFW, important service states, and systemd timers.
- Backend port 8000 is currently reported as not listening on App; this is expected until the Backend handoff and deployment.

## Notes and limitations

- This inventory records observed state, not planned configuration. An allowed firewall port is not proof of a running service.
- Collector entrypoint, service user, environment variables, schedule, and quota must be confirmed with the Collector owner before creating its systemd unit/timer.
- Frontend build output and API/WebSocket paths must be received from their owners before configuring the production Nginx site.
- Do not store passwords, API tokens, private SSH keys, machine IDs, or real environment files in this repository.
