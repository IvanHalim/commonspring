# Commonspring v0.4

Commonspring is a local mutual-aid application for private circles. Each circle can agree to shared mutual aid, individually owned balances with voluntary support, or a hybrid split. Members can opt into earned, absolute vetoes over shared grants. Legacy contributions keep their shared ownership. The release runs with simulated money and can connect a separately configured database to Xendit test mode. All examples use fictional people and funds.

## Start the offline demo

Extract `Commonspring_v0.4.zip` and open a terminal inside `Commonspring_v0.4`. On an Apple Silicon Mac with CPython 3.15, the ZIP includes 19 hash-pinned runtime and backend-test wheels. Start from a fresh installation entirely offline.

```sh
python3.15 bootstrap.py --offline --demo --database data/demo-v04.sqlite3
```

On other systems use Python 3.11 or later with dependencies available for that Python and platform. A connected installation can use `python3 bootstrap.py --demo --database data/demo-v04.sqlite3`. To prepare an offline installation for another platform, run the first command on a connected machine of the same Python version, OS and CPU. Copy its wheel directory and the ZIP to the offline computer, then run the second command there.

```sh
python3 -m pip wheel -r requirements-dev.txt --wheel-dir /path/to/wheels
python3 bootstrap.py --offline --wheelhouse /path/to/wheels --demo --database data/demo-v04.sqlite3
```

On Windows use the corresponding `py bootstrap.py` command and local wheel directory. Open **http://127.0.0.1:8000**. The demo sign-in screen lists the synthetic accounts. An enrolled demo steward uses the ordinary sign-in fields with their authenticator. Choose a fresh file for a new demo. A populated historical circle should first be opened as a separate backup copy in simulation mode. [Migration guide](docs/MIGRATIONS.md)

## Try a circle agreement

Choose **Agreements** after signing in as Maya. The fresh demo includes a clearly marked fictional completed year. All six accounts have an unused veto. No existing database receives these synthetic awards. Try **Compare scenarios** for a quick, seeded illustration.

1. Draft a hybrid period with 80% personal as an example. Enable vetoes. Before finalizing, sign in as Arif and voluntarily commit his earned veto. For sensitive actions enroll a test authenticator under **Account security** and keep its recovery codes private.
2. Finalize as a steward. All six accounts must accept the same version before activation. Use separate browser profiles or sign out between accounts. An authenticator-enrolled demo account needs the ordinary login form.
3. Use the period's deposit and request forms. Record a synthetic explanation and evidence, source amounts, a minimum and deadline. A different steward verifies. Members can pledge, vote and, for an eligible no voter, exercise the committed veto.
4. The applicant finalizes the available support. Two eligible stewards review the payment. A vetoed grant stays blocked. A separately authorized partial payout can still proceed. **Cases** remains available without a veto.

**The original shared fund is separate.** Its deposit form still creates a non-refundable shared gift. New periods start empty. For examples and exact defaults see [templates](docs/TERMS.md), [ownership](docs/MONEY.md), [decisions](docs/PRODUCT_DECISIONS_V0_4.md) and the [member guide](docs/USER_GUIDE.md).

No real money, identity or hardship records. The Xendit test integration has no verified custody approval. The current fee configuration blocks new-period payouts on that adapter. The disconnected fixture exercises the zero-fee payout path. [Readiness](docs/READINESS.md)

## Other application sections

- **Overview, Requests and Ledger** show available cash, protected reserve, outstanding reservations and recorded movements. The simulator remains available offline.
- **Governance** holds member ballots, change notices, monthly opt-ins, private adjustments and the 90-day request history.
- **Account security** enrolls an authenticator, lists sessions and shows the member’s private UTC contribution months.
- **Our circle, Feed and Cases** retain existing agreements, community coordination and confidential appeals. The escalation record is local and records whether the filer consents to sharing.
- **Test payments** appears in a separately initialized provider environment. The operator reconciliation view requires an explicitly assigned operator and fresh MFA. [User guide](docs/USER_GUIDE.md) · [Operator and sandbox setup](docs/OPERATIONS.md)

## Verify and reproduce

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python scripts/benchmark.py
.venv/bin/python scripts/benchmark_terms.py
.venv/bin/python scripts/scenarios.py --seed 42
python3 scripts/cost_model.py
python3 scripts/package_release.py
python3 scripts/verify_release.py
```

[Scenario results](docs/SCENARIOS.md) · [Performance comparison](docs/PERFORMANCE.md) · [Handoff](CODEX_HANDOFF.md)

The packager can reuse the verified wheel set from the delivered ZIP or take `--wheelhouse` pointing at files matching `offline/wheel_manifest.json`. On the packaged Mac target the verifier installs exclusively from the archive. Other platforms can supply their prepared wheel directory through `PIP_FIND_LINKS`.

The browser suites additionally need `requirements-browser.txt` and a compatible installed Chromium. All three accept `--browser-config` with a JSON `executablePath`. Run `tests/browser_smoke.py`, `tests/browser_finance.py` and `tests/browser_terms.py` with the project interpreter.

[Readiness and external dependencies](docs/READINESS.md) · [Verification](VERIFICATION.md) · [Custody decision](docs/CUSTODY.md) · [Provider capabilities](docs/PROVIDER.md) · [Costs and measured limits](docs/COST_AND_SCALING.md) · [Security assessment](docs/ASVS.md)
