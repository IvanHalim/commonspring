# Commonspring v0.3 handoff

Open the repository README for installation. The initial version-2 source archive is preserved. The release archive uses an explicit file manifest independent of Git status. Work stayed local. Existing working data was never used for seeding, migration rehearsal, testing, benchmarks or release verification.

## Resume safely

- Use a temporary simulation file for examples, and only a separate new file for a securely supplied Xendit test business. The disconnected test transport cannot open a network connection. [Operator guide](docs/OPERATIONS.md)
- Historical schema and fixtures live in `commonspring/schema.sql`, `commonspring/migrations/002.sql` and `tests/fixtures/v1_records.sql`. Migration 003 adds the environment, provider records, security and governance tables, private monthly credit source and indexed summaries.
- Start at `commonspring/payments.py` for submission and settled effect, `reconciliation.py` for account comparisons, `billing.py` for allocated fee evidence, `protection.py` for TOTP/recovery, and `governance.py` for proposals and prospective obligations. Changes to eligibility must preserve the reservation/uncertainty boundary after a committed outbound claim.
- Run the backend suite, both local browser suites, the offline benchmark and the archive verification command in the README. Use the synthetic provider suite’s older-snapshot drill before changing restore or replay behavior. [Verification](VERIFICATION.md)
- The cost model inputs are explicit estimates. Keep a dated measurement and source before changing capacity targets, provider pricing assumptions or staff effort. [Model and limits](docs/COST_AND_SCALING.md)
- Obtain separately authorized test credentials and reachable callback access before claiming any actual sandbox flow. The public SDK establishes the intended contract. Only provider-side observations can settle account entitlement, asynchronous states, reporting shapes and effective fees. Record the operation, scope, UTC time and redacted evidence for each bounded check.
- Custody, enforceable provider administration, partner approval, privacy/legal review, independent assessment, an external dispute route and staffing remain external decisions. The current code has no live-money mode. [Readiness register](docs/READINESS.md)
