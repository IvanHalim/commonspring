# Schema 4 migration and backfill report

Startup applies 004a, 004b and 004c in that order, under the same writer lock and transaction as the version advance. The three parts add accepted periods and governance, underlying needs and linked private reviews, then sourced money and provider bindings. Migration 004c replaces only the provider summary trigger so future period postings cannot enter the founding account. Existing totals stay intact. No historic funds, award intervals, passwords, recorded votes or acceptances are converted.

| Rehearsal | Observed outcome |
| --- | --- |
| Populated v1 | Original balance 920, reserved 300, reserve 100, available 520. Private fields and pre-upgrade votes survived. |
| Populated v2 | Private case evidence, consent, membership and ledger still readable. |
| Populated v3 | Two original signatures retained on a pending payout. Before and after comparisons covered actions, acceptances, source records, monthly credits, private case, events, votes and ledger. Original action executed once after upgrade. |
| Failure after 004b | Version remained 3, no period tables survived, and retry applied the complete migration. |
| Fresh demo only | In an empty simulation file explicitly started with `--demo`, six fictional accounts accept a completed historical period with optional contributions and earn through the evaluator. Existing historical databases receive zero inferred tokens. |

Reproduce with `.venv/bin/python -m unittest tests.test_migration tests.test_account_governance_v3.PopulatedV2 -v`. These are disposable synthetic reconstructions. No working member data was migrated during release verification.

## Restore and authority

Use `scripts/recovery.py` for protected backups. Retain the separately managed field key, recovery key, authorized operator list and the complete original event history. The simulation field key lives alongside the original file unless externally configured. It is excluded from the ZIP and snapshot. An authenticated backup establishes the state only up to that snapshot. A raw copy of live SQLite or its WAL is outside the restore protocol.

A protected restore to a new path marks the file as restored, revokes sessions, suspends outgoing activity and prevents replay. The plaintext simulation copy utility also marks schema 4 snapshots as restored. Even a snapshot taken before the first commitment might predate a spend. A restored file cannot exercise, release, award or newly commit a veto, authorize new period money or replay an order. Cash comparison alone cannot clear this boundary. Original v3 provider reconciliation and operator controls apply separately to legacy payments.

Treat the latest intact, independently controlled primary history as authoritative. Compare signed agreement snapshots, acceptances, term events, token and commitment records, exercises, case corrections, orders and receipts through the last acknowledged write. Compare provider references and statement cash separately. Without an authoritative post-snapshot history the period functions remain paused. There is no operator switch or automatic merger for these histories. Resume from the verified intact primary after incident review. If lost, the snapshot is for investigation only. This limitation is deliberate. The local audit alone cannot prove that a privileged host administrator preserved every event.

---

# Database upgrades and recovery

First stop writers and take a consistent backup. Keep a pre-upgrade original and rehearse on a separate copy. Historical simulation files may use `python3 scripts/backup.py /private/location/trial.sqlite3 --database /path/to/original.sqlite3`. This legacy tool creates a plaintext copy containing private information. Use protected storage. Provider test files use the encrypted backup command in the operator guide.

| Starting file | Startup action |
| --- | --- |
| Empty file | Create original schema, apply numbered migrations 002 through 004, bind the specified mode/business. |
| Populated v1 | Preserve original ledger, private fields, requests, ballots and memberships. Migration 002 snapshots the historical agreements and original recorded acceptance. Migration 003 continues in simulation. |
| Populated v2 | Keep v2 acceptance, role history, posts, private cases, decisions, reservations and sessions. Add separate v3 tables, provider namespace, source labels, monthly credits and fund read summaries. |
| Existing v3 | Verify the bound environment and account before opening. No reseeding. |
| Unknown, nonempty unversioned, mismatched environment or newer schema | Startup stops. Preserve the file and determine its provenance. |

Migration DDL, backfill, validation and `user_version` advance together under one write lock. A failed migration rolls back. Retry the same version after inspecting the failure. No historical consent, payout signature, provider confirmation or MFA enrollment is fabricated. The original membership record is the only evidence available for overwritten v1 membership periods. New circles created through the v0.3 UI explicitly accept a v3 base agreement. Existing v1/v2 documents and their acceptance dates remain unchanged. Later policy versions have separate opt-in records. All migrated ledger rows are labelled **legacy simulation**. New simulated records retain their source.

Use `.venv/bin/python run.py --database /path/to/trial.sqlite3` with simulation mode and without `--demo`. Check integrity/foreign keys, historical roster, membership roles, private case boundaries, original acceptance dates, signed ledger entries, balance and reservations. Existing stewards must enroll MFA before financial actions. The old nomination/endorsement HTTP routes cannot grant a v3 role. Members can initiate a noticed replacement ballot.

For rollback, use the previous executable on its own pre-upgrade snapshot. There is no in-place downgrade. Copying a lone SQLite file while WAL writes are active can omit recent data. Never combine WAL files from separate snapshots. Restored provider files must go through the fail-closed restore procedure and provider reconciliation before outgoing work resumes. [Operator guide](OPERATIONS.md)
