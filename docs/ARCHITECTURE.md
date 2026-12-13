# Period implementation · schema 4

The browser, HTTP application, local SQLite writer and optional worker retain the original deployment shape. A term belongs to one circle and one immutable database environment. Version numbers are per circle. No cross-period deposit sweep runs.

| Module | Transaction boundary |
| --- | --- |
| `terms.py` | Create or reopen proposal, hold a particular token, accept a snapshot, activate, evaluate full months and calendar credit, end and release. Partial unique indexes limit active ownership and commitments. |
| `support.py` | Record a structured need, encrypted text evidence, a frozen electorate, decisions, communications and exercise. The first valid exercise changes the token, commitment, grant, allocations, private log and notice together. |
| `money.py` | Record receipt attribution and immutable owner entries. Reserve exact allocations under the same lock as the balance check. Bind one order to sources, beneficiary, amount and destination. |
| `cases.py`, `review.py` | Resolve linked conflicts before assignment. Scope private evidence, reasoned holds and reviewed corrections to one procedure. No public audit payload contains the reviewer evidence or named vote. |
| `payments.py`, `reconciliation.py` | Link provider commands to the period. Exclude those movements from the founding fund, compare ownership with settled net movements and cash. Recheck authorization before recording the outbound claim. |
| `worker.py`, `db.py` | Process bounded batches of due proposals, agreements, funding, votes and veto windows. Persist deadlines and eligibility in SQLite. Repeat from current state after restart. |

## Invariants and failure handling

- Acquire the SQLite writer lock before examining spendable balances, competing reservations or a decision. A sensitive HTTP action checks its session proof again after acquiring the lock. Domain failure rolls back the entire command.
- Preserve both the original electorate and the current eligibility check. Later admissions cannot add a voter to a pending application. Earlier ballot records and events remain available to the procedure.
- Period obligations use only their confirmed sources. Legacy monthly totals exclude period deposits. The existing private global credit still spans the database.
- A hold blocks payment finalization and submission. The vote and veto clocks continue. If a hold wins the lock before dispatch, no command leaves. Once the outbound marker wins, late objections cannot manufacture a cancellation or a cash return.
- A confirmed payout posts once to the original sources. A later correction requires new evidence, preserves the entry and changes availability by linked deltas. Protect uncertain reservations across recovery. A restored snapshot cannot establish token availability.

[Money diagram](MONEY.md) · [Veto lifecycle](TERMS.md) · [Migrations and restore boundary](MIGRATIONS.md) · [Measured limits](PERFORMANCE.md)

---

# Architecture

FastAPI serves same-origin JSON and bundled ES modules. SQLite WAL with foreign keys and `BEGIN IMMEDIATE` serializes each domain mutation. One optional local worker handles durable commands, independent comparison and notification housekeeping. There is no mandatory hosted service for the demo, simulator or cost model.

| Boundary | Implementation | Consistency and visibility |
| --- | --- | --- |
| Existing circle core | `services.py`, `authority.py`, `agreements.py`, `community.py` and `cases.py` | Frozen vote rosters, member-scoped views, immutable historical documents, linked cash corrections, private reports and reviewer recusal. |
| Isolated money source | `db.py`, `migrations/003.sql` | Each database is permanently bound to mode and business. Old schemas migrate only to simulation. Namespace triggers reject cross-mode postings. |
| Requests and settlement | `provider.py`, `payments.py` and `fixture_provider.py` | An intent records principal, IDR, requester, request, destination version, fee cap, policy and digest. Command claim commits before HTTPS. Acknowledgement loss leads to GET-only recovery. Confirmed principal and fees enter append-only movements once per provider transaction ID. |
| Reconciliation and corrections | `reconciliation.py` and `billing.py` | Independent updated-time pages and cash snapshots, persistent checkpoints, severity and scoped holds. Case explanation, accounting correction and resumption have distinct authorization paths. |
| Identity | `security.py` and `protection.py` | Opaque sessions, PBKDF2 and CSRF continue. TOTP seeds and destinations use Fernet. Session-step proof, rate counters, recovery digests and approval invalidation are transactional. |
| Member decisions and participation | `governance.py` and migration triggers | Proposals, frozen voter snapshots, prospective policies, explicit acceptance and private hardship. Positive source balances drive one private credit per user and UTC month inside the bound environment. |
| Interfaces | `app.py`, `routes.py`, `release_api.py` and `static/` | Shared accessible forms and circle navigation. Member pages omit unrelated payments, named ballots, other circles’ participation, case evidence and protected destination fields. |
| Recovery and capacity | `worker.py`, `recovery.py` and `scripts/` | Restore in a fresh file, no automatic resend, bounded processing and repeatable local workload and cost measurement. |

## Failure boundaries

The database and provider never share a transaction. Dispatch persists the stable ID and sent marker under the authorization lock. A lost response, worker restart or restored queued payout can be recovered through the same reference. A result with an unknown state or inconsistent amounts is held for investigation. A verified product success and settled transaction record must agree before spendable principal is added. A subsequent independent account sweep checks for missing, extra, delayed or changed postings. Refunded principal and transaction fees stay distinct.

Read views use incremental per-circle totals, paginated ledger and scoped per-member/month indexes. Authorization and reservation checks calculate from authoritative postings within the write transaction. Historic ledger exports remain available to authorized circle members. Resource and integration limits, including the single-writer system and manual exceptions, are quantified separately. [Scaling](COST_AND_SCALING.md) · [Provider contracts](PROVIDER.md)
