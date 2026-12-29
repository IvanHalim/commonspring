# Changelog

## 0.6.0 · 30 December 2026

- Added opt-in policy 6, equal whole-rupiah assessments that exclude the applicant, individual exposure budgets, full-electorate voting and cumulative beneficiary ceilings.
- Added private outside review, emergency decisions, scoped relief, expiring authority, conflicts, time-bounded holds, exact payout offers and fresh checks before dispatch.
- Added notice-based exits, separate settlement staffing, scheduled deposit evidence, missed-duty reminders, corrections, explicit recovery and independent appeals.
- Added schema 6 with interrupted-upgrade tests, eight synthetic comparison runs, responsive member and staff journeys, a revised requirements specification and release checks. Policy 5 terms remain usable. Only local synthetic exercises are authorized.

## 0.5.0 · 17 December 2026

- Replaced anonymous new-period funding with owner commitments, equal frozen shares, free wallet top-ups, voluntary gap funding, tracked payouts and release of each owner's remaining claim.
- Replaced the absolute veto with one personal exemption per member and collective contract. Added scheduled decisions, separate nonresponse, deadlines, sponsor charges and reviewed early exit.
- Added schema-4 preflight and archives, source-level provider evidence, a test notification outbox, fixed pilot limits, protected recovery and independent operator controls.
- Updated browser workflows, tests, seeded comparisons, local workload evidence, partner questions, runbooks and release verification. The release remains simulation-only for member-owned money.

## Historical releases

## 0.4.0 · 14 December 2026

- Added separate, versioned financial periods with explicit final acceptance, roster changes, late admission, renewal and voluntary commitment of earned vetoes.
- Added personal ownership, hybrid splits, gift reservations, signed payment orders, exit settlement and source-aware test-provider reconciliation. Existing shared money remains in the original account.
- Added encrypted statement evidence, independent verification, a rolling cap, cooldowns, scoped review holds, procedural corrections and genuine blocking vetoes on shared grants.
- Added a fresh synthetic completed period, 15 seeded comparisons, cost projections, local concurrency measurements, migration and restore tests, and desktop and narrow-screen workflows.
- Kept live payments disabled. Existing provider fees prevent the new zero-fee payout path on the configured Xendit test adapter.

## 0.3.0 · 11 December 2026

- Added isolated provider test money, durable commands, validated callbacks and independent transaction/balance reconciliation.
- Added MFA, one-use recovery, session management, destination approval, workload controls, encrypted backup and restoration quarantine.
- Added bounded governance ballots, prospective agreements, private adjustments, escalation routing preferences, request history and one equal credit per UTC contribution month.
- Added a custody decision, provider evidence matrix, security self-assessment, cost model, measured workloads and separate external readiness requirements.

## 0.2.0 · 10 December 2026

- Added an additive, atomic schema upgrade, immutable versioned agreements, explicit acceptance events, personal downloads and submission agreement references.
- Added exact-payload proposals, two-account signatures and separate execution for simulated payouts and reversals. Established steward appointments require co-authorization. Founder and migrated circles have an explicit setup phase.
- Added private complaints, scoped party statements, conflict challenges, separate conflict checking, response targets, reasoned decisions, tracked remedies and an independent appeal. Former and suspended members retain personal case access.
- Added opt-in community profiles, a paginated circle feed, announcements, nonfinancial help status, appreciation, comments, reporting, audited moderation and appeal.
- Preserved v0.1 voting, reservation accounting, retry-safe contributions, request reconsideration and the deterministic simulator. Hardened notification visibility after role changes and isolated internal ledger references from member-supplied references.
- Expanded the opt-in synthetic demo to six accounts. Fresh seeding is all-or-nothing. Existing demo databases are preserved.
- Updated the responsive interface, skip navigation, narrow-width layout, migration fixtures, browser and domain checks, and repeatable release packaging.

### Intentional API changes

Creating a circle or accepting an invitation requires `version: 2` and `accept_rules: true`. Use the agreement preview first. The existing payout and reversal endpoints now return proposals. A second eligible account posts the digest to the approval endpoint, then a signer posts it to execution. The existing promotion endpoint creates a nomination. The separate endorsement endpoint grants the role.

## 0.1.0

Initial local simulation with private circles, accounts, fixed charters, invitations, contributions, assistance ballots, reservations, single-steward payout recording, linked reversals, discussions, in-app notifications and a deterministic simulator.
