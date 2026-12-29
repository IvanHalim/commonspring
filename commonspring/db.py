"""SQLite connections and explicit, serialized money-changing transactions."""

import sqlite3
import time
from contextlib import closing, contextmanager
from contextvars import ContextVar
from pathlib import Path
from threading import Lock

from .agreements import migrate_records
from .cutover import preflight


# Sync FastAPI dependencies and handlers can run in different worker threads.
# A single request-scoped container follows both context copies.
write_checks = ContextVar("write_checks", default=None)


def require_current(c):
    """A cash statement cannot certify governance actions after an old snapshot."""
    if c.execute("SELECT restored FROM environment").fetchone()[0] is not None:
        from .domain import DomainError
        raise DomainError("Restored copy. Agreement activity is paused until the authoritative history is recovered.", 409)


class Database:
    def __init__(self, path, mode="simulation", account="local"):
        if mode not in ("simulation","fixture","xendit-test") or not account:
            raise ValueError("Unknown financial environment or missing account.")
        self.mode, self.account = mode, account
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

        self._checkout = Lock()
        self._active = 0
        self._idle = []

    def connect(self, *, reusable=False):
        conn = sqlite3.connect(self.path, timeout=15, isolation_level=None, check_same_thread=not reusable)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def initialize(self):
        with closing(self.connect()) as conn:
            preflight(conn)
            for attempt in range(20):
                try:
                    conn.execute("PRAGMA journal_mode = WAL")
                    break
                except sqlite3.OperationalError as exc:
                    if "locked" not in str(exc) or attempt==19:
                        raise
                    time.sleep(.025)
            # SQLite's table rebuild protocol requires these on the upgrade
            # connection only. Check all references before publishing the upgraded schema.
            conn.execute("PRAGMA foreign_keys=OFF")
            conn.execute("PRAGMA legacy_alter_table=ON")
            conn.execute("BEGIN IMMEDIATE")
            try:
                current = conn.execute("PRAGMA user_version").fetchone()[0]
                preflight(conn)
                if current not in (0, 1, 2, 3, 4, 5, 6):
                    raise RuntimeError("This database belongs to a newer Commonspring version.")
                root = Path(__file__).parent
                if current == 0:
                    if conn.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone():
                        raise RuntimeError("Unversioned nonempty database. Choose the correct file or restore a backup.")
                    self._script(conn, root / "schema.sql")
                if current < 2:
                    self._script(conn, root / "migrations" / "002.sql")
                    migrate_records(conn)
                    if conn.execute("PRAGMA foreign_key_check").fetchone():
                        raise RuntimeError("Migration found inconsistent references. Restore or inspect a backup.")
                    conn.execute("PRAGMA user_version=2")
                if current < 3:
                    if current and self.mode != "simulation":
                        raise RuntimeError("Historical databases must remain in simulation.")
                    self._script(conn, root / "migrations" / "003.sql")
                    conn.execute("INSERT INTO environment VALUES (1,?,?,?,NULL,NULL)", (self.mode,self.account,int(time.time())))
                    conn.execute("PRAGMA user_version=3")
                if current < 4:
                    for part in ("004a.sql", "004b.sql", "004c.sql"):
                        self._script(conn, root / "migrations" / part)
                    conn.execute("PRAGMA user_version=4")
                if current < 5:
                    for part in ("005a.sql", "005b.sql", "005c.sql"):
                        self._script(conn, root / "migrations" / part)
                    conn.execute("PRAGMA user_version=5")
                if current < 6:
                    for part in ("006a.sql", "006b.sql", "006c.sql"):
                        self._script(conn, root / "migrations" / part)
                    conn.execute("PRAGMA user_version=6")
                if current<6 and conn.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Upgrade found an inconsistent reference.")
                bound = conn.execute("SELECT mode,account FROM environment").fetchone()
                if tuple(bound) != (self.mode,self.account):
                    raise RuntimeError("Database does not belong to this environment and account.")
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def _script(conn, path):
        # executescript implicitly commits. Keep DDL, data and version under one lock.
        statement = ""
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                conn.execute(statement)
                statement = ""
        if statement.strip():
            raise RuntimeError(f"Incomplete SQL in {path.name}")

    @contextmanager
    def transaction(self, write=False):
        # Reuse the parsed schema during concurrent bursts. A connection has one
        # borrower at a time. There are no idle handles once the burst finishes.
        # Only SQLite arbitrates mutations, including across processes.
        with self._checkout:
            self._active += 1
            conn = self._idle.pop() if self._idle else None
        reusable = False
        try:
            if conn is None:
                conn = self.connect(reusable=True)
            else:
                conn.execute("PRAGMA busy_timeout=15000")
                conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            baseline = conn.total_changes
            if write:
                for check in write_checks.get() or ():
                    check(conn)
            yield conn
            if write or conn.total_changes != baseline:
                from .recovery import durable_commit
                durable_commit(conn, changed=conn.total_changes != baseline)
            else:
                conn.commit()
            reusable = not conn.in_transaction
        except BaseException:
            if conn is not None:
                conn.rollback()
            raise
        finally:
            with self._checkout:
                self._active -= 1
                if reusable and self._active and len(self._idle) < 8:
                    self._idle.append(conn)
                    conn = None
                closing_now = []
                if not self._active:
                    closing_now, self._idle = self._idle, []
            if conn is not None:
                conn.close()
            for idle in closing_now:
                idle.close()
