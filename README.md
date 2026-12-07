# Commonspring v0.1

**A small circle. A shared safety net.**

Commonspring is a working proof of concept for private, member-governed mutual aid. Members contribute to a shared emergency fund, request non-repayable assistance, vote under fixed rules, and follow the result through reservation and payout.

**Every amount is simulated. The application has no payment integration and provides no insurance or guaranteed financial protection.** Use fictional personal information while exploring it.

## Start here

Requires **Python 3.12 (recommended)** and an internet connection for the initial dependency installation. The delivered build was tested on Python 3.12/Linux. The source is intended to work on Python 3.11+; Windows and macOS were not directly tested. No Node.js, frontend build, API key, blockchain wallet, or external database is needed to run the app.

From the extracted project folder:

```sh
python bootstrap.py --demo
```

This creates a project-local `.venv` if needed, installs the pinned runtime packages, and launches the app. If your system uses `python3`, use that instead. On Windows, `py -3.12 bootstrap.py --demo` is another option.

Open **http://127.0.0.1:8000**. Stop the server with **Ctrl+C**.

### Manual setup

macOS/Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --demo
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --demo
```

These commands do not require activating the environment or changing PowerShell execution policy.

### Explore the seeded circle

The login screen has buttons for five fictional members. All use the password `CommonspringDemo1!`.

| Account | Role |
| --- | --- |
| `maya@commonspring.test` | Steward |
| `nadia@commonspring.test` | Steward |
| `arif@commonspring.test` | Member |
| `ben@commonspring.test` | Member |
| `sari@commonspring.test` | Member |

Start as **Maya**. The circle starts with Rp5,000,000 in contributions and one Rp600,000 simulated payout. Its current balance is Rp4,400,000, with Rp950,000 committed, Rp1,000,000 protected, and **Rp2,450,000 available**. You can explore an active vote, an approved request, a completed payout, and a rejected request.

Seeding is opt-in and happens only once. Restarting preserves all changes. The command refuses to seed over an existing non-demo database.

For an empty application, choose a separate database and omit `--demo`:

```sh
python run.py --database data/my-circle.sqlite3
```

Register accounts, create a circle, and share its single-use invitation links. Three active members are required to submit a request. Account email addresses are local identifiers; the prototype does not send or verify email.

To explore a **fresh** demo without deleting an existing one:

```sh
python run.py --demo --database data/another-demo.sqlite3 --port 8001
```

## What is implemented

| Area | Behavior |
| --- | --- |
| Accounts | Registration, password hashing, expiring server-side sessions, logout, login throttling, CSRF and same-origin checks |
| Private circles | Member/steward roles, accepted fixed charter, single-use expiring invites, member cap, steward appointment, leaving |
| Contributions | Simulated entries with retry-safe references; private monthly progress |
| Assistance | Public summary, optional private details, optional name disclosure, request cap, one open request per member |
| Decisions | Frozen voter roster, applicant exclusion, equal votes, quorum, approval threshold, abstention, deadline, explicit finalization |
| Fund control | Atomic reservations, protected reserve, unfunded outcomes, later funding, separate payout recording, duplicate prevention |
| Corrections | Linked reversals with original records preserved; no silent ledger edits |
| Accountability | Permission-aware dashboard and CSV export, event history, request discussions, private clarification |
| Coordination | In-app notifications, manual daily contribution reminders, explicit refresh button |
| Reconsideration | One fresh vote for an original rejected or expired request |
| Simulator | Deterministic monthly scenarios, missed contributions, a shared shock, fund balance and unmet needs |

The interface is designed for desktop and mobile browsers. All CSS, JavaScript, icons, and fonts are local or system-provided. After installation, no external service is required for ordinary use.

## Run the checks

Install development dependencies into the same environment, then run:

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -t . -v
```

Use the `.venv` Python path shown above if the environment is not activated. The tests use temporary databases, including actual concurrent SQLite connections. They never modify your application database.

Optional browser tests require Playwright and a browser installation:

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python tests/browser_smoke.py
```

See [VERIFICATION.md](VERIFICATION.md) for the exact checks run on this deliverable and their limitations.

## Understanding the project

| File or directory | Purpose |
| --- | --- |
| `commonspring/services.py` | Fund, governance, membership, and visibility rules |
| `commonspring/schema.sql` | Database schema, constraints, indexes, append-only triggers |
| `commonspring/db.py` | Schema initialization and explicit read/write transactions |
| `commonspring/app.py` | HTTP routes, authentication, CSRF, headers, exports, static UI |
| `commonspring/schemas.py` | Strict request validation; whole-rupiah inputs |
| `commonspring/security.py` | Password hashing and opaque token helpers |
| `commonspring/simulation.py` | Pure deterministic financial illustration |
| `commonspring/demo.py` | Synthetic, opt-in sample circle |
| `commonspring/static/` | Browser interface; no bundler or remote assets |
| `tests/` | Domain, API, concurrency, simulation, and browser checks |
| `scripts/backup.py` | Consistent SQLite backup using the backup API |
| `docs/SPECIFICATION.md` | Exact product and financial rules |
| `docs/ARCHITECTURE.md` | Design decisions and extension points |
| `docs/USER_GUIDE.md` | A hands-on walkthrough |
| `docs/SECURITY_AND_LIMITATIONS.md` | Threat model and deployment boundary |
| `CODEX_HANDOFF.md` | How to continue without discarding working code |

## Data and deployment boundary

The default database is `data/commonspring.sqlite3`. It is created on first run and is excluded from this ZIP and Git. Keep the server bound to localhost for ordinary evaluation. If you intentionally expose it on another hostname, add that hostname to `COMMONSPRING_ALLOWED_HOSTS` and configure HTTPS and `--secure-cookie` appropriately; this does **not** make the application production-ready.

To create a consistent backup (the destination must not exist):

```sh
python scripts/backup.py backups/my-circle.sqlite3 --database data/commonspring.sqlite3
```

Do not copy only the main SQLite file while the server is writing: WAL files may contain committed data. Use the backup command or stop the server first.

No repository was pushed and no site was published. You can extract this project, initialize a local Git repository, and open it in Codex whenever you are ready.
