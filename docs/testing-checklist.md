# Infrastructure Testing Checklist

Only mark PASS after running the test on the real VM and retaining non-sensitive evidence. A configured firewall rule is not proof that an application is listening.

| ID | Test | Evidence / success condition | Current result |
|---|---|---|---|
| T1 | VM inventory | Hostname, IP, route, OS, CPU/RAM/disk match inventory | PASS; all three VM health reports captured 2026-12-11 |
| T2 | SSH | SSH reachable from the admin host after UFW; key-only login and `sshd -t` also verified | SSH reachable after UFW; key-only hardening still pending |
| T3 | UFW | UFW active with required SSH and service rules; allowed and denied source tests | UFW active on all three. Connectivity checks on 2026-12-11 confirmed App-to-Data PostgreSQL allowed and Edge-to-Data PostgreSQL blocked; full source/rule matrix and other source restrictions remain pending |
| T4 | Nginx base service | `nginx -t`, service active, HTTP response from Edge | PASS for base Nginx; default welcome page only, project site not deployed |
| T5 | Backend systemd/API | Actual unit enabled/active, API health endpoint and logs clean | NOT DEPLOYED; App TCP/8000 is not listening |
| T6 | PostgreSQL | Data cluster active; App TCP connectivity; application authentication to intended DB; unauthorized source denied | PASS for service/listener and App-to-Data TCP reachability (retested 2026-12-11 14:13 +07:00); app DB authentication and separate negative source test pending |
| T7 | Collector | Correct unit/timer and successful run on Data | NOT DEPLOYED / waiting for confirmed Collector entrypoint and schedule |
| T8 | Monitoring/recovery | Health script output on all VMs and controlled service recovery | Health script installed, syntax-checked, and executed on all three; recovery test pending |
| T9 | Backup/restore | Custom-format backup restored into a disposable DB; rows and schema verified | PASS; three test rows and table structure verified on 2026-12-11 |
| T10 | Connectivity script | Run `check_connectivity.sh` from Edge, App, and Data; verify expected allow/deny paths | PARTIAL PASS; current script from repository commit `922970a` was run on all three VMs on 2026-12-11. App: 2/2 PASS (App→Data TCP/5432 and App→Edge TCP/80). Edge: Edge→Data TCP/5432 correctly blocked; Edge→App TCP/8000 failed as expected because Backend is not deployed. Data: Data→Edge TCP/80 PASS; Data→App TCP/8000 failed as expected because Backend is not deployed. See detailed results below |
| T11 | Frontend/reverse proxy | Frontend build served by Edge; API and WebSocket proxy verified end-to-end | NOT DEPLOYED / waiting for frontend and Backend handoff |

## Connectivity test results — 2026-12-11

All three VMs cloned and ran the same repository version: `main` at commit `922970a` (merge of PR #2). The current script uses the project subnet `192.168.133.0/24`; an older standalone script in `TV1_Linux_Ubuntu_Package` used obsolete default addresses and was not used for these final results.

| Source VM | Check | Result | Interpretation |
|---|---|---|---|
| App (`192.168.133.11`) | App → Data PostgreSQL TCP/5432 | PASS | Expected allowed path; TCP reachable |
| App (`192.168.133.11`) | App → Edge Nginx TCP/80 | PASS | Expected allowed path; TCP reachable |
| Edge (`192.168.133.130`) | Edge → App Backend TCP/8000 | FAIL (expected) | Backend API is not deployed/listening yet; retest after deployment |
| Edge (`192.168.133.130`) | Edge → Data PostgreSQL TCP/5432 | PASS (blocked) | Expected denied path; Edge cannot reach PostgreSQL |
| Data (`192.168.133.12`) | Data → App Backend TCP/8000 | FAIL (expected) | Backend API is not deployed/listening yet; retest after deployment |
| Data (`192.168.133.12`) | Data → Edge Nginx TCP/80 | PASS | Expected reachable path; TCP reachable |

Run times reported by the VMs (Asia/Ho_Chi_Minh):
- App: 2026-12-11 14:13:16 +07:00 — 2 PASS, 0 FAIL.
- Edge: 2026-12-11 14:17:12 +07:00 — 1 PASS, 1 expected FAIL.
- Data: 2026-12-11 14:22:40 +07:00 — 1 PASS, 1 expected FAIL.

The two TCP/8000 failures are not treated as firewall failures: the Backend service has not been deployed, so there is no listener to accept the connections. Repeat these checks after Backend deployment. The Edge-to-Data test reports PASS because the connection is correctly blocked/unavailable; the PostgreSQL service is known to be listening on Data.

## Current network policy under test

- Edge: SSH/22 from admin host `192.168.133.1`; HTTP/80 from `192.168.133.0/24`.
- App: SSH/22 from admin host; TCP/8000 from Edge `192.168.133.130` and Data `192.168.133.12`.
- Data: SSH/22 from admin host; PostgreSQL/5432 from App `192.168.133.11` only.

The TCP/8000 checks from Edge and Data will not pass until the Backend API is deployed and listening. This is an application deployment dependency, not evidence that the UFW allow rules are absent.

## Evidence handling

Record date/time, source host, destination host, port, exact command, and result. Keep screenshots or text outputs in the project evidence location after removing secrets. Never commit passwords, tokens, private keys, real `DATABASE_URL` values, database dumps, or sensitive logs.
