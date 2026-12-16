# Commonspring v0.5

Commonspring is a local mutual-aid application for private circles. Members keep individually attributed balances. In a shared agreement they commit money to eligible collective decisions for a fixed term. A hybrid agreement commits part of each agreement deposit. Personal agreements allow only voluntary spending. Wallet top-ups stay free in every model.

**Use synthetic participants, evidence and money only.** No live pilot or external custody arrangement is approved. [Implementation report](IMPLEMENTATION_REPORT.md) · [Readiness register](docs/READINESS.md) · [Migration guide](docs/MIGRATIONS.md)

## Start a new demo

Extract `Commonspring_v0.5.zip`, enter the extracted folder and use an empty database path. The archive includes 19 hash-checked runtime and backend-test wheels for CPython 3.15 on Apple Silicon macOS.

```sh
cd Commonspring_v0.5
python3.15 bootstrap.py --offline --demo --database data/demo-v05.sqlite3
```

Open **http://127.0.0.1:8000**. Use the fictional demo accounts or a new private circle. The demo has six people, three stewards and examples in the separate founding donation fund. It has no pre-accepted financial period. Use only synthetic test statements. For deadline reminders and delivery receipts, run the worker in another terminal in the same folder.

```sh
.venv/bin/python scripts/worker.py --database data/demo-v05.sqlite3
```

On other systems use an appropriate Python 3.11+ environment with matching dependencies. For a connected setup, use `python3 bootstrap.py --demo --database data/demo-v05.sqlite3`. To prepare offline installation, run `python3 -m pip wheel -r requirements-dev.txt --wheel-dir /path/to/wheels` on a matching connected system. Copy those files to the other machine and add `--wheelhouse /path/to/wheels` to its offline command. On Windows use the matching Python launcher and `.venv\Scripts\python.exe`. Only the packaged Apple Silicon target was verified offline here.

## Try the agreement workflow

1. Sign in as Maya. Open **Agreements** and draft a new shared or hybrid period. Review the dates, limits and split. Finalize the version. In separate sessions, have every original member accept the same offer. Activate as a steward. Enroll a test authenticator under **Account security** for sensitive operations.
2. Open that specific agreement's funds. A wallet top-up credits free money. A commitment locks a chosen amount against this term. A combined agreement deposit follows the accepted split. The original founding contribution is still a non-refundable donation in its own separate ledger.
3. Apply for support with a useful minimum and sufficient time before term end. A different steward verifies. Review the proposed share, published vote, opt-out and funding deadlines. A no vote or no response still permits an agreed assessment. A personal exemption removes only your own positive share once per contract.
4. After the deadline a donor may help cover the shortfall with a separate gift. The applicant confirms the exact amount and destination. Two independent stewards other than the applicant authorize payment. Simulation supports bank-style delivery and an uncommitted wallet credit. Unused commitments release to their individual owners when the term ends. In-flight sources wait for evidence.

Ten owners committing Rp100,000 each provide Rp1,000,000. A Rp200,000 grant costs Rp20,000 each. One opt-out permits Rp180,000 if the minimum allows it. The exempt owner keeps Rp100,000 and the other nine keep Rp80,000 each. The ordinary vote lasts seven elapsed days, followed by two days for exemptions and time for funding and authorization. The browser test suite uses a controlled clock.

## Reproduce the release

```sh
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python scripts/sandbox_check.py --exercise
.venv/bin/python scripts/scenarios.py --seed 42
.venv/bin/python scripts/cost_model.py
.venv/bin/python scripts/benchmark.py
.venv/bin/python scripts/benchmark_terms.py
.venv/bin/python scripts/package_release.py
.venv/bin/python scripts/verify_release.py
```

Browser suites need the separate browser requirements and Chromium. See [commands and results](VERIFICATION.md). The packager reads the explicit source list and wheel manifest. It can reuse bundled or prior release wheels after their hashes match. To migrate, stop both old processes and run the [cutover preflight](docs/MIGRATIONS.md) before opening a historical database. Old contractual rights cannot be changed by an upgrade.

[Member guide](docs/USER_GUIDE.md) · [Templates](docs/TERMS.md) · [Money](docs/MONEY.md) · [Architecture](docs/ARCHITECTURE.md) · [Scenarios](docs/SCENARIOS.md) · [Pilot](docs/PILOT.md) · [Operations](docs/OPERATIONS.md) · [Recovery](docs/RECOVERY.md) · [Custody](docs/CUSTODY.md) · [Provider boundary](docs/PROVIDER.md) · [Security](docs/SECURITY_AND_LIMITATIONS.md) · [Costs](docs/COST_AND_SCALING.md) · [Handoff](CODEX_HANDOFF.md)
