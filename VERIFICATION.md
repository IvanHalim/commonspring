# Commonspring v0.3 verification · 11 December 2026

## Environment and scope

Apple arm64 macOS 13.4, eight reported logical CPUs, Python 3.15.2, SQLite 3.54.1, FastAPI 0.141.1, cryptography 51.0.1, Playwright 1.62.0 and Chromium 158.0.8127.108. All test databases, accounts, recipients and bank details were synthetic and disposable. The working circle database was not opened. No live or credentialed provider payment was attempted.

Before modification the existing v0.2 checkout passed 89 backend tests and eleven Chromium scenarios. The six-account seed had Rp5,000,000 in contributions, Rp600,000 paid, Rp950,000 reserved, Rp1,000,000 protected and Rp2,450,000 available. A directly executed simulator run produced 12 monthly rows.

## Acceptance matrix

| Brief item | Executed evidence | Outcome and scope |
| --- | --- | --- |
| 1. Upgrade and history | `test_migration`, `PopulatedV2` | Original v1/v2 records, ballot weights, case evidence, reservations and acceptances preserved. Repeated initialization and interrupted migration covered. |
| 2. Isolated environments | `test_forged_mismatched_delayed_unknown_and_isolation`, `test_test_only_wire_contract` | Wrong mode/account refused; manual contributions cannot enter a provider file. |
| 3. Contributions and payouts | `test_exactly_once_concurrent_send_confirm_and_fee`, authority suite, finance browser | Settled test money, eligible signers, applicant exclusion, exact fee and one payout. |
| 4. Replay and concurrency | Payment concurrency/receipt tests and benchmark | Stable references, duplicate receipts and overlapping workers produce one effect. |
| 5. Acceptance with lost response | `test_timeout_holds_and_recovery_get_only` | No second send. Reservations survive applicant departure. |
| 6. Wrong evidence and destination | Invalid callbacks, mismatched business/IDR/principal/account and changed destination/role tests | Reject or quarantine while retaining original cash and approval boundaries. |
| 7. Timing, fees and reversals | Delayed/expired invoice, payout failure and incoming return, partial/full refund, daily fee allocation tests | Principal, net, unbilled fee holds, allocated fees, retained fees and positive remainder checked. Returns/refunds include fault-injected shapes. |
| 8. Independent-source comparison | Missing/extra row, provider cash delta, pagination checkpoint and repeated-run tests | Unknown transfers persist as findings; incomplete pages cannot mark a clean run. A separate reviewer resolves with evidence. |
| 9. Account protection | `test_account_governance_v3`, MFA browser paths | Enrollment, replay, rate limits, codes, password rotation, session revocation and five-minute step-up exercised. |
| 10. Governance | Frozen replacement, notice/quorum, prospective terms, historical ballot tests | Conflicted voters excluded. Legacy HTTP appointment cannot grant a role. Rule changes retain earlier snapshots. |
| 11. Cases and escalation | Case/API suites, private fallback and former-member browser paths | Recusal and party-scoped fields enforced; routing preferences retained without external contact. |
| 12. Monthly credits | UTC boundary, delayed paid event, split circles, three amount examples, partial/full refunds, private hardship tests | One global monthly credit in its financial namespace. Amount due tracked independently. |
| 13. Voting and privacy | Vote, case and governance suites, source membership and credit isolation tests | No weight or authority derived from payment size, a negative vote, score or case filing. |
| 14. Protected restore | `test_restore_older_queued_payout_cannot_resend` and benchmark drill | Wrong key rejected. Snapshots taken before the local proposal and after queuing both recover the original executed payout. Roles and audit history survive. Resumption needs reconciliation and review. |
| 15. Browser flows | `browser_smoke.py`, `browser_finance.py` | Tested member, steward, independent case reviewer and operator flows, narrow layouts, keyboard access, private data and access-denied state. |
| 16. Release installation | `scripts/verify_release.py` | Disposable extract checks allowlist, CRCs, file bytes, fresh environment, startup, authentication, fund, simulator and tests. See release execution below. |
| 17. Economics | `test_cost_minimum_tax_distribution_and_growth` and cost scenarios | First-month/minimum billing, no billable activity, small contributions, labor and marginal projections checked. |
| 18. Scaling | `scripts/benchmark.py` at 100, 1,000 and 10,000 active members | Zero unexpected errors in three short, eight-thread local bursts. Resource use and writer conflicts reported. |
| 19. Routine operations and overload | Worker/tick, fee-allocation, stale/overload tests, measured manual inventory | Incoming effects continue, outgoing commands pause, durable receipts drain and mandatory approvals remain. |

## Commands and evidence

- `.venv/bin/python -m unittest discover -s tests -t . -q` passed **110 tests** in 28.191 seconds on the working tree. Tests exercise both known historical schemas and disconnected provider evidence.
- `.venv/bin/python tests/browser_smoke.py --browser-config /path/to/chrome.json` exercises eleven simulation workflows; `.venv/bin/python tests/browser_finance.py --browser-config /path/to/chrome.json` exercises the separate fixture finance workflow. Browser launch uses temporary loopback servers.
- `.venv/bin/python scripts/benchmark.py` produced the retained raw timing report. At 1,000 active people the dashboard p95 was 16.258 ms in the recorded burst. At 10,000 people the encrypted restore took 0.56 seconds. Each run verified cash, held funds, one payout, circle isolation and recovery. [Raw results](docs/benchmark_results.json) · [Cost and scaling report](docs/COST_AND_SCALING.md)
- `python3 scripts/cost_model.py` produced the low/base/high monthly estimates. `.venv/bin/python -m pip check` found no broken runtime requirements. The FastAPI TestClient reports a deprecation notice for its httpx transport. The test client is development-only.
- `python3 scripts/package_release.py` assembles 88 allowlisted source/manifest files and 19 locked CPython 3.15 Apple Silicon installer wheels. The browser runtime is a separate development dependency. The manifest lists each wheel SHA-256. The locally built native pydantic_core comes from its pinned source release with user-home paths remapped.

## Release execution

On the Apple Silicon test machine, `python3 scripts/verify_release.py` verified all 107 archive entries, including the hashes of the bundled wheels. A clean extraction installed offline in a new virtual environment, started on loopback, authenticated a synthetic member and served the original fund and simulator. All 110 backend tests passed from the extraction. The backup passed its integrity check and the tool refused to overwrite it.

## External checks

Actual Xendit sandbox requests, acceptance, settlement, fees, statement semantics, callbacks, reversal/return support and dashboard enforcement remain unexecuted. No private key, binding or approved callback endpoint was supplied. Security evidence is local developer assessment. Independent assessment, custody/legal confirmation, operational dispute routing and staffing remain outstanding. [Readiness register](docs/READINESS.md) · [ASVS matrix](docs/ASVS.md)
