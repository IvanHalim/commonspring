# Commonspring operations · v0.6

Use synthetic accounts, funds, evidence and delivery receipts in an isolated local database. The [migration guide](MIGRATIONS.md) covers populated databases. Keep historical agreements and pending payments on their accepted policies. The worker and web process must use the same schema, database, clock and protected keys.

Timing and amounts below illustrate the default synthetic schedule. Check the accepted version for each agreement.

## Staff a new policy 6 circle

The fresh demo appoints five people outside the six-member circle. Ayu handles initial review, Rudi provides backup, Indah hears appeals, and Dini and Adi can sign eligible owner settlements when ordinary authority is short. Each account has its own sign-in. Enroll a test authenticator under **Account security** before protected actions. Never add these accounts as circle members. A person who joins the circle loses eligibility for that external appointment, including after leaving again. Separate accounts alone cannot prove independence.

For a new local circle, first register five synthetic accounts that have never joined it. Use the circle ID from its page. With the application and worker stopped, replace the sample paths, circle ID and test addresses below. The local utility accepts only current schema 6 simulation databases. It records one fixed set of appointments per circle and refuses duplicates or replacement. A database migration appoints nobody.

```sh
.venv/bin/python scripts/staff.py --database data/demo-v06.sqlite3 \
  --circle CIRCLE_ID --primary primary@example.test --backup backup@example.test \
  --appeal appeal@example.test --settlement1 first@example.test --settlement2 second@example.test
.venv/bin/python scripts/worker.py --database data/demo-v06.sqlite3 --mode simulation --once
```

Run the worker continuously without `--once` during a rehearsal. Staff use **Private cases** to view their own assignments and change availability. A change applies to all of that person's synthetic appointments. If the primary steps away, the eligible backup can take over. A separate appeal reviewer is required at activation and for collective spending. Check actual staffing, access and MFA before relying on coverage. No reviewer can impersonate a party, provide missing approvals or confer custody powers.

## Review an application

1. Check the accepted version, ordinary eligibility, available allowance, remaining pool and owner budgets. Record a separate emergency decision with the maximum IDR, reason and expiry if applicable. Explicit permission is required to consider aid during a restriction. An exception never authorizes a closed membership.
2. The application records remaining confirmed capacity at submission. Review any request at or above one tenth of that amount, another for the same beneficiary within 30 days, a material conflict, an emergency or fresh material evidence. Check private links to prior expenses, revisions and reciprocal activity. A link or relationship is a reason to investigate privately. It proves no misconduct.
3. Verify the beneficiary and evidence independently. Confirm that the requester is exempt. Check the smallest applicable cap, identical per-funder amount, roster and gap. Preserve the frozen electorate and the published deadlines. A no ballot does not release a commitment. Separate gifts require free funds and explicit consent. Refuse payment below the original minimum.
4. Check private reports before payment. Acknowledge receipt, then record reasoned triage, a decision or a scoped hold. Acknowledgement alone cannot clear a report. The assigned reviewer records the basis, affected amount or order, owner, next review and expiry. Check the earliest applicable deadline across all reasons. Use the [incident procedure](INCIDENTS.md) for unresolved authority or uncertain payments.
5. Check the authenticated beneficiary response before finalization. Confirmation is due strictly before the earlier of the original deadline and 72 hours from the first payable offer. Two eligible MFA stewards distinct from the beneficiary and verifier must sign. Recheck authority and the immutable instruction before dispatch. Reconcile the existing reference after a lost reply.
6. Use the private complaint and appeal actions even if every ordinary voter is involved. The application logs access and expires reviewer assignments after seven days. A new reviewer must reassess pending work. An expired grant authorization never becomes permission to pay.

## Exit, hardship and owner recovery

An authenticated exit stops new assessments, scheduled expectations and new ballots at the recorded cutoff. Process ordinary closure within the accepted notice period, normally 14 elapsed days. Route hardship, harassment, emergency, safety or material breach for expedited review, normally within 72 hours. Replace a departing steward during notice where possible. Close on time even if an appointment, review or transfer is unresolved.

Check each retained amount against the original allocation. Release tentative sources for a departing funder. Retain valid finalized sources and uncertain transfers until the original deadline or conclusive outcome. For a departing recipient, cancel only safely unsent orders. A settled grant remains a grant. Compare the owner's available funds plus justified retentions to the remaining owner balance. Confirm that eligible unused commitments have been released to the owner. A wallet release and a bank transfer are different events.

If two ordinary stewards cannot authorize settlement, inspect the owner settlement queue using the two dedicated accounts. Verify the amount, identity and masked destination independently. Use the original payment workflow with MFA, two signatures and reconciliation. A missing destination, provider capability or eligible signer leaves an attributed claim. Preserve authenticated recovery, reconcile it to assets and escalate the unresolved dependency. Never redistribute a dormant claim or use the sponsor budget to hide an imbalance.

