# Continue Commonspring in Codex

This repository contains a working v0.1 foundation. Keep the completed implementation and its rules unless a concrete finding justifies a change.

## Start with evidence

1. Read `README.md`, `docs/SPECIFICATION.md`, `docs/ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`, and `VERIFICATION.md`.
2. Inspect the existing files, tests, dependency pins, schema, and sample data before editing.
3. Create a local Git checkpoint if desired. No remote push or deployment is authorized by this handoff.
4. Install the documented dependencies in an isolated environment and run the full test suite.
5. Start a fresh synthetic demo and exercise the UI. Inspect mobile layouts and keyboard navigation.
6. Reproduce any defect before fixing it. Preserve existing behavior covered by the specification, or explicitly document an intentional rule change.

## Suggested next priorities

- Evaluate the interface with an actual community organizer; observe misunderstandings about contributions, reserve goals, and discretionary assistance.
- Improve browser and accessibility coverage on the user’s target desktop/mobile browsers.
- Add explicit migration fixtures for future schema versions before changing the schema.
- Consider stewardship appointment/removal by vote, charter amendments, and allocation of scarce funds only after agreeing the governance model.
- Add pagination and broader operational tests if the pilot outgrows small local circles.
- Keep payments, lending, and blockchain settlement separate from v0.1 until their exact purpose and operating requirements are settled.

## Copyable starting prompt

```text
Audit and improve this existing Commonspring v0.1 project.

First inspect all existing files and completed work. Read README.md,
docs/SPECIFICATION.md, docs/ARCHITECTURE.md, IMPLEMENTATION_STATUS.md,
docs/SECURITY_AND_LIMITATIONS.md, and VERIFICATION.md. Reuse the working
implementation rather than restarting from scratch.

Reproduce the documented setup and run the existing tests. Exercise the browser
workflow with the synthetic demo accounts, including mobile layout and keyboard
access. Identify concrete defects or missing acceptance coverage, rank them,
and fix the important findings with focused regression tests.

Preserve the simulated-money boundary, private-circle authorization, immutable
voting rules, fixed voter rosters, integer IDR accounting, atomic reservations,
retry-safe contributions/payouts, and append-only correction history. Do not
introduce real payments, AI eligibility decisions, lending, investment, or
blockchain settlement without a separate product decision.

Update the implementation status and verification report to reflect exactly
what was tested, what changed, and what remains uncertain. Do not push to
GitHub or publish the application. Leave a runnable project and a clean ZIP.
```

## Product decisions still needing validation

The prototype intentionally makes explicit choices: non-refundable shared contributions, discretionary grants, a fixed reserve goal, equal member votes, abstentions counting toward quorum, first-finalized reservations, and private clarification handled by stewards. These are testable design hypotheses, not universally optimal mutual-aid rules.
