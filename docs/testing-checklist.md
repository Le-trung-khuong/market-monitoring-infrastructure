# Infrastructure Testing Checklist

Only mark PASS after running the test on the real VM and retaining non-sensitive evidence. A configured firewall rule is not proof that an application is listening.

| ID | Test | Evidence / success condition | Current result |
|---|---|---|---|
| T1 | VM inventory | Hostname, IP, route, OS, CPU/RAM/disk match inventory | PASS; all three VM health reports captured 2026-12-11 |
| T2 | SSH | SSH reachable from the admin host after UFW; key-only login and `sshd -t` also verified | SSH reachable after UFW; key-only hardening still pending |
| T3 | UFW | UFW active with required SSH and service rules; allowed and denied source tests | UFW active on all three; complete positive/negative connectivity matrix pending |
| T4 | Nginx base service | `nginx -t`, service active, HTTP response from Edge | PASS for base Nginx; default welcome page only, project site not deployed |
| T5 | Backend systemd/API | Actual unit enabled/active, API health endpoint and logs clean | NOT DEPLOYED; App TCP/8000 is not listening |
| T6 | PostgreSQL | Data cluster active; App TCP connectivity; application authentication to intended DB; unauthorized source denied | PASS for service/listener and App-to-Data TCP reachability; app DB authentication and negative source test pending |
| T7 | Collector | Correct unit/timer and successful run on Data | NOT DEPLOYED / waiting for confirmed Collector entrypoint and schedule |
| T8 | Monitoring/recovery | Health script output on all VMs and controlled service recovery | Health script installed, syntax-checked, and executed on all three; recovery test pending |
| T9 | Backup/restore | Custom-format backup restored into a disposable DB; rows and schema verified | PASS; three test rows and table structure verified on 2026-12-11 |
| T10 | Connectivity script | Run `check_connectivity.sh` from Edge, App, and Data; verify expected allow/deny paths | Script added to repository; live execution/evidence pending |
| T11 | Frontend/reverse proxy | Frontend build served by Edge; API and WebSocket proxy verified end-to-end | NOT DEPLOYED / waiting for frontend and Backend handoff |

## Current network policy under test

- Edge: SSH/22 from admin host `192.168.133.1`; HTTP/80 from `192.168.133.0/24`.
- App: SSH/22 from admin host; TCP/8000 from Edge `192.168.133.130` and Data `192.168.133.12`.
- Data: SSH/22 from admin host; PostgreSQL/5432 from App `192.168.133.11` only.

The TCP/8000 checks from Edge and Data will not pass until the Backend API is deployed and listening. This is an application deployment dependency, not evidence that the UFW allow rules are absent.

## Evidence handling

Record date/time, source host, destination host, port, exact command, and result. Keep screenshots or text outputs in the project evidence location after removing secrets. Never commit passwords, tokens, private keys, real `DATABASE_URL` values, database dumps, or sensitive logs.