A funding pause stops new compulsory assessments. A monthly adjustment changes the scheduled obligation separately. Check confirmed receipts, approved relief and corrections before each overdue step. Acknowledge a cure privately and obtain explicit consent for resumption. See the [incident timeline](INCIDENTS.md) and [permission boundaries](PERMISSIONS.md). Compare the synthetic outbox with its test receipts. No external delivery is established.

## Historical policy 5 and founding fund

The dated-agreement procedure immediately below applies to earlier contracts. The operator, storage and recovery guidance also applies to the synthetic environment. The historical sandbox commands are reference material and were outside the v0.6 rehearsal.

For a prepared rehearsal use [the pilot runbook](PILOT.md), [incident targets](INCIDENTS.md) and [recovery protocol](RECOVERY.md). Only synthetic funds and participants are supported.

## Dated agreements

1. Check agreement identity, accepted rules, dates, application evidence and conflicts. Separate owner balances, committed portions, reservations and available capacity. A late entrant cannot join an existing assessment. Preserve the fixed electorate, precise deadlines and exact source assignments.
2. Confirm that an independent steward verified the application. Count explicit yes and no ballots only. Check the allowance window and final funding separately. A missing ballot never creates an exemption. No quorum, rejection and failure to reach the minimum require distinct records. No automatic reassessment or gift may cover a shortfall.
3. Before payment verify amount, recipient, destination version, policy, source amounts and sponsor coverage. Require two eligible stewards other than the recipient. A security or role change requires reviewing pending authority again. Preserve all submitted or uncertain source claims. Settlement and returns follow their original references.
4. At exit or expiry release the exact owner remainder. Retain documented unresolved sources only. Assign a reviewer, give the owner a private explanation and record the next review time. Do not demand hardship evidence for ordinary settlement. If signatories are unavailable, follow the replacement and escalation procedure.
5. Run one worker against the selected database. For a disposable simulation, use `.venv/bin/python scripts/worker.py --database data/demo-v05.sqlite3 --mode simulation --once`. Omit `--once` for regular operation. A protected rehearsal uses the supervised worker entry point in the runbook.

## Operator checks

With fresh MFA, open **Reconciliation**. The aggregate dashboard reports a missing or older-than-120-second worker heartbeat, overdue votes, funding deadlines and reviews, uncertain references, material differences, sponsor funds and unresolved owner releases. Checkpoint status reflects authentication of the latest image and receipt within one hour. It does not attest to off-host storage, independent witnessing or portable snapshot schedules. Role status checks the configured accounts and membership roles, without certifying independence.

An emergency pause blocks new local outgoing activity. It cannot undo a remote claim, stop a dashboard transfer or extend ballot deadlines. A different operator must independently review the stop, held sources, sponsor coverage and owner journal. A new complete matched comparison is also required in provider mode. Follow the independent recovery procedure for a reconstructed book. A standalone snapshot has no agreement-resume command.

The worker generates reminders and attempts bounded test deliveries. Review overdue queued and failed deliveries separately from notice generation. A synthetic receipt never confirms external delivery. Record missed notices and member impact without editing votes or deadlines. Before external channels, obtain consent and independent delivery evidence.

## Protected storage

Use the [encrypted backup and recovery commands](RECOVERY.md). Keep credential files, the database, WAL, temporary files, test statements, exports, backups and checkpoint storage protected and outside the release. The plaintext `scripts/backup.py` copy is restricted to unprotected simulation migration exercises. Provider and checkpointed databases require the encrypted path.

## Existing sandbox tooling

The single-business Xendit test adapter supports legacy exercises only. It lacks verified commitment controls. An activated member-owned period requires the capabilities described in [the provider register](PROVIDER.md). The disconnected fixture exercises sponsor funding, child-source evidence and delayed charges. Legacy funding assumptions in the section below apply only to the original ledger.

## Isolated founding-fund provider exercise

The default is `simulation`. Opening a v1 or v2 file as another environment fails. New simulation entries, migrated manual simulation entries, disconnected fixture postings and Xendit test postings have distinct source labels. Test-source balances live in separate files. Use `--demo` only with an empty simulation file. `fixture` is a test harness with no network transport.

For an authorized functional sandbox run, supply `XENDIT_SECRET_KEY` (development prefix), `XENDIT_BUSINESS_ID` (expected test business), `XENDIT_CALLBACK_TOKEN` (test callback verifier), and `COMMONSPRING_FIELD_KEY` (Fernet key from separately protected storage) to the processes through the environment. A real responsible operator should have the appropriate test-only credentials injected from a secret manager. Do not put them in command arguments, frontend configuration, shell history or the archive. For a local practice key use `cryptography.fernet.Fernet.generate_key()` inside a private secret-provisioning process. An offline simulation without a supplied field key creates a mode-0600 sidecar on first enrollment or protected-field use. Keep it out of backups distributed with the database.

