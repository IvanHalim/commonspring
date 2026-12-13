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
