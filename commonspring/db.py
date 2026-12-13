"""SQLite connections and explicit, serialized money-changing transactions."""

import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from .agreements import migrate_records


class Database:
    def __init__(self, path, mode="simulation", account="local"):
        if mode not in ("simulation","fixture","xendit-test") or not account:
            raise ValueError("Unknown financial environment or missing account.")
        self.mode, self.account = mode, account
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def initialize(self):
        with closing(self.connect()) as conn:
            for attempt in range(20):
                try:
                    conn.execute("PRAGMA journal_mode = WAL")
                    break
                except sqlite3.OperationalError as exc:
                    if "locked" not in str(exc) or attempt==19:
                        raise
                    time.sleep(.025)
            conn.execute("BEGIN IMMEDIATE")
            try:
                current = conn.execute("PRAGMA user_version").fetchone()[0]
                if current not in (0, 1, 2, 3):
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
                if current<3 and conn.execute("PRAGMA foreign_key_check").fetchone():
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
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
