# Architecture

## Components

Commonspring is one Python process serving a same-origin JSON API and static browser application. SQLite provides local persistence. There is no frontend compilation step, ORM, distributed queue, external API, or AI dependency.

```mermaid
flowchart TD
  UI["Browser interface"] --> API["FastAPI routes"]
  API --> S["Domain service"]
  API --> SIM["Scenario calculator"]
  S --> DB["SQLite transactions"]
  DB --> L["Cash ledger and reservations"]
  DB --> G["Membership and voting"]
  DB --> A["Sessions, messages, audit"]
```

The frontend uses explicit hash routes and a small state object. Network responses are escaped before insertion into HTML. Sensitive-field filtering belongs to the server. A refresh control retrieves current circle data; it does not promise real-time synchronization.

## Transaction boundary

`Database.transaction(write=True)` opens a separate SQLite connection, enables foreign keys and a busy timeout, then starts `BEGIN IMMEDIATE`. Membership, lifecycle state, balances, duplicate references, and inserts are checked under the same write lock. Exceptions roll back the transaction. Read views use a read transaction so the dashboard sees a consistent snapshot.

SQLite WAL permits readers while the single writer is working. It is appropriate for this local, small-circle demonstration. A future move to PostgreSQL must preserve reservation correctness using explicit row locks or serializable transactions; translating SQL without the concurrency tests is insufficient.

The schema has `PRAGMA user_version=1`. New databases are initialized transactionally, existing version 1 databases are preserved, and unknown newer versions are rejected. No version 0 application was released. Future changes need explicit numbered migrations and migration tests; never reset a user’s database to accommodate a schema change.

## Persistence model

- `users`, `sessions`, and `login_attempts` handle local authentication.
- `circles` holds the fixed charter; `memberships` holds active role and acceptance timestamps.
- `invites` stores token hashes, expiry, and single-use consumption.
- `requests` stores the submission, snapshot of voting rules, deadline, and lifecycle state.
- `eligible_voters` stores a fixed roster and departed members’ revoked voting rights.
- `votes` has one row per request/member; existing ballots may be updated before closure.
- `ledger` holds signed contributions, payouts, and linked reversals; `approved` requests are the reservations.
- `comments`, `notifications`, and `audit_events` support coordination and history.

Database triggers block ordinary UPDATE/DELETE operations against the ledger and audit log, and block charter changes. They are not cryptographic proof against a person who controls the database file and can remove triggers. A blockchain has not been simulated or claimed.

## Authentication and browser boundary

Passwords use salted PBKDF2-HMAC-SHA256 with 600,000 iterations. Sessions use random opaque tokens; only their SHA-256 hashes are stored. Session cookies are HttpOnly and SameSite=Strict, with a 12-hour expiry. Secure cookies are configurable for HTTPS.

Authenticated mutations require a per-session CSRF token. Unsafe cross-origin requests are rejected, JSON is required, and accepted hosts are bounded. Authorization is repeated by the domain service. The current schema and source can be inspected at `/api/openapi.json`; interactive API documentation is intentionally omitted to avoid CDN dependencies.

## Extension guidance

Keep financial calculations in the domain service and test them without a browser. Keep HTTP handlers thin. Add no external payment rail until custody, reconciliation, failure recovery, and applicable legal classification have been designed. Payment success would need externally verified settlement and retry-safe webhook processing; a client-supplied “paid” flag is not enough.

If a frontend framework becomes useful later, retain the API and domain tests while replacing views incrementally. The current lack of a framework is a setup and portability choice, not an architectural requirement.

## References

- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
- [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [FastAPI static files](https://fastapi.tiangolo.com/tutorial/static-files/)
- [Python SQLite backup API](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup)
