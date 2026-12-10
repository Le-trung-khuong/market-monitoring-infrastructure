# Data – market-data

- Role: PostgreSQL / planned Collector
- IPv4: 192.168.133.12/24
- Gateway: 192.168.133.2
- OS: Ubuntu 22.04.5 LTS
- vCPU/RAM/Disk: 2 / 1.9 GiB / 18 GB (last captured inventory)
- UFW: inactive
- PostgreSQL: version 14, cluster main, online, port 5432
- Listen addresses: 127.0.0.1 and 192.168.133.12
- App source rule: 192.168.133.11/32, SCRAM-SHA-256
- Collector service: not yet checked directly on this VM

The current PostgreSQL rule permits all database/user combinations from the App IP. Narrow it after the Backend owner confirms the application database and role.