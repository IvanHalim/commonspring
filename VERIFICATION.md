# Verification · Commonspring 0.5.0

Developer verification on 17 December 2026 on Apple Silicon macOS 13.4, CPython 3.15.2, SQLite 3.54.1, Playwright 1.62.0 and Chromium 158.0.8127.110. Local disposable databases, synthetic accounts and evidence only. No production system, real customer, independent security assessor or external sandbox participated.

## Automated checks

The integrated backend suite passed **190 tests** in 74.724 seconds. The development TestClient emits a Starlette warning about the future httpx migration. Browser dependencies are optional and installed separately from the runtime. Python compilation, module imports, JavaScript syntax checks, pip dependency checks and Git whitespace checks passed.

| Evidence | Verified outcomes |
| --- | --- |
| `test_terms`, `test_support_v4`, `test_collective` | Fresh offers, late admission, frozen rosters and funding, approval, rejection, abstentions and no quorum, concurrent exemptions, minimum shortfall, timed cancellation, original-owner release and exits. |
| `test_money`, `test_finance_v5` | Canonical ten-member payment and exemption, wallet conservation, cross-circle races, exact IDR and reserve protection, stale approvals, missing capabilities, sponsor fees, failed source, unknown source acknowledgement, provider return and uncertain expiry. |
| `test_migration` | Populated historical data, active and pending blockers, zero new authority from old evidence, rollback and retry of 004 and 005, foreign keys, updated demo, copy quarantine and overwrite checks. |
| `test_recovery_v5`, `test_operations_v5` | Primary loss with source or payout acknowledgements missing, verified reconstruction, operator resumption, incomplete history refusal, key rotation, protected rehearsal app, independent MFA recovery and reviewer revocation. |
| Existing account, service, API, case, governance, payment and reconciliation suites | Original charter, authorization, CSRF, evidence restrictions, challenge and appeal, forged callbacks, duplicate evidence, delayed fees, corrections and translated ownership boundaries. |
| Cost and scenario tests | Source, custody, notice and recovery rates affect work and cost. The historical tariff-only scenario isolates collection prices. A corrected exact tax ceiling removes one rupiah of floating-point overstatement. Fifteen comparisons conserve every member's money. |

The initial integrated run exposed a legacy test that assumed no member account charge. The old tariff calculation is now exercised with zero per-member fees, alongside a case with explicit account charges. The no-quorum suite also checks three yes and six missing separately from two explicit abstentions.

## Browser coverage

- `browser_smoke.py` passed the original eleven workflow groups, including founding-fund, security, membership and dispute paths.
- `browser_finance.py` passed the isolated payment and operator workflow at 375 px, including destination privacy and versioning, independent signatures, operator authorization, emergency pause, another matched run and independent resumption.
- `browser_terms.py` passed twelve groups including six authenticated demo members, consent, free top-up and explicit commitment, concurrent requests, ordinary and no-quorum decisions, personal opt-outs during and after voting, partial and voluntary funding, blocked minimum, stale MFA and retry, bank and wallet settlement, real worker reminders and test receipts, dispute and former-member access, expiry, keyboard use and the 15 comparisons. Separate synthetic runs cover a pinned ten-person shared pilot, over-limit refusal, reviewed exit and two-custodian recovery. Widths include 320 and 1370 px. The test fixture advances a server clock. The application has no clock override route.

This is functional coverage. Formal accessibility, real participant usability, end-to-end deployment and real financial transport remain unverified.

## Reproduce

```sh
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q commonspring scripts tests run.py bootstrap.py
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python scripts/sandbox_check.py --exercise
.venv/bin/python scripts/scenarios.py --seed 42
.venv/bin/python scripts/cost_model.py
.venv/bin/python scripts/benchmark.py
.venv/bin/python scripts/benchmark_terms.py
git diff --check
```

Use `requirements-browser.txt` and installed Chromium for these additional checks. The optional JSON file used locally specifies `executablePath` and an `args` array with `--disable-background-networking`. It is outside the ZIP. Use the Playwright-bundled Node binary or another compatible Node to run `node --check` on each file in `commonspring/static/*.js`.

```sh
.venv/bin/python tests/browser_smoke.py --browser-config /path/to/chrome.json
.venv/bin/python tests/browser_finance.py --browser-config /path/to/chrome.json
.venv/bin/python tests/browser_terms.py --browser-config /path/to/chrome.json
.venv/bin/python scripts/package_release.py
.venv/bin/python scripts/verify_release.py
```

The release check compares 134 source and manifest files byte for byte, checks 19 pinned wheels and all CRCs, extracts to a temporary directory, installs offline, checks the health response, authenticates a demo member, checks the original fund and both simulators, inspects registered operations and opens a fresh policy-5 draft. It reruns the backend tests from the extraction, checks database integrity and quarantine, confirms session removal and refuses backup overwrite.

[Measured performance](docs/PERFORMANCE.md) · [Recovery evidence](docs/RECOVERY.md) · [Sandbox boundary](docs/PROVIDER.md) · [Readiness](docs/READINESS.md)
