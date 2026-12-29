# Policy 6 rehearsal limits

**Simulation only, 30 December 2026.** Use the [fresh demo](../README.md) and [staffing instructions](OPERATIONS.md). Before activating, inspect each person's budget and the earliest achievable tier. Three full months ending exactly at expiry give no usable ordinary tier under default rules. Do not promise ordinary funding in that window. Plan enough time for a decision, exemptions, confirmation and payment. Exercise an emergency, missed obligation, independent appeal and exit in the [browser fixture](../tests/browser_fair.py).

The fixed pilot still limits seats, funds, commitments, requests and outgoing aid. Its Rp100,000 commitment and Rp200,000 request limits are tighter than the [one-year comparison](SCENARIOS.md). That experiment uses the general synthetic environment with the normal controls enabled. Never disable a pilot ceiling to reproduce it. The applicant pays zero under policy 6. With ten members at most nine fund a single applicant. At a Rp20,000 individual maximum that means at most Rp180,000 before other limits. A first-tier allowance of Rp100,000 lowers that to Rp99,999 in nine equal shares.

Check the [readiness register](READINESS.md) before considering any external operation. No evidence here authorizes one.

## Historical policy 5 rehearsal and pilot gates

**Status on 17 December 2026** — synthetic rehearsal only. All real appointments, independent approval, custody, identity controls, escalation channels and provider permissions remain unassigned or unverified. [Readiness register](READINESS.md) · [Custody decisions](CUSTODY.md)

## Scope and setup

Use a new empty simulation and one private invited circle. Choose shared member-attributed commitments, ten seats, equal assessments including the requester, no reserve and no early closure. The example dates are 1 January to 1 April 2027 at 00:00 UTC. Draft and activate within the proposal window before the start. Collect fresh consent from every participant. Use only synthetic identifiers and invented expense statements.

| Limit | Synthetic preset |
| --- | ---: |
| Active seats | 10 |
| Commitment per member | Rp100,000 |
| Mandatory deduction per member per request | Rp20,000 |
| Request or payout | Rp200,000 |
| Total member funds | Rp1,200,000 |
| Cumulative outgoing activity including outstanding allocations | Rp1,500,000 |

1. Create a protected **simulation** on a restricted host following [recovery setup](RECOVERY.md). Start the ordinary app on loopback without demo seeding. Register synthetic accounts, create the circle and admit only invited participants. Copy opaque account IDs from the authenticated account view and the circle ID from the circle list. Close registration after setup. No real documents, banking information or external messages.
2. Before posting to the founding ledger or creating any agreement, stop writers and set the fixed policy. The example uses Unix seconds. Keep the same field key, backup key and recovery directory on this command and all application and worker processes.

```sh
.venv/bin/python -m commonspring.limits data/pilot.sqlite3 "$CIRCLE_ID" 1798761600 1806537600
```

3. Use the in-app governance ballot to appoint stewards, then enroll eligible ordinary members for independent case review. Enroll MFA separately on each designated account. Copy [the empty role template](../deploy/roles.example.json) to private configuration, replacing each slot with actual synthetic IDs. The template deliberately fails validation until populated. Set `COMMONSPRING_ROLES` to that file. Distinct IDs are required across groups. Steward and reviewer appointments also require actual in-app roles. The file grants operator and recovery privileges and must have independent change control. A substitute receives no automatic elevated permissions.
4. Rehearse one member opting out and a permitted Rp180,000 payment. Verify a second request cannot use their allowance. Model an unavailable steward, a destination change, an uncertain payout, an unanswered complaint and a lost primary. The preset simulation uses a fixed synthetic recipient and zero payout fees. The disconnected fixture separately exercises sponsorship and holds. An actual rail requires evidenced funding for the sponsor fee cap, processing, tax and any delayed billing before authorization. Never backfill fees with a member's commitment.
5. Exposure limits include open reservations. Report headroom separately from the current balance. Do not change accepted terms or raise caps to clear an exception. Resolve or cancel safely, and require a new explicitly accepted agreement for changed rights.

## People and identity controls

| Role | Minimum configuration | Duty and absence coverage |
| --- | --- | --- |
| Stewards | 3 | Two eligible current signers apart from the beneficiary. A steward-recipient leaves exactly two. Pause on any further absence and use a noticed replacement ballot. |
| Operators | 2 | One investigates and another independently resolves or resumes. Keep the stop in place if either is unavailable. |
| Custodians | 2 | Separate custody and backup recovery checks, plus two independent identity checks for lost MFA. If a custodian is the subject, appoint a qualified independent replacement first. |
| Independent reviewers | 2 | Recusal and a different appeal reviewer. Conflicts can exhaust this pool. Escalate through an agreed independent channel before a real pilot. |
| Substitute | 1 or more | Trained and provisioned separately, with documented handover and a new role assignment before exercising authority. |

