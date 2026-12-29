# Verification · Commonspring 0.6.0

30 December 2026 · macOS 13.4 arm64 · CPython 3.15.2 · SQLite 3.54.1 · Playwright 1.62.0 · Chromium 158.0.8127.110

Developer checks used fictional accounts, disposable databases, the local simulation, a disconnected provider and a synthetic notification sink. The starting checkout matched `dfea18a0ccf579f6652a573d1e735c02d59412ea`. Historical v0.5 figures in earlier release notes are separate from these results.

## Results

| Check | Result and scope |
| --- | --- |
| Integrated backend | **273 passed in 139.337 seconds**. Includes service, API, migration, concurrency, operations, provider and recovery tests. |
| Original grant and pending upgrade | Passed. The five-person policy 5 test charged all five Rp80,000. The original v0.5 fixture preserved the paid grant, partially signed order and open vote across rollback, retry and second startup. Both pending actions completed under policy 5. |
| Paired exposure experiment | Passed. All eight results matched [the recorded JSON](docs/five_members.json). [Amounts, delays, reviews and residual risk](docs/SCENARIOS.md) are synthetic. |
| Provider capability rehearsal | Passed 41 offline checks with zero network calls. The capability report explicitly blocks the external trial. These checks overlap the backend suite. |
| Chromium | All four suites passed sequentially, including 7 policy 6 groups, 12 legacy agreement checks, finance and 11 smoke groups. Smoke reported no uncaught JavaScript or HTTP 5xx. After the last draft controls were added, policy 6 and legacy agreement journeys passed again with default fields. A service test covers the two stricter review settings. |
| Static and dependency checks | Python compilation, all static JavaScript syntax checks, pip consistency, local document links and Git whitespace checks passed. The 12-page Word specification was rendered and visually checked. |
| Offline extraction | The verifier checked all 160 source and manifest entries plus 19 locked wheel files, CRCs, exact source bytes and wheel hashes. A clean temporary directory bootstrapped offline, served the UI on loopback, authenticated a demo steward, reconciled the founding fund and created an explicit policy 6 draft. It reproduced all eight results and ran the backend suite inside the new environment. Backup integrity, quarantine, stripped sessions and overwrite refusal passed. |

## Commands run

From the project root with a prepared local environment, including development requirements for the tests and browser requirements for Playwright.

```sh
.venv/bin/python -m unittest tests.test_five_legacy -q
.venv/bin/python -m unittest tests.test_fair_v6 tests.test_provider_v6 tests.test_participation_v6 tests.test_independent_v6 -q
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python scripts/sandbox_check.py --exercise
.venv/bin/python scripts/five_members.py > /private/tmp/five_members_check.json
cmp /private/tmp/five_members_check.json docs/five_members.json
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q commonspring tests scripts run.py bootstrap.py
for f in commonspring/static/*.js; do
  .venv/lib/python3.15/site-packages/playwright/driver/node --check "$f" || exit 1
done
git diff --check
.venv/bin/python scripts/package_release.py
.venv/bin/python scripts/verify_release.py
```

The release verification command creates and removes its own extraction, never an in-place upgrade. The ZIP includes locked wheel distributions for the platform above. A different platform needs its own compatible wheelhouse. Browser binaries and profiles are external. The local browser config used for these runs contained only the following launch settings.

```json
{"executablePath":"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","args":["--disable-background-networking"]}
```

```sh
.venv/bin/python tests/browser_fair.py --browser-config /private/tmp/cs6-chrome.json
.venv/bin/python tests/browser_finance.py --browser-config /private/tmp/cs6-chrome.json
.venv/bin/python tests/browser_terms.py --browser-config /private/tmp/cs6-chrome.json
.venv/bin/python tests/browser_smoke.py --browser-config /private/tmp/cs6-chrome.json
```

The new journeys exercise informed acceptance, unequal balances, an independently reviewed funding pause, requester exemption, gaps, minimums, gifts and expiry. They cover exact confirmation, separated approvers, missed obligations, private decisions, appeal and explicit recovery. They also cover emergency decline, hardship departure, limited fallback settlement and a possible coalition with lost provider response, recipient departure, restricted complaint evidence and one settlement. Checks included desktop and narrow phone layouts.

## Failures investigated and limits

- An early schema 3 regression referenced a later table. The compatibility guard and migration suite now pass. A finance browser run read a prior comparison while its controls refreshed. The action now reports completion after the refresh. Subsequent standalone and sequential runs passed.
- Review exposed a tentative gift left behind after restriction, a conflict declared during source preparation and a pending receipt that hid a later missed obligation. Focused regression tests now check release of both tentative sources, revalidation before the parent claim and independent treatment of later obligations.
- Starlette emits its existing TestClient/httpx deprecation warning. The read-only pip cache warning affects caching. The pinned requirements were unchanged.
- No known failing final check. No alternate browser engine, non-arm64 platform, updated throughput or cost benchmark, independent audit, live sandbox, real message, real transfer, production deployment, Git push or remote PR was attempted. The disconnected exercise cannot establish actual delivery, outside reviewer independence, identity, custody, compliance or partner capability. See [open gates](docs/READINESS.md).

[Acceptance matrix](docs/ACCEPTANCE_V0_6.md) · [Report](IMPLEMENTATION_REPORT.md) · [Handoff](CODEX_HANDOFF.md)
