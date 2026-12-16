# Commonspring v0.5 architecture

One same-origin FastAPI application serves the bundled interface. A periodic worker shares SQLite WAL with the web process. A single writer serializes money and governance changes. All external effects use durable commands. Confirmed incoming evidence remains processable during an outgoing pause.

```mermaid
flowchart TD
  U[Member browser] --> G[Session, CSRF and MFA guards]
  G --> T[Versioned agreement and participants]
  T --> V[Independent verification]
  V --> E[Frozen electorate and deadlines]
  V --> A[Owner assessments and reservations]
  E --> D[Vote result]
  A --> O[Personal opt-outs and gifts]
  D --> P[Minimum and two payment approvals]
  O --> P
  P --> I[Durable parent and source instructions]
  I --> F[Disconnected provider fixture]
  F --> R[Readback and statement matching]
  R --> J[Append-only ownership journal]
  T --> C[Closure]
  C --> J
  J --> B[Owner balances and unresolved holds]
  G --> Q[Private evidence and independent appeals]
  Q --> P
  W[Local worker] --> E
  W --> C
  W --> N[Reminders and delivery receipts]
```

| Boundary | Implementation and authority |
| --- | --- |
| Agreements | `terms.py` stores the offer and roster digest, explicit signatures, dated membership, monthly adjustments and reviewed exit. A unique active period per circle and a separate row per eligible owner govern the allowance. |
| Procedure | `support.py` fixes terms, electorate, sources and deadlines at verification. Invalid ballots cannot shrink quorum. `review.py` and `cases.py` separate evidence, challenges, holds and appeal. |
| Funds | `money.py` checks source totals under the same write lock as the reservation. `limits.py` accounts for pending receipts and pending and completed outgoing principal. A transfer between free and locked ownership changes no cash. |
| Payments | `payments.py`, `batches.py`, `billing.py` and `reconciliation.py` retain source evidence, distinct authorization, submission markers, verified readbacks, settlement, returns and costs. The current network adapter lacks commitment capabilities. |
| Founding charter | `services.py`, `authority.py`, `agreements.py`, `governance.py` and `community.py` retain existing social, gift and participation history. A founding donation cannot fund a new commitment. Pilot configuration excludes this second source. |
| Access | `app.py`, `routes.py`, `release_api.py`, `protection.py` and `operations.py` apply session, CSRF, identity and role checks. Sensitive commands recheck the session under the writer lock. The member projection omits other balances, ballots and exemption identities. |
| Durability | `db.py` runs atomic upgrades. `recovery.py` supports protected checkpoints and independent receipt comparison. `operations.py` enforces controlled resumption. A snapshot alone remains quarantined. |
| Background work | `worker.py` advances expired proposals and requests in bounded batches, drives evidence and reconciliation, runs reminders and records health. `notices.py` limits delivery attempts. Reads advance overdue work under a new writer transaction. Server deadlines also apply on mutation. |

## Failure boundaries

Never hold a database transaction open over a provider call. Persist the attempt first. A timeout leaves the original reference and affected sources in place. Use a lookup, statement evidence and operator escalation. Deleting a pending transfer would break ownership. A safety hold prevents a new payment from leaving. No private dispute can reverse an already submitted payment by itself.

The local checkpoint fixture stores compressed encrypted full images and receipts, with a 128 MiB uncompressed ceiling. It needs an independently held latest witness and off-host administration for a deployed guarantee. See [recovery](RECOVERY.md), [sizing](PERFORMANCE.md), [migration](MIGRATIONS.md) and [capabilities](PROVIDER.md).
