# PostgreSQL Backup and Restore

## Backup

Run on market-data. Store backups with restrictive permissions and copy them to a separate approved storage location.

```bash
sudo install -d -o postgres -g postgres -m 0700 /var/backups/market-monitor
sudo -u postgres pg_dump -Fc -d <DATABASE_NAME> \
  -f /var/backups/market-monitor/market_monitor_$(date +%F_%H%M).dump
sudo -u postgres ls -lh /var/backups/market-monitor/
```

Do not commit database dumps to Git.

## Restore test

Restore to a disposable test database; do not overwrite production.

```bash
sudo -u postgres createdb <RESTORE_TEST_DB>
sudo -u postgres pg_restore --verbose --no-owner \
  -d <RESTORE_TEST_DB> /var/backups/market-monitor/<BACKUP_FILE>.dump
sudo -u postgres psql -d <RESTORE_TEST_DB> -c '\\dt'
```

Confirm database owner/role with the Backend owner before using role-specific restore options. Record backup time, file size, restore result, and validation. Delete the test database only after confirming its exact name.

## Limitations

A backup stored only on the same VM does not protect against VM/disk loss. Backup does not provide high availability or automatic failover.
