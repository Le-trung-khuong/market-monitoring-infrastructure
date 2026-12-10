# Server Inventory – Market Monitoring

Verified from live VM command output on 2026-12-10. Values are limited to what was actually observed.

| Property | Edge | App | Data |
|---|---|---|---|
| Hostname | khuongserver | market-app | market-data |
| IPv4 | 192.168.133.130/24 | 192.168.133.11/24 | 192.168.133.12/24 |
| Gateway | 192.168.133.2 | 192.168.133.2 | 192.168.133.2 |
| OS | Ubuntu 22.04.5 LTS (jammy) | Ubuntu 22.04.5 LTS (jammy) | Ubuntu 22.04.5 LTS (jammy) |
| vCPU | 12 | 2 | 2 (previously verified) |
| RAM | 3.8 GiB | 1.9 GiB | 1.9 GiB (previously verified) |
| Root disk | 18 GB | 18 GB | 18 GB (previously verified) |
| UFW | Inactive | Inactive | Inactive |
| Main service | Nginx not installed | Backend not yet verified | PostgreSQL 14 online |

## Additional observations

### Edge – khuongserver
- Interface ens33; IPv4 192.168.133.130/24; default route via 192.168.133.2.
- Nginx command and service unit are absent; only SSH port 22 was observed listening.
- 12 vCPU, 3.8 GiB RAM, root filesystem 18 GB.

### App – market-app
- Interface ens33; IPv4 192.168.133.11/24; default route via 192.168.133.2.
- PostgreSQL is not installed on this VM (pg_lsclusters unavailable; service inactive).
- market-collector service is inactive/not running on this VM.
- No failed systemd units were reported in the captured output.
- 2 vCPU, 1.9 GiB RAM, root filesystem 18 GB.

### Data – market-data
- Interface ens33; IPv4 192.168.133.12/24.
- PostgreSQL cluster: version 14, cluster main, port 5432, status online.
- PostgreSQL listens on 127.0.0.1:5432 and 192.168.133.12:5432.
- listen_addresses = 'localhost,192.168.133.12'.
- pg_hba.conf includes host all all 192.168.133.11/32 scram-sha-256.
- UFW is inactive.
- 2 vCPU, 1.9 GiB RAM, root filesystem 18 GB (previously verified).

## Notes
- Edge obtains its default route through DHCP; App and Data use the same gateway on the private subnet.
- Do not put Tailscale authentication keys, SSH private keys, machine IDs, or credentials in this inventory.
- Collector status on Data, backend service status on App, and frontend deployment on Edge still require direct verification.
