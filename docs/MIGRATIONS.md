# Database upgrades and recovery

First stop writers and take a consistent backup. Keep a pre-upgrade original and rehearse on a separate copy. Historical simulation files may use `python3 scripts/backup.py /private/location/trial.sqlite3 --database /path/to/original.sqlite3`. This legacy tool creates a plaintext copy containing private information. Use protected storage. Provider test files use the encrypted backup command in the operator guide.

| Starting file | Startup action |
| --- | --- |
| Empty file | Create original schema, apply numbered migrations 002 and 003, bind the specified mode/business. |
| Populated v1 | Preserve original ledger, private fields, requests, ballots and memberships. Migration 002 snapshots the historical agreements and original recorded acceptance. Migration 003 continues in simulation. |
| Populated v2 | Keep v2 acceptance, role history, posts, private cases, decisions, reservations and sessions. Add separate v3 tables, provider namespace, source labels, monthly credits and fund read summaries. |
| Existing v3 | Verify the bound environment and account before opening. No reseeding. |
| Unknown, nonempty unversioned, mismatched environment or newer schema | Startup stops. Preserve the file and determine its provenance. |

Migration DDL, backfill, validation and `user_version` advance together under one write lock. A failed migration rolls back. Retry the same version after inspecting the failure. No historical consent, payout signature, provider confirmation or MFA enrollment is fabricated. The original membership record is the only evidence available for overwritten v1 membership periods. New circles created through the v0.3 UI explicitly accept a v3 base agreement. Existing v1/v2 documents and their acceptance dates remain unchanged. Later policy versions have separate opt-in records. All migrated ledger rows are labelled **legacy simulation**. New simulated records retain their source.

Use `.venv/bin/python run.py --database /path/to/trial.sqlite3` with simulation mode and without `--demo`. Check integrity/foreign keys, historical roster, membership roles, private case boundaries, original acceptance dates, signed ledger entries, balance and reservations. Existing stewards must enroll MFA before financial actions. The old nomination/endorsement HTTP routes cannot grant a v3 role. Members can initiate a noticed replacement ballot.

For rollback, use the previous executable on its own pre-upgrade snapshot. There is no in-place downgrade. Copying a lone SQLite file while WAL writes are active can omit recent data. Never combine WAL files from separate snapshots. Restored provider files must go through the fail-closed restore procedure and provider reconciliation before outgoing work resumes. [Operator guide](OPERATIONS.md)
