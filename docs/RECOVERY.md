# Recovery after loss of a primary

**Version 6.** Preserve the complete schema 6 database, original provider and account binding, checkpoint sequence and independent evidence. Include accepted limits and month adjustments, the original electorate and funding snapshot, responses, staff changes, exit cutoffs, overdue episodes and appeals in the continuity check. A balance export alone cannot authorize a payout. A historical snapshot remains quarantined. Check the [migration boundary](MIGRATIONS.md) before starting a different version.

In the isolated rehearsal, reconcile each uncertain child and parent under its original ID. A recorded dispatch claim permits lookup only. Verify the exact destination, unexpired authority, vote, independent review, consent and remaining sources before allowing any unsent instruction to proceed. Let the worker catch up once using the current clock, then compare a second pass for duplicate notices, referrals, debits or releases. Confirm that exited owners still have access to claims. A missing external result can outlast closure. The timing measurements below are historical.

## What is protected

A cash statement can establish a movement. It cannot establish whether a member accepted an agreement, voted, used an allowance or approved that movement. The default disposable demo makes no continuity guarantee. A standalone restored database stays under agreement quarantine. A separate **protected** rehearsal can reconstruct a specific, witnessed point from a portable snapshot and a contiguous series of encrypted, complete SQLite checkpoints.

The implementation targets one small SQLite primary. Use Python with SQLite serialization support on a POSIX host with durable file and directory synchronization. Configure all application and worker processes with the same settings before activity.

| Setting | Required source |
| --- | --- |
| `COMMONSPRING_FIELD_KEY` | Fernet key ring for protected fields, newest key first |
| `COMMONSPRING_BACKUP_KEY` | Different Fernet key ring for snapshots, checkpoints and receipts |
| `COMMONSPRING_RECOVERY_DIR` | Dedicated, **initially empty** existing directory for one primary, separate from the database and portable snapshots |

Store both keys separately from the data, under separate recovery controls. File-based credential injection is illustrated in [the rehearsal configuration](PILOT.md). The demo's local field-key sidecar is unsuitable for protected operation. Start protected operation on a fresh file. For an existing protected book keep the original field keys. The default installation does not contact a storage service.

### Commit boundary

1. A changed application transaction acquires SQLite's writer lock. It validates the previous authenticated receipt and image, records a sequence and previous receipt fingerprint, serializes its transactional SQLite view, compresses it and seals it using Fernet. The process creates the numbered image exclusively and synchronizes the file and directory.
2. The primary commits. The service then creates and synchronizes the matching encrypted receipt. The receipt binds sequence, database lineage, image hash, previous receipt hash and time. The application returns success only after these steps. This applies to changed database transactions including commitments, notices, votes, opt-outs, approvals, provider command claims and external evidence. Multi-transaction workflows have several such boundaries. Provider commands are claimed before dispatch.
3. If a required write fails, stop the worker and writers. Before commit the local change rolls back. After commit the caller may see failure for a locally committed change. No subsequent protected write or idempotent command can treat a missing receipt as success. Preserve both locations for investigation. Do not delete, regenerate or infer a missing receipt, retry a transfer or lower a sequence. Reads can still be available. Schema migrations, direct administrator edits and the offline reconstruction staging step are outside this acknowledgement protocol.
4. There is no distributed commit protocol with the provider. Query submitted instructions by their original external references. Retain unknown or contradictory outcomes and their source holds. A partial child batch must reconcile every attempted child before an undispatched parent can continue. Duplicate callbacks confer no additional money or approvals.

Every image is a full checkpoint. Files ending in `.db` inside the protected destination contain encrypted checkpoint bytes, never a working database. Use separately administered, access-logged off-host append-only storage with exclusive-create and durable-sync semantics, independent monitoring of sequence gaps and a separately retained latest receipt fingerprint. Host storage alone cannot prove integrity against a privileged administrator, prevent a rollback of the entire directory or fence a stale primary. The local fixture demonstrates the protocol only. Before real use verify off-host write guarantees, independent witness capture, host fencing, key custody and actual restore times.

## Rehearsal procedure

Take an online, authenticated baseline **after** the first protected application write. Retain hourly snapshots outside the checkpoint directory. Keep a copy of the full history from sequence one. Record the receipt fingerprint for each accepted recovery point with the independent custodian, keeping no keys in commands or logs.

```sh
.venv/bin/python scripts/recovery.py backup data/pilot.sqlite3 /protected/snapshots/baseline.csbackup
.venv/bin/python scripts/recovery.py witness data/pilot.sqlite3
```

The witness command reads the primary and the latest authenticated receipt while both are available. In the local drill the independent witness is represented by a separate variable. A real witness service must retain the newest acknowledged checkpoint independently. If the externally attested point is unavailable or differs from the recovery directory, quarantine the copy.

