# Cutover to schema 6

Schema version and member consent are separate. Stop both writers, keep the original data and settings, then rehearse startup on an isolated synthetic copy. Schema 5 can carry a paid grant, signed but unsent order and running vote through startup. The schema 4 preflight below remains mandatory for data crossing that older boundary. Its clean result says nothing about later operational readiness.

## Upgrade from schema 5

1. Verify the old environment binding, latest backup, provider references and current outstanding amounts. Compare the copy with the original before use. Protect personal evidence even in a rehearsal.
2. Start the v0.6 application against the copy with the same money mode and account. Database.initialize takes the writer lock. The three scripts run in sequence inside the upgrade transaction.
3. [006a](../commonspring/migrations/006a.sql) expands the accepted policy set and preserves existing terms and triggers. It adds plan, offer, response, authority, blocker and settlement records. [006b](../commonspring/migrations/006b.sql) adds agreed participation controls, budget acceptance, exits, relief, episodes and incident history. [006c](../commonspring/migrations/006c.sql) adds external reviewers, scoped access, decisions, conflicts and holds.
4. Verify `PRAGMA user_version` returns 6, `PRAGMA integrity_check` returns ok and `PRAGMA foreign_key_check` returns no rows. Reconcile totals and check the original votes, source IDs, opt-outs, grants, personal gifts, role assignments and signed instructions before restarting the worker. Reject an unknown future schema. Preserve unresolved provider commands under their original identities.

No existing member is enrolled, credited with exposure, deemed overdue or given new exit terms by migration. A policy 5 transfer needs no policy 6 offer. Configure synthetic staff separately before activating a new policy 6 agreement. The API retains policy 5 when a legacy draft omits the version. The browser explicitly selects the draft policy. Never update a signed version in place.

Run `.venv/bin/python -m unittest tests.test_cutover_v6 tests.test_migration -v`. The [v5 fixture](../tests/fixtures/v5_pending.sql) contains only synthetic records produced by the original v0.5 code. The [retry test](../tests/test_cutover_v6.py) interrupts after 006b, compares original records, initializes twice and completes both pending requests. On any real divergence stop writers, preserve evidence and follow [recovery](RECOVERY.md). A schema upgrade cannot repair an unexplained movement.

## Before upgrading

Stop the worker and web writers. Preserve the previous code and authenticated configuration separately. Make an encrypted consistent SQLite backup, with field keys, backup keys and the independently recorded recovery point under separate controls. In a rehearsal, inspect the backup in isolation before proceeding. Never open the same money or database for parallel old and new writers. Use a disposable synthetic copy to test this release. No upgrade grants consent.

```sh
.venv/bin/python -m commonspring.cutover data/rehearsal.sqlite3
.venv/bin/python scripts/recovery.py backup data/rehearsal.sqlite3 /protected/pre-v06.csbackup
```

Inject the backup key separately. Details and key rotation are in [recovery](RECOVERY.md). Plaintext `scripts/backup.py` only supports disposable, unprotected simulation copies. An old snapshot stays quarantined. Do not point a demo seed at an existing working file.

## Schema 4 preflight and authority

The inspection runs before a schema-4 upgrade and again inside the writer transaction. It lists affected terms and unresolved identifiers. Any active, ready, proposed or draft schema-4 period blocks upgrade. So do pending applications, transfers, allocations, ambiguous provider instructions, personal balances, live holds and unresolved remedies dependent on retired governance. The procedure is deliberately conservative. Finish an existing period under its actual authorized prior release or document an explicit accepted transition and complete its closure there. A public release or a SQL update cannot substitute for member acceptance.

For sent or uncertain instructions, keep original IDs, source holds, provider and evidence. Reconcile with the prior release under its original authority until final. Never clear a marker, reauthorize or duplicate the instruction to make cutover pass. Unsettled period operations are unsupported for direct cutover. Founding-charter records have a separate unchanged payment and reconciliation path.

## Historical upgrade through schema 5

Startup applies only missing versions. Versions 1–3 pass through the unmodified 004 scripts. Under an immediate lock the dedicated upgrade connection uses SQLite's parent-table replacement procedure. Foreign-key enforcement is disabled on that connection during the rebuild. A foreign-key check, account binding check and version change must succeed before commit. Normal connections enforce foreign keys. No schema-4 events are reclassified as new actions.

- 005a preserves exact historical terms and applications in immutable archive tables. The compatibility rows identify policy 4 and an archived decision. Original snapshots, signed digests, choices, private events and entitlements remain evidence. Legacy write triggers and operational indexes are removed or replaced by unconditional denial. No new allowance is inferred.
- 005b carries the journal and allocations forward, with zero retrospective commitment. Old gifts keep their anonymous shared title. New records use individually attributed sources. Source claims and sponsor charges are explicit.
- 005c adds protected recovery identity, emergency control, independent reconstruction and credential review records. Historical plaintext remains in the earlier evidence where changing it would rewrite history. Protect the volume and backups and review retention before any real onboarding.

A new policy requires a new agreement, roster, acceptance, contribution or explicit commitment. Nothing renews automatically.

## Verification and rollback

`.venv/bin/python -m unittest tests.test_migration -v` includes populated v1 and v3 records, interruption during 004 and 005, retry, concurrent initialization, v4 old exercises and unused rights, pending provider evidence, active agreement refusal and successful historical migration. [Fixture](../tests/fixtures/v4_agreement.sql) and [test cases](../tests/test_migration.py) use synthetic data. The read-only inspection of the local checkout's schema-4 database on 17 December 2026 found zero agreement periods and zero preflight blockers. Its original file was left unchanged.

Before commit, the migration rolls back on failure. Before accepting new work, a stopped rehearsal may fall back to the preserved authoritative original after checking the environment and outstanding provider facts. After any new financial or governance action, reverting to an older snapshot loses authority. Stop, preserve both histories, reconstruct to a verified point or stay paused, and reconcile every original instruction. Never downgrade a file in place.
