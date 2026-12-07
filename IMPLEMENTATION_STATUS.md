# Commonspring v0.1 — implementation status

Prepared 7 December 2026. This is a runnable, local proof of concept with persistent SQLite data and a complete simulated assistance workflow.

## Completed

- Account registration, login/logout, password hashing, expiring sessions, and basic login throttling.
- Multiple private circles, accepted fixed charters, member/steward permissions, expiring single-use invitations, and departures.
- Whole-rupiah simulated contributions with duplicate-reference protection and private monthly progress.
- Assistance requests with a shared summary, optional name disclosure, and server-filtered private clarification.
- Frozen eligible-voter rosters, equal ballots, applicant exclusion, quorum, abstention, exact approval thresholds, deadlines, and explicit finalization.
- Atomic fund reservation, an explicit unfunded state, later reservation, separate simulated payout, and prevention of duplicate payouts.
- Append-only cash ledger, linked corrections, reconciliation, permission-aware CSV export, and circle history.
- Public/private request discussion, in-app notifications, and manual contribution reminders.
- One reconsideration for an original rejected/expired request.
- Deterministic fund-capacity simulator with missed contributions and a shared shock.
- Desktop and mobile interface, opt-in fictional demo, one-command bootstrap, backup command, tests, and Codex continuation guidance.

## Concrete findings fixed during implementation

- Departing and rejoining could have restored voting rights on an old roster. Departure now revokes those rights permanently for open requests while preserving existing ballots and the denominator; a regression test covers it.
- Browser checks exposed an oversized mobile header and grid overflow. Header controls now fit the mobile width, and grid children can shrink while tables scroll within their panels.
- After account creation, logout retained the registration screen. Logout now returns to sign-in.
- Invitation preview initially put the invitation token in an API URL. Preview now sends it in a JSON body, so ordinary access logs do not record the token.
- Origin checks now compare both scheme and host, including rejection of malformed origins. Registration's actual response status matches its documented 201 status.

## Explicit boundaries

All money is simulated. There is no custody, settlement, recurring collection, lending, investment, insurance, AI eligibility decision, blockchain integration, or guarantee of assistance. There are no placeholders pretending these integrations exist.

Charters are fixed for this release. Role removal, member-voted charter amendments, allocation of scarce funds across competing requests, and independent grievance handling require further product decisions. Invitation possession is not verified identity. Current stewards can see private request records.

The project is suitable for local exploration and feedback with fictional data. Its technical checks do not establish financial sustainability, community demand, governance fairness, or production security. See `docs/SECURITY_AND_LIMITATIONS.md` and `VERIFICATION.md` for the precise boundary.

## Continue from here

Start with the demo, then test a new empty circle with a few fictional accounts. Record which rules are confusing and which decisions people find unfair. Use `CODEX_HANDOFF.md` to continue from this implementation without rebuilding it from scratch. No remote repository or deployment is required for the handoff.
