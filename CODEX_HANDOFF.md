# Commonspring v0.6 handoff

Start with [README](README.md), [results](VERIFICATION.md), [decisions](docs/DECISIONS_V0_6.md) and [acceptance checks](docs/ACCEPTANCE_V0_6.md). This is local simulation work on top of `dfea18a0ccf579f6652a573d1e735c02d59412ea`. Preserve the old releases. Use disposable synthetic databases and keep every original provider reference. Do not run older writers against schema 6.

## Code paths to follow

1. Read [terms](commonspring/terms.py) and [participation](commonspring/participation.py) together. Explicit acceptance binds the schedule and prospective owner budget. Use the same injected clock for dues, corrections and cutoff. Caller transactions serialize processing and notices.
2. [Support](commonspring/support.py) opens the application, records evidence and freezes separate voting and funding records. [Fair funding](commonspring/fair.py) reads the exact same grant allocations for owner exposure and beneficiary use. Never maintain a second cash balance for a limit.
3. [Independent review](commonspring/independent.py) and [cases](commonspring/cases.py) govern external assignments, evidence, conflicts, decisions and appeals. Keep first blocked timestamps through challenges. Preserve private history even after corrective action.
4. [Money](commonspring/money.py) binds an offer to sources and destination, freezes an order and revalidates signatures. [Batches](commonspring/batches.py) checks again after preparing source holds. Before parent dispatch, verify external releases. After the marker use original-reference readback only. A local timeout proves nothing about the transfer.
5. [Worker](commonspring/worker.py) catches up deadlines and synthetic notifications. [Operations](docs/OPERATIONS.md) describes staffing and [recovery](docs/RECOVERY.md) describes quarantine. Keep personal settlement separate from aid ceilings.
6. The main new browser code is [fair.js](commonspring/static/fair.js) with [agreement controls](commonspring/static/terms.js). Check the direct API as well as [role journeys](tests/browser_fair.py). Review both desktop and narrow screens.

## Reproduction and remaining boundaries

Run `.venv/bin/python scripts/five_members.py` in an environment with the test dependencies. Only this standalone fixture substitutes a nonbinding recipient limit for the control. Rebuild with `scripts/package_release.py` after any source change and run `scripts/verify_release.py` on the new archive. The explicit packaging manifest excludes local databases, browser profiles, caches and the virtual environment. A source-only checkout needs matching locked wheels from the offline bundle, the earlier release or an explicit wheelhouse.

Before extending scope, profile long monthly histories under realistic writer contention. Rehearse permanent staff replacement and real recovery procedures separately. Validate privacy, identity, access, provider source control, evidence retention, dormant funds and legal authority with the responsible parties. See [readiness](docs/READINESS.md). No remote publication or real operation was performed.