Before admitting real people, require an authorized provider and independently reviewed identity process. Two trained staff check a distinct verified partner identity per participant, record only an opaque partner attestation and its validity, resolve duplicates privately, and bind it to the authenticated account. Confirm payout ownership through independent partner evidence matching that same identity and the exact current destination. Recheck changes and invalidate superseded instructions. Verify separate devices, role control, recovery channels and signatory independence. Neither email, application role counts nor a synthetic account-holder name establishes these facts. These are unverified gates.

For a lost authenticator use the existing password and unused one-time recovery code. If both the factor and codes are lost, two independent custodians each verify identity through a previously established channel and a distinct partner record. Under fresh MFA each submits the target ID, an opaque unique check reference and confirmation through `POST /api/operations/identity-review`. The second includes the first review ID within 30 minutes. Each custodian hands their own 32-character fragment privately to the member. A second confirmation disables the lost authenticator and invalidates sessions, standing recovery codes and pending authority. Expired fragments require a fresh dual check. They never reactivate a reported lost factor. The member concatenates first then second and signs in using their existing password with the recovery-code option within ten minutes. Re-enroll immediately, confirm destinations and sign new instructions. No staff member can choose the member's password or retrieve both fragments. Loss of the password, missing staff, suspected coercion or unverifiable identity requires a maintained hold and independent resolution. The software records attestations without validating the underlying real identity checks.

## Daily operation and closure

- Before opening and every operating day, verify worker freshness, backup receipt coverage, account limits, sponsor capacity, reviewer availability and consent. Check the notification queue and failed deliveries. A generated in-app notice or test receipt proves no external delivery. Keep the voting deadline unchanged if a member does not respond.
- Match provider product state, source references, settled principal, charges, sponsor funding, corrections, cash and attributed balances from the previous cutoff. Compare a full statement at least daily in a provider exercise. Require an independent second review and preserve redacted evidence. For the simulation use the local ownership journal and supplied fixture tests. No bank statement is generated.
- Pause new outgoings on unexplained differences, identity conflicts, insufficient fees, lost custody controls, unavailable backups, unresolved remote ambiguity, access compromise or failed operational coverage. Escalate using [incident targets](INCIDENTS.md). A pause cannot revoke a submitted transfer or disable partner dashboards.
- At the end stop new requests and commitments. Process due votes and unsent orders. Verify each member's free balance increased by their exact unused committed amount less specifically identified holds. Assign each hold to an operator and independent reviewer with a next review time. Match unresolved references daily until resolved. Offer the original owner's settlement route with current identity, destination and two signatures. Confirm zero unexplained balances and holds before signing closure. Preserve original statements, cases and decisions. Do not auto-renew.

## Private HTTPS review configuration

The [Caddy configuration](../deploy/Caddyfile), [web unit](../deploy/commonspring.service), [worker unit](../deploy/commonspring-worker.service) and [entry point](../scripts/pilot.py) describe a closed Linux rehearsal. They have not been deployed. Never expose the development server directly.

- Prepare an isolated host with systemd credential support, Caddy, CPython with SQLite serialization and the pinned runtime environment in `/opt/commonspring/.venv`. Keep package files read-only. Provision an unprivileged `commonspring` user and private encrypted writable data and temporary storage. Use the unit's explicit paths for the prepared database, role file, separate key files and dedicated recovery mount. Only the credential manager may read source secret files. A real evidence sink requires independent append-only administration.
- Resolve `circle.test` on a private test network only. Supply a separately issued private test certificate and key, with access restricted to the reverse proxy. Trust the private CA only on designated test clients. No automatic public certificate issuance is configured. Caddy forwards to loopback only. The app requires HTTPS, the exact host, matching mutation Origin, CSRF and secure cookies. Registration and callback routes are closed. Limit host access and deny direct access to the upstream, including untrusted local processes.
- Validate artifacts on the target system before any authorized rehearsal. Run `caddy validate --config deploy/Caddyfile --adapter caddyfile` with the test certificate available, and `systemd-analyze verify deploy/commonspring.service deploy/commonspring-worker.service` with the runtime installed. Supervise one process for each unit. Restart both after controlled configuration changes. An external monitor should run `scripts/pilot.py check` every minute under equivalent protected credentials and inspect the private HTTPS health endpoint. Alert on a nonzero check, stale worker, missing evidence, storage thresholds and repeated restarts. Suppress body, query, credential and case logging.
- `tests.test_operations_v5.HTTPSRehearsal` exercises the application entry point through FastAPI TestClient. Certificate validation, real proxy behavior, host restrictions, process supervision and monitoring need deployed verification.
