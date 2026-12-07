# Verification — Commonspring v0.1

Verified on 7 December 2026. These are observed checks on this deliverable, not a claim of production readiness.

## Environment

- Python 3.12.16 on Linux; SQLite 3.53.1.
- FastAPI 0.141.1, Starlette 1.6.0, Uvicorn 0.52.1, Pydantic 2.13.4.
- Runtime and development dependencies installed successfully into a new isolated virtual environment from the pinned requirement files.
- `pip check`: **No broken requirements found.**
- Browser: Playwright 1.62.0 with Chromium 158.0.8127.0.

## Automated backend checks — 58 passed

Command:

```sh
python -m unittest discover -s tests -t . -v
```

The final source run completed all 58 tests successfully in 12.589 seconds. Coverage includes:

- Integer money validation, contribution retry identity, duplicate and concurrent payouts, simultaneous approvals competing for funds, reservation release, linked corrections, and ledger reconciliation.
- Applicant exclusion, changed ballots, quorum and deadlines, exact approval thresholds, abstentions, frozen rosters, late membership, departure/rejoin, last-steward constraints, and reconsideration.
- Session expiry and revocation, CSRF, origin scheme/host validation, role and cross-circle access, registration, login throttling, private-field omission, private comments, CSV formula escaping, and invitation preview without URL tokens.
- Known simulator outcomes and 100 seeded generated scenarios checking conservation of money and nonnegative balances.

The tests run against temporary databases, including actual concurrent SQLite connections. They do not write to the user's application database.

## Browser checks — all five scenario groups passed

Command for a normal Playwright installation:

```sh
python tests/browser_smoke.py
```

The script launches its own disposable server and synthetic database, then verifies:

1. Demo login, a contribution changing the visible balance, a ledger entry, and CSV download.
2. Voting as two different members, finalization, reservation, a steward payout, and the resulting available balance.
3. New request submission, literal rendering of HTML-like text, private clarification/comments hidden from other members, and public discussion.
4. Simulator output with 12 exact monthly rows and navigation across all five mobile views without page-level horizontal overflow.
5. New account registration, creation of a new circle, invitation preview, explicit charter acceptance, and membership joining.

There were **no uncaught JavaScript exceptions or HTTP 5xx responses** in the successful browser run. Desktop screenshots at 1440 × 1080 and mobile-width screenshots at 390 × 844 were also inspected. The mobile check uses a desktop Chromium viewport, not an iPhone or Android device.

The environment's standard Playwright browser download was unavailable. Browser verification therefore used an installed Chromium executable through the script's `--browser-config` option. Browser web security was not disabled. This test setup does not add Node.js or npm as an application dependency.

Optional screenshot capture:

```sh
python tests/browser_smoke.py --screenshots test-results/screenshots
```

A custom browser configuration is a JSON file with `executablePath` and an optional `args` array. Ordinarily no custom configuration is needed after `python -m playwright install chromium`.

## Additional checks

- Python source compilation passed.
- JavaScript syntax check (`node --check commonspring/static/app.js`) passed; Node is only a verification tool here.
- The backup command produced a database with a passing SQLite integrity check, no foreign-key violations, five demo accounts, and the expected Rp4,400,000 ledger balance.
- Reusing an existing backup destination failed safely and preserved that file's bytes.

## Release archive checks

- ZIP integrity check passed; all 35 packaged files matched their source bytes.
- Extracted into a separate directory and ran `python bootstrap.py --demo`. It created a fresh virtual environment, installed the pinned dependencies, seeded five fictional members, and served both the interface and healthy API.
- Ran all 58 backend tests from the extracted copy using the isolated development environment: **58 passed in 11.333 seconds**.
- Relative documentation links resolved. Runtime databases, virtual environments, caches, and test screenshots are excluded from the archive.
- After these checks, only this verification report was updated to record their results; executable source remained unchanged.

## Limits of this evidence

- Windows, macOS, Safari, Firefox, physical mobile devices, screen readers, and a full keyboard/accessibility audit were not tested.
- There is no load test, independent security review, formal verification, or real-money settlement test.
- Starlette currently emits a deprecation warning for the pinned `httpx` TestClient adapter. The adapter passed all tests; moving to its newer adapter is future maintenance, not a hidden failed test.
- No external messaging, payment provider, blockchain, or identity service is implemented or implied to have been tested.
- Passing tests does not validate the product's social, financial, or governance assumptions. Those need user research with an actual community.
