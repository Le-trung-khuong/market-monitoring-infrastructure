# Infrastructure Testing Checklist

Only mark PASS after running the test on the real VM and saving non-sensitive evidence.

| ID | Test | Evidence / success condition | Current result |
|---|---|---|---|
| T1 | VM inventory | Hostname, IP, route, OS, CPU/RAM/disk match inventory | Partially verified; see inventory |
| T2 | SSH | Key login works from a new terminal; sshd -t succeeds | SSH reachable; key-only hardening not verified |
| T3 | UFW | Required SSH and service rules; allowed/denied source tests | Not done; UFW inactive on all VMs |
| T4 | Nginx | nginx -t and frontend HTTP response | Not done; Nginx absent on Edge |
| T5 | Backend systemd | Actual unit enabled/active and logs clean | Not verified |
| T6 | PostgreSQL | App authenticates to intended DB; unauthorized source denied | Service/listen config verified; app authentication not verified |
| T7 | Collector | Correct unit/timer and successful run on Data | Not verified on Data |
| T8 | Monitoring/recovery | Health script output and controlled service recovery | Not yet evidenced |
| T9 | Backup/restore | Backup and restore tested on a disposable DB | Not yet evidenced |

Store screenshots or text outputs in the project evidence location after removing secrets. Never include passwords, tokens, private keys, real DATABASE_URL values, or database contents.
