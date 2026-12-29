# Commonspring v0.6

[Commonspring Vision, Mission & Principles](VISION.md)

Commonspring is a local mutual-aid application for private circles. Members keep individually attributed balances. In a shared agreement they commit money to eligible collective decisions for a fixed term. A hybrid agreement commits part of each agreement deposit. Personal agreements allow only voluntary spending. Wallet top-ups stay free in every model.

**Use synthetic participants, evidence and money only.** No live pilot or external custody arrangement is approved. [Implementation report](IMPLEMENTATION_REPORT.md) · [Readiness register](docs/READINESS.md) · [Migration guide](docs/MIGRATIONS.md)

[Policy 6 overview](docs/SPECIFICATION.md) · [Agreement terms](docs/TERMS.md) · [Requirements](docs/Commonspring_v0.6_Software_Requirements_Specification.md) ([Word](docs/Commonspring_v0.6_Software_Requirements_Specification.docx)) · [Decisions](docs/DECISIONS_V0_6.md) · [Acceptance matrix](docs/ACCEPTANCE_V0_6.md)

## Start a new demo

Extract `Commonspring_v0.6.zip`, enter the extracted folder and use an empty database path. The archive includes 19 hash-checked runtime and backend-test wheels for CPython 3.15 on Apple Silicon macOS.

```sh
cd Commonspring_v0.6
python3.15 bootstrap.py --offline --demo --database data/demo-v06.sqlite3
```

Open **http://127.0.0.1:8000**. The demo circle has six members including three stewards, plus five outside accounts for independent review, appeal and fallback settlement. The founding donation fund has examples. No one has accepted a financial term yet. For deadline reminders and delivery receipts, run the worker in another terminal in the same folder.

```sh
.venv/bin/python scripts/worker.py --database data/demo-v06.sqlite3
```

On other systems use an appropriate Python 3.11+ environment with matching dependencies. For a connected setup, use `python3 bootstrap.py --demo --database data/demo-v06.sqlite3`. To prepare offline installation, run `python3 -m pip wheel -r requirements-dev.txt --wheel-dir /path/to/wheels` on a matching connected system. Copy those files to the other machine and add `--wheelhouse /path/to/wheels` to its offline command. On Windows use the matching Python launcher and `.venv\Scripts\python.exe`. The packaged wheels target CPython 3.15 on Apple Silicon macOS.

## Try policy 6

1. In **Explore the demo**, select Maya Putri. Sign in as Maya and open **Agreements**. Draft a shared term, check the dates and finalize it. Have all six members accept the same version in separate sessions. Each chooses an IDR exposure budget. A steward activates the term. Enroll a test authenticator under **Account security** before sensitive actions.
2. Open that term’s **Payments and deposits**. Make agreement deposits for the members. A wallet top-up stays free. It does not meet a scheduled deposit. A founding donation remains a gift to the separate founding fund.
3. Try a request from Arif. Ordinary aid opens after three qualifying months by default. To try earlier assistance, choose **Request emergency review** and include fictional evidence. Ayu, the assigned outside reviewer, opens **Cases** to decide on a maximum and expiry. A separate steward verifies the evidence. Allow time before the funding deadline for voting, exemptions, recipient confirmation and signatures.
4. Inspect the common share and gap. The requester contributes no compulsory share. Four of five eligible voters must vote yes. Voting no or staying silent still permits a deduction. A member can opt out of one positive assessment per contract. Separate gifts can fill a gap.
5. Once the minimum and approvals are in place, have Arif confirm the exact simulated bank payout, then finalize funding. Two eligible stewards other than the verifier and recipient sign. Use **View settlement** to inspect the owner’s balance before leaving. A settled grant stands even if the recipient leaves immediately.

In the demo, Maya, Nadia and Lila are the three stewards. Rudi provides backup review and Indah hears appeals. Dini and Adi are available only for fallback settlement. Use the sign-in screen to switch accounts.

The browser defaults to policy 6. Existing policy 5 contracts keep their original ballots, assessments and exit terms. For a new simulation circle, register five distinct accounts outside that circle and use [the staffing command](scripts/staff.py) before activation. Run `.venv/bin/python scripts/staff.py --help` for its arguments.

### Try the five-member comparison without waiting months

Run `.venv/bin/python scripts/five_members.py` or inspect [the recorded results](docs/five_members.json). After three qualifying months a Rp400,000 request with a Rp400,000 term ceiling can draw Rp100,000 from four sufficiently funded members. Each pays Rp25,000 and Rp300,000 remains unmet. The recipient’s own unspent Rp300,000 still belongs to them. The [disposable comparison](scripts/five_members.py) also tests an early emergency, an honest exit and a missed deposit. It measures exposure and legitimate unmet need. A blocked request proves no fraud.

## Reproduce the release

```sh
.venv/bin/python -m unittest discover -s tests -t . -q
.venv/bin/python scripts/sandbox_check.py --exercise
.venv/bin/python scripts/five_members.py
.venv/bin/python scripts/package_release.py
.venv/bin/python scripts/verify_release.py
```

The historical simulations and benchmarks have their own instructions in [Scenarios](docs/SCENARIOS.md) and [Performance](docs/PERFORMANCE.md). Browser suites need the separate browser requirements and Chromium. See [commands and results](VERIFICATION.md). The packager reads the explicit source list and wheel manifest. It can reuse bundled or prior release wheels after their hashes match. To migrate, stop both old processes and run the [cutover preflight](docs/MIGRATIONS.md) before opening a historical database. Old contractual rights cannot be changed by an upgrade.

[Member guide](docs/USER_GUIDE.md) · [Templates](docs/TERMS.md) · [Money](docs/MONEY.md) · [Architecture](docs/ARCHITECTURE.md) · [Scenarios](docs/SCENARIOS.md) · [Pilot](docs/PILOT.md) · [Operations](docs/OPERATIONS.md) · [Recovery](docs/RECOVERY.md) · [Custody](docs/CUSTODY.md) · [Provider boundary](docs/PROVIDER.md) · [Security](docs/SECURITY_AND_LIMITATIONS.md) · [Costs](docs/COST_AND_SCALING.md) · [Handoff](CODEX_HANDOFF.md)
