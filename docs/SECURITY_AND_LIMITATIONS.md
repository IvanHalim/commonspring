# Security and limitations

This is a local simulated-money proof of concept. Its controls make the prototype meaningfully testable, but it has not undergone an independent security audit or been approved for holding or transferring real funds.

## Implemented controls

- Hashed passwords; opaque, expiring server-side sessions; HttpOnly/SameSite cookies; explicit logout revocation.
- Login failure throttling by email address, strict host handling, CSRF tokens, and same-origin mutation checks.
- Per-request active-membership and steward authorization, including export routes.
- Sensitive-field filtering on the server, private clarification visibility, and pseudonymous applicant comments.
- Strict integer money validation, caps, serialized fund mutations, unique contribution references and payout records.
- Fixed voting rosters, applicant exclusion, exact integer threshold comparisons, and immutable charter rules.
- Append-only ledger and audit triggers; exact linked reversals rather than editable balances.
- Parameterized SQL, escaped client rendering, local static assets, restrictive content policy, no-store API responses.
- CSV formula escaping, synthetic-only demo fixtures, and consistent backup tooling.

## Known limitations and trade-offs

1. **Local identity only.** Email is an identifier, not a verified identity. There is no password reset, MFA, KYC, or account deletion/retention workflow. Use distinct fictional identities for demonstrations.
2. **Invitation possession grants an opportunity to join.** Tokens are single-use and expiring, but not bound to a recipient email. There is no invite-revocation screen. A final-member departure revokes unused invitations.
3. **Steward power is real.** Any steward can appoint another steward, revealing private records to that person. Members are notified and an audit event is kept. Stewards can record corrections but cannot override the vote or spend beyond reservations. Appointment/removal by member vote and an independent grievance process are deferred.
4. **No automatic expiration or real-time updates.** A member explicitly finalizes a completed vote. Members refresh to see other sessions’ work. There is no scheduler, email delivery, or push service.
5. **First-finalized allocation.** When multiple votes pass, available funds go to requests that acquire reservations first. There is no needs-based prioritization, batch allocation, partial grant, or cross-circle support mechanism.
6. **Individual votes are not cryptographically secret.** The API hides other members’ ballots, but aggregate tallies and small group interactions can reveal preferences. Database administrators can read all rows.
7. **Local database privacy.** Private fields are plaintext in SQLite. Host security, disk encryption, and access to backups are outside the app. Triggers can be removed by a database owner; audit records are not tamper-proof against that owner.
8. **Basic abuse controls.** Throttling is per email address; it is not a complete distributed anti-abuse system. Account creation and circle activity are not globally rate-limited. There is no external security monitoring. Full request bodies are read for the prototype’s size check; a reverse proxy would need hard upstream limits for internet exposure.
9. **Session behavior.** Sessions expire after 12 hours and are shared by tabs in a browser profile. The app does not offer a list of active sessions or remote session revocation beyond logout.
10. **Accounting scope.** The signed cash ledger is not a general-purpose accounting or custody system. Corrections require judgment; nobody verifies an actual bank settlement. No monetary yield or refund entitlement is implied.
11. **Prototype-scale queries.** Circle views load request and ledger history without server pagination. SQLite serializes writes. The design is appropriate for small test circles; no load-test or high-availability claim is made.
12. **No external financial rails.** Payment provider selection, custody, external reconciliation, disputes, failed settlements, regulatory classification, and operating governance must be resolved before any real-money pilot.

## Testing boundary

Automated tests verify important failure cases; they cannot establish that people will perceive decisions as fair, continue contributing, or experience better financial security. Pilot research should measure these outcomes separately from software correctness. See the verification report for the exact technical evidence and remaining platform/browser coverage.
