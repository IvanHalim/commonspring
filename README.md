# Commonspring v0.3

Commonspring is a local mutual-aid application for private circles. Contributions enter a shared pool. Members vote on discretionary, non-repayable grants. The release runs with simulated money and can connect a separately configured database to Xendit test mode. All examples use fictional people and funds.

## Start the offline demo

Extract `Commonspring_v0.3.zip` and open a terminal inside `Commonspring_v0.3`. On an Apple Silicon Mac with CPython 3.15, the ZIP includes 19 hash-pinned runtime and backend-test wheels. Start from a fresh installation entirely offline.

```sh
python3.15 bootstrap.py --offline --demo --database data/demo-v03.sqlite3
```

On other systems use Python 3.11 or later with dependencies available for that Python and platform. A connected installation can use `python3 bootstrap.py --demo --database data/demo-v03.sqlite3`. To prepare an offline installation for another platform, run the first command on a connected machine of the same Python version, OS and CPU. Copy its wheel directory and the ZIP to the offline computer, then run the second command there.

```sh
python3 -m pip wheel -r requirements-dev.txt --wheel-dir /path/to/wheels
python3 bootstrap.py --offline --wheelhouse /path/to/wheels --demo --database data/demo-v03.sqlite3
```

On Windows use the corresponding `py bootstrap.py` command and local wheel directory. Open **http://127.0.0.1:8000**. The demo sign-in screen lists the synthetic accounts. An enrolled demo steward uses the ordinary sign-in fields with their authenticator. Choose a fresh file for a new demo. A populated historical circle should first be opened as a separate backup copy in simulation mode. [Migration guide](docs/MIGRATIONS.md)

## Use the application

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
python3 scripts/cost_model.py
python3 scripts/package_release.py
python3 scripts/verify_release.py
```

The packager can reuse the verified wheel set from the delivered ZIP or take `--wheelhouse` pointing at files matching `offline/wheel_manifest.json`. On the packaged Mac target the verifier installs exclusively from the archive. Other platforms can supply their prepared wheel directory through `PIP_FIND_LINKS`.

The browser suites additionally need `requirements-browser.txt` and a compatible installed Chromium. Both accept `--browser-config` with a JSON `executablePath`. Run `tests/browser_smoke.py` and `tests/browser_finance.py` with the project interpreter.

[Readiness and external dependencies](docs/READINESS.md) · [Verification](VERIFICATION.md) · [Custody decision](docs/CUSTODY.md) · [Provider capabilities](docs/PROVIDER.md) · [Costs and measured limits](docs/COST_AND_SCALING.md) · [Security assessment](docs/ASVS.md)
