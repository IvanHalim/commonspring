# Verification and acceptance matrix · Commonspring 0.4.0

**Local developer verification, 14 December 2026.** Apple arm64 macOS 13.4, eight reported logical CPUs, CPython 3.15.2, SQLite 3.54.1, FastAPI 0.141.1, cryptography 51.0.1, Playwright 1.62.0 and Chromium 158.0.8127.109. All tests used fresh local synthetic databases. No working database, live provider or real evidence was used.

The unmodified v0.3 baseline passed 110 tests in 28.325 s. A disposable TestClient demo authenticated Maya, returned Rp4,400,000 cash, Rp950,000 held, Rp1,000,000 protected and Rp2,450,000 available. Its simulator produced 12 months.

## Acceptance matrix

| Requirement | Executed local evidence | Result |
| --- | --- | --- |
| Preserve existing rights and data | `test_migration`, `PopulatedV2` | Original postings, signatures, private cases and votes retained, interrupted 004 rollback and retry. No inferred acceptance, token or ownership. |
| All three arrangements | `test_money`, `test_support_v4` | Distinct spending authority, source-preserving hybrid rounding, self-only privacy, Rp1m/Rp300k/Rp200k example and gifts exceeding savings. |
| Confirmed cash and reservations | Money and original payments suites | Competing withdrawals, pledges, grants and dispatch cancellation serialize. Forgery, duplicates, fees, delayed evidence, stale destination and credential rotation covered. |
| Canonical 1 · first year | `test_terms` | Calendar anniversary, approved adjustment, actual participation, price independence and late confirmation. No retroactive commitment. |
| Canonical 2–3 · exclusivity and choice | `test_terms` | Two proposed circles racing for one token, release, explicit decline, stale acceptance, cancellation, expiry and competing activation. |
| Canonical 4–5 · count and actual veto | `test_nine_one_absolute_veto_idempotent_cannot_clone_or_override` | 9 yes to 1 no, 3 committed to 2 unspent. Shared reservation released, vetoed case final, next month allowed. |
| Canonical 6 · partial support | `test_hybrid_preserves_exact_gift_after_veto_and_releases_if_minimum_lost`, browser | Own funds and gift settled without the vetoed grant. Insufficient independent sources released. |
| Canonical 7 · replay | Term, support and finance restore tests | Overlap, at-capacity evaluation, retry, concurrent use and earlier snapshots cannot duplicate an award or send. |
| Frequency and evidence | Support API and clock tests | Rolling cap at the exact boundary, private withdrawal exemption, same need links, review of urgent exception, encrypted evidence access, rejected versus no quorum, cooldown removal. |
| Cases and appeals | `test_cases`, linked support tests | Independent recusal, assignment failure and overdue state, appeal, case-scoped hold and procedural correction. Ordinary disagreement cannot invalidate a veto. |
| Account security | Account and HTTP suites, browser | TOTP enrollment and step-up, session revocation between proof and mutation, expired proof leaves pledge unposted. |
| Operations | Provider fixture, restore, cost, scenario and benchmark suites | Matching and mismatched cash, delayed or uncertain settlement, source-aware return, zero-fee restriction, retained old-state quarantine and workload estimates. |
| Client and handoff | Browser suites and release verifier | Desktop and narrow screens, legacy controls, private support workflow, archive validation, clean setup and offline startup. |

## Commands and observed scope

Run from the project root using a disposable environment. The browser configuration used the installed Chrome executable at `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` with the argument `--disable-background-networking`. That local JSON is outside the ZIP.

```sh
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python -m unittest tests.test_money tests.test_terms tests.test_support_v4 -q
.venv/bin/python -m pip check
.venv/bin/python tests/browser_smoke.py --browser-config /tmp/commonspring-v04-chrome.json
.venv/bin/python tests/browser_finance.py --browser-config /tmp/commonspring-v04-chrome.json
.venv/bin/python tests/browser_terms.py --browser-config /tmp/commonspring-v04-chrome.json
.venv/bin/python scripts/benchmark.py
.venv/bin/python scripts/benchmark_terms.py
.venv/bin/python scripts/scenarios.py --seed 42
.venv/bin/python scripts/cost_model.py
.venv/bin/python scripts/package_release.py
.venv/bin/python scripts/verify_release.py
git diff --check
```

- The initial integrated suite passed 159 tests in 48.597 seconds. After adding the backup regression, the full working suite passed **160 tests** in 48.307 seconds. A separate targeted pass ran 44 agreement, ownership and support tests in 14.883 seconds. The pinned environment passed pip checks. FastAPI TestClient emits a development-only httpx deprecation warning.
- Chromium passed the eleven existing simulation workflows, the isolated finance fixture and six new workflow groups. The new run exercised all six accounts, commitment and unanimous acceptance, a Rp1,000,001 split, private evidence, step-up expiry and retry, a 4–1 vote, a real veto, a Rp300,000 partial payout, a blocked private dispute, former-member settlement and 15 comparisons. Tested 320 and 1370 px widths. No formal accessibility audit or user study was performed.
- [Local performance](docs/PERFORMANCE.md) covers 100, 1,000 and 10,000 seeded users. [Cost projections](docs/COST_AND_SCALING.md) and [seeded scenarios](docs/SCENARIOS.md) describe explicit assumptions. At 1,000 people the measured pledge p95 was 68.145 ms. The illustrative monthly subtotal is Rp19,780,271. It is not a provider quote. The projected 24-month base footprint exceeds the 128 MiB protected snapshot limit.
- Release verification checks the exact 111-file source allowlist, 19 hash-pinned installer wheels, CRCs and byte equality. It extracts into a fresh directory, installs offline, starts a loopback demo, checks the legacy fund, earned synthetic veto, 15 comparisons and 12 original months, reruns the backend tests and exercises backup integrity and overwrite refusal. Only Apple Silicon macOS with CPython 3.15 has a bundled wheel set.

### Backup regression found during extraction

The first extracted run passed startup and its 159 backend tests, then failed the verifier's foreign-key check on the simulation backup. The plaintext copy utility had removed sessions with foreign-key enforcement disabled. That left orphaned session proofs. The fix enables cascading deletion on the copy, checks references before returning success and verifies that the original remains signed in. All seven migration and copy checks passed with the additional regression. A separate authenticated demo copy retained six acceptances, zero session proofs and zero orphaned rows. The verifier now checks the quarantine marker and both session tables explicitly.

## Scope and gaps

**Provider sandbox** was not contacted. No test credentials or approved callback were provided for this task. The disconnected fixture is the source of all new provider execution results. The Xendit test configuration's delayed fee allowance prevents period payouts under the accepted zero-fee policy. No sandbox receipt, return, fee, availability, business entitlement or callback is claimed verified.

**Live readiness** remains blocked. Public documentation was reviewed for the [custody questions](docs/CUSTODY.md) and [provider limits](docs/PROVIDER.md). No independent assessment, outside complaint arrangement, legal clearance, staffing coverage, live pilot or external load test occurred. This report records automated local checks and source review. A restored snapshot lacks later governance evidence. Period operations stay paused without an authoritative history.