1. Fence all previous writers including workers, backups, administrator channels and provider submission credentials. Preserve the incident record, WAL, keys and latest witness. Restore to a new protected path without old journal files. Use an isolated read-only copy of evidence for initial validation and keep the original preserved. Only one rebuilt primary may subsequently append checkpoints.
2. For a snapshot alone run `scripts/recovery.py restore`. It authenticates the snapshot, verifies SQLite integrity and foreign keys, revokes sessions, invalidates pending manual authority and marks potential sends for lookup. Agreement activity stays disabled. If the full protected history is available, use `reconstruct` on the **original sealed baseline**, supplying the independently retained latest fingerprint.

```sh
.venv/bin/python scripts/recovery.py restore /protected/snapshots/baseline.csbackup data/quarantine.sqlite3
.venv/bin/python scripts/recovery.py reconstruct /protected/snapshots/baseline.csbackup data/rebuilt.sqlite3 --witness "$RECOVERY_POINT"
```

3. Reconstruction validates the entire receipt sequence, hashes and snapshot lineage, verifies the latest SQLite image and environment, invalidates sessions and publishes the copy with payments paused. Missing, extra, conflicting or tampered evidence fails before publication. Only an authenticated reconstruction can enter the resumption procedure. A protected snapshot-only file cannot append new history.
4. Keep ingress restricted. Check the application and worker point to the rebuilt file and original mode/account. Validate balances, allowances, held sources, approvers and deadlines. The worker may read status for already submitted references. Confirm product status, source evidence, cash and full statements. Resolve all submitted outcomes and material findings. A lost POST before any remote record can leave a permanent investigation hold. Reconcile by evidence through the regulated partner. Never create a substitute instruction to force closure.
5. Two distinct configured operators with fresh MFA review independently within one hour through `POST /api/operations/recover`, each supplying a redacted `note`. Use the normal authenticated session and CSRF header. Each review verifies the witnessed history again, reconciles owner totals against the source journal, checks reservations and sponsor coverage, and requires a new complete matched account comparison in provider mode. The first review records a pending decision. The second enables agreement processing and removes only the reconstruction pause. Emergency and circle holds remain. An ordinary operator control cannot unlock this route.
6. Run a worker cycle to process elapsed deadlines. Check for retained undispatched orders and overdue complaints, compare statements again and retain redacted evidence. Replace the baseline after recovery. Keep the old primary permanently fenced.

## Rotation, limits and measurements

To rotate, quiesce both processes and inject comma-separated key rings with the replacement first and required prior keys following it. All new fields and checkpoints use the first key. Older encrypted immutable evidence still requires its original keys. To rewrap a portable snapshot inject `COMMONSPRING_NEXT_BACKUP_KEY` and run `.venv/bin/python scripts/recovery.py rotate old.csbackup new.csbackup`. Test retrieval with the replacement on an isolated copy. Verify access to old records after restart. Never discard prior keys while any required historical record depends on them. Compromise needs incident review and independent re-encryption planning. Routine rotation cannot revoke already copied plaintext or ciphertext.

The plaintext limit is **128 MiB** per portable snapshot and checkpoint. The protected writer refuses larger transactions. Allow memory for serialization, compression, encryption, SQLite cache and temporary files. Use encrypted temporary and database volumes. Alert at 64 MiB and stop expansion at 96 MiB pending a measured replacement. Full checkpoints cost storage proportional to database size times changed transactions. Retention and full chain verification make this unsuitable for high-volume use. Do not prune individual files.

```sh
COMMONSPRING_DRILL_REPORT=1 .venv/bin/python -m unittest tests.test_recovery_v5 -v
```

An Apple Silicon local disconnected run with five owners, a Rp100,000 request, one exemption and a lost provider reply used 83 checkpoints, roughly 7.3 MB of evidence for a 1.49 MB SQLite image. Reconstruction to paused state took about 0.03 s, excluding operator review, key retrieval and remote transport. All acknowledged test actions survived, four owners paid Rp20,000 each, one paid zero, and no extra provider send occurred. A separate 75-checkpoint drill interrupted the first source reservation. Missing provider evidence blocked review. Once that source was confirmed and two operators approved resumption, the remaining sources proceeded with four attempts total and one payout. Exact bytes and timings vary. At 88 kB per checkpoint, the 30-second heartbeat alone could add about 253 MB daily even before member activity. The protected deployment must measure real storage and write latency.

Proposed targets are zero acknowledged writes lost through a continuously witnessed point and four hours to a verified paused copy. Rehearse quarterly, at every key change and before initial use. A snapshot-only environment has no verified loss bound and no route to restore current agreement authority. Off-host durability, staffed response and independent witness operation remain unverified.
