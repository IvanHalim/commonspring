# Payment provider boundary for v0.5

**Checked 17 December 2026. No external sandbox result or business entitlement is recorded.** New member agreements run in local simulation or against the disconnected fixture. The legacy Xendit test adapter cannot fund a member agreement. No live adapter exists.

## Current product questions

- Xendit describes merchant subaccounts with their own histories and balances. The overview includes different withdrawal arrangements. Verify the actual account holder, dashboard permissions, API scope, withdrawal rights and recovery controls with the provider. [XenPlatform overview](https://docs.xendit.co/docs/xenplatform-overview)
- Accounts V3 changes identity, verification, channel activation and webhook rules. Legacy `OWNED` and `MANAGED` values disappear from the creation request. The guide limits test subaccounts to corporations in the master account's country. It announces a pause on in-house transfers from 1 February 2027. Splitting an incoming transaction cannot establish authority for a later collective debit. Ask which version, legal entity and rails can exercise this use case in a sandbox. Do not use live mode to bridge a test limitation. [Accounts V3 migration guide](https://docs.xendit.co/docs/xenplatform-v3-api-migration-guide)
- The current payout example uses `/v3/payouts`. The preserved single-business test adapter calls `/v2/payouts` with IDR and ID_BCA, and `/v2/invoices` with BCA. Confirm exact versions, channel activation, test funds, authentication and account limits before a separately authorized trial. [Payout integration guide](https://docs.xendit.co/docs/integration-payouts)
- Xendit's Indonesian service terms address consent records, reversals and merchant risk reserves. Obtain written confirmation of authority for this specific use of member funds and an independent legal assessment. [Indonesian service terms](https://www.xendit.co/id/syarat-dan-ketentuan/) · [Custody decision](CUSTODY.md)

## Capability register

The adapter contract is in `commonspring/provider.py`. An implemented operation describes the code path and carries no assertion about a particular business account. The full member feature additionally requires a disconnected fixture environment. A development key cannot change that rule.

| Capability | Simulation and disconnected provider evidence | External evidence still needed |
| --- | --- | --- |
| Identity binding, attributable balances | Synthetic member IDs mapped to collection references. Independent fixture statements reconstruct per-member totals. | Ownership and verification records, distinct people, destination binding, member statements and right to redeem. |
| Collection | No credit until a positive payment product and an independently retrieved settled statement agree. Synthetic pending, failed, duplicate, delayed and conflicting evidence. | Account-specific checkout and test bank, reference uniqueness, timestamps, minimums, callbacks and redacted settlement record. |
| Commitment enforcement and release | The application serializes commitments and frees each owner's remaining amount at expiry. The fixture additionally secures individual sources before the external payout. | A durable restriction for the full term across dashboard, API, scheduled withdrawal, support and recovery channels. Independent evidence of early exit and release. |
| Authorized debit, credential scope | Local role checks, two authenticated stewards, immutable instruction and source manifest. The synthetic account checks each source's funds. | Partner-enforced independent authorization and account-level scope. Include credentials, administrators, key rotation and emergency access. |
| Payout and source recovery | Stable IDs, pre-send markers, separate child lookups, all-or-hold dispatch and failure compensation. | Approved payout API version and rail, idempotency lifetime, positive proof of terminal failure, partial outcomes, finality and reversal. |
| Statements, fees, returns | Time-bounded pages, original-product check, cash and member reconciliation, sponsor credit, immediate fee and VAT, delayed invoice, retained charges, linked partial and full returns. | Original statements and billing reports, balance scope, cutoff semantics, linked returns, rate limits, signed price schedule and identified sponsor. |

The local simulation has no network boundary and settles at the second eligible signature. The disconnected fixture has a separate in-memory set of products, source holds, member mappings and statements. Its failure switches are available to tests only. In the recovery drill the fixture survives the loss of the application database. Losing that independent evidence too leaves an unresolved outcome. Neither local mode verifies an actual consumer lock, production identity or partner-side multiple control.

## Executable sandbox checklist

Run from the extracted root with the project interpreter.

```sh
.venv/bin/python scripts/sandbox_check.py
.venv/bin/python scripts/sandbox_check.py --exercise
.venv/bin/python scripts/sandbox_check.py --strict
```

The first command prints a redacted local capability and evidence inventory. The second runs the disconnected contract tests. The last returns **2** while external validation remains blocked. Success of the offline tests is separate from this gate. The script makes no network requests. It checks only local syntax for configured test credentials, prints no key values and persists no secrets. The release environment lacked a complete authorized test configuration.

For a future separately authorized sandbox exercise, the provider integration lead records the following evidence with a dated independent reviewer. Keep raw account identifiers, tokens, customer details and webhook payloads out of the repository. Store redacted proof references and hashes in independently controlled storage.

1. Obtain written test permission for the exact account type, business, IDR rail, API version, synthetic participants and scope. Confirm that the test account can represent this model. If it cannot, record unsupported and stop. No fallback pooled account.
2. Isolate the test database and callback endpoint. Confirm test-only permissions, TLS and origin configuration, rotation, account ID pinning and least-privilege access. Record both denied and permitted operations under each relevant role.
3. Match a synthetic credited receipt to its product, callback, independent statement and net title. Repeat for expiration, wrong business, forged notification, delayed settlement and refund. A browser redirect is never a receipt.
4. Demonstrate source reservation, denied parallel withdrawal, partial source failure, uncertain acknowledgement and positive release proof. Verify all channels including administrative recovery. Obtain the exact accepted amount, destination version and fee source for each signed instruction.
5. Reconcile each member, the sponsor and aggregate cash after successful and returned payouts. Compare any retained charge and later invoice against the original source. Exercise pagination, restart and the original-reference lookup after response loss. Require no unexplained discrepancy or duplicate effect.
6. Rehearse expiry with a pending transfer. Demonstrate controlled recovery, reasoned holds, independent review and final release. Attach the partner's confirmation of the model and evaluate the remaining [readiness gates](READINESS.md) independently.

See [money and correction rules](MONEY.md) and [operating assumptions](COST_AND_SCALING.md). A test result cannot authorize a live pilot.