```sh
.venv/bin/python run.py --mode xendit-test --database data/xendit-test.sqlite3
.venv/bin/python scripts/worker.py --mode xendit-test --database data/xendit-test.sqlite3
```

Use separate terminals. Startup binds the database to its mode and expected business. Register synthetic users manually, create a circle, invite members and complete governance ballots. Set `COMMONSPRING_OPERATORS` to the comma-separated IDs of designated distinct local operator accounts in both processes. A member can see their own ID using the authenticated `/api/me`. Operator status grants reconciliation, diagnostics, emergency controls and recovery review. It confers no spending authority. A configured role file takes precedence. Restart after changing it. The sandbox setup needs a dedicated test business with a known opening balance, statement and balance read permission, test invoice/payout creation and status retrieval, and a preapproved callback endpoint for actual delivery. No account access or public callback was available for this release.

## Worker and controls

`scripts/worker.py --once` performs one bounded iteration. Default continuous mode sleeps five seconds between iterations. It handles up to 20 commands per cycle, promotes durable inbox notifications, periodically compares provider pages and sends monthly circle reminders in small batches. Use the same command with `--mode simulation` for housekeeping only. Launch one normal worker per file. Claims commit before any network call. Pending status checks back off to one hour; callback wakes and independent comparisons can bring recovery forward. A claim without a response keeps its stable identifier and held funds. A process crash before the very first POST may also leave an uncertain command. Investigate it with provider evidence. Creating a replacement would risk duplication. Payout wire references derive from the stable request ID and count of conclusively failed attempts. Changing an unsent draft never changes the wire identity.

Set `COMMONSPRING_WORK_LIMIT` for essential backlog pressure (default 2,000). The operator view shows outstanding commands, queued callbacks and the threshold. New optional feed posts and outgoing submission yield to essential processing; accepted evidence stays persisted. A per-member limit applies to new collection requests. Read notifications older than 30 days and all disposable notifications older than 90 days are pruned in bounded batches. Financial postings, approvals, governance and case histories stay separate from disposable notices. Standard startup disables URL access logging. Monitor disk space and worker freshness externally. An operator must check these signals manually until an authorized monitored deployment exists.

## Reconcile and investigate

1. In **Account security**, complete MFA, then open **Reconciliation**. The operator can run a full statement comparison. The repeatable CLI is `.venv/bin/python scripts/worker.py --mode xendit-test --database data/xendit-test.sqlite3 --reconcile`. Repeat while `state=scanning`. Each committed page retains its cursor and row identifiers. A failed page is incomplete. The worker uses hourly windows with a seven-day updated overlap and a weekly full comparison. Run a full comparison after outages or delayed historical corrections.
2. Confirm mode, expected business, IDR, UTC start/end, age, page and row counts, provider CASH and ledger equivalent. Only settled entries affect cash. A person’s payment date can precede settlement and remains the original provider payment month. A bank balance is neither the sum of spendable amounts nor proof of legal segregation.
3. Investigate missing references and unexpected dashboard payments against original product IDs, fee evidence and source reports. Each finding retains its evidence reference, severity, first/latest run, owner, notes and review history. A known settlement delay is informational. Unexplained scope-specific amounts hold that circle. An unassigned account difference, stale run (24 hours), incomplete coverage or restore quarantine affects the business account. Incoming evidence still processes.
4. Assign a named operator, enter redacted notes, retain private independent evidence in a protected case file and rerun a covering comparison. A second operator may record the resolution after the underlying difference stops recurring. Redismissing a recurring finding cannot produce a clean run. A review note never changes the ledger.
5. A settled linked refund or incoming payout return appears under **Test payments** for the circle’s stewards. Verify signed gross, fee and source reference. Two eligible stewards sign before it posts. For daily processing fees import the original provider debit ID, billing report reference and original intent/IDR line amounts from an independently obtained billing report. The sum must equal the settled debit. Each affected circle reviews its lines and signs the same allocation digest. In Xendit test mode each settled principal movement also holds Rp5,000 of its own circle’s cash for potential daily processing charges. Verified billing allocations consume that allowance up to the actual charge. Any residual stays protected pending authoritative billing treatment. For founding-fund payouts the older test allowance includes 20% headroom and a minimum Rp10,000 hold. These estimates require revalidation. Both allowances are estimates and appear separately from posted fees. A lack of matching evidence holds the difference. This bounded importer accepts up to 200 originating payments per daily debit. Higher volumes need a verified larger report workflow.
6. An operator can pause outgoing locally by circle ID or `account`. A different operator may resume after a current covering run and resolution of material findings. The legacy cash reconciliation workflow cannot restore agreement authority. Protected emergency and recovery pauses require their own independent reviews. A local hold affects Commonspring dispatch only. Provider dashboard and bank access need their own controls.
