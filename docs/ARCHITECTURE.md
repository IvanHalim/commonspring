# Commonspring v0.6 architecture

One same-origin FastAPI application serves the bundled interface. A periodic worker shares SQLite WAL with the web process. A single writer serializes money and governance changes. All external effects use durable commands. Confirmed incoming evidence remains processable during an outgoing pause.

```mermaid
flowchart TD
  U[Member browser] --> G[Session, CSRF and MFA guards]
  G --> T[Versioned agreement and participants]
  T --> H[Eligibility and exposure budgets]
  H --> V[Steward verification]
  V --> E[Frozen electorate and deadlines]
  V --> A[Owner assessments and reservations]
  E --> D[Vote result]
  A --> O[Personal opt-outs and gifts]
  D --> M[Minimum and expiry checks]
  O --> M
  M --> L[Exact recipient confirmation]
  L --> P[Finalization and two independent signatures]
  P --> I[Durable parent and source instructions]
  I --> F[Disconnected provider fixture]
  F --> R[Readback and statement matching]
  R --> J[Append-only ownership journal]
  T --> C[Closure]
  C --> J
  J --> B[Owner balances and unresolved holds]
  G --> Q[Private evidence and independent appeals]
  Q --> P
  Q --> V
  W[Local worker] --> E
  W --> H
  W --> C
  W --> N[Reminders and delivery receipts]
```

| Boundary | Implementation and authority |
| --- | --- |
| Agreements | `terms.py` persists the dated policy, offer digest, roster and acceptances. `participation.py` tracks individual budgets, qualifying months, adjusted obligations, missed episodes, exit and reactivation. The accepted schedule controls cutoffs. |
| Assessment | `support.py` manages applications, ballots and gifts. `fair.py` computes private previews and binding reservations from the same plan, freezes both rosters and derives beneficiary and funder usage from allocations and ownership entries. The browser renders the viewer’s projection. |
| Review | `independent.py` checks outside coverage, scoped appointments, conflicts, emergency authority and review deadlines. `review.py` and `cases.py` handle reports, holds and independent appeal. `scripts/staff.py` appoints five distinct outside accounts in a local simulation. |
| Authorization | `fair.py` binds the recipient’s response to the offer digest and deadline. Finalization and dispatch recheck the authorized plan. Two eligible stewards distinct from applicant and verifier must sign. Fallback signers can authorize only scoped owner settlements. |
| Funds | `money.py` checks source totals under the same write lock as the reservation. `limits.py` accounts for pending receipts and pending and completed outgoing principal. A transfer between free and locked ownership changes no cash. |
| Payments | `payments.py`, `batches.py`, `billing.py` and `reconciliation.py` retain source evidence, distinct authorization, submission markers, verified readbacks, settlement, returns and costs. The current network adapter lacks commitment capabilities. |
| Founding charter | `services.py`, `authority.py`, `agreements.py`, `governance.py` and `community.py` retain existing social, gift and participation history. A founding donation cannot fund a new commitment. Pilot configuration excludes this second source. |
| Access | `app.py`, `routes.py`, `release_api.py`, `protection.py` and `operations.py` apply session, CSRF, identity and role checks. Sensitive commands recheck the session under the writer lock. The member projection omits other balances, ballots and exemption identities. |
| Durability | `db.py` runs atomic upgrades. `recovery.py` supports protected checkpoints and independent receipt comparison. `operations.py` enforces controlled resumption. A snapshot alone remains quarantined. |
| Background work | `worker.py` advances expired proposals and requests in bounded batches, drives evidence and reconciliation, runs reminders and records health. `notices.py` limits delivery attempts. Reads advance overdue work under a new writer transaction. Server deadlines also apply on mutation. |

## Version boundaries

The diagram follows a policy 6 collective grant. A personal withdrawal or gift-only request has no collective ballot. Policy 5 retains its original assessment, vote and exit paths. The founding ledger remains separate. A schema upgrade cannot supply agreement consent or convert historical donations into owner claims.

The [five-member comparison](../scripts/five_members.py) changes recipient eligibility in a disposable process only. The web application and worker share the accepted policy calculations. See [results](five_members.json), [decisions](DECISIONS_V0_6.md), [requirements](Commonspring_v0.6_Software_Requirements_Specification.md) and [acceptance checks](ACCEPTANCE_V0_6.md).

## Failure boundaries

Never hold a database transaction open over a provider call. Persist the attempt first. A timeout leaves the original reference and affected sources in place. Use a lookup, statement evidence and operator escalation. Deleting a pending transfer would break ownership. A safety hold prevents a new payment from leaving. No private dispute can reverse an already submitted payment by itself.

The local checkpoint fixture stores compressed encrypted full images and receipts, with a 128 MiB uncompressed ceiling. It needs an independently held latest witness and off-host administration for a deployed guarantee. See [recovery](RECOVERY.md), [sizing](PERFORMANCE.md), [migration](MIGRATIONS.md) and [capabilities](PROVIDER.md).
