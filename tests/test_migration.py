import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from commonspring.db import Database
from commonspring.demo import seed_demo
from commonspring.services import Service, DomainError
from .support import Clock

ROOT = Path(__file__).resolve().parents[1]


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Database(Path(temp.name)/"actual-v1.sqlite3")
        with closing(self.db.connect()) as conn:
            conn.executescript((ROOT/"commonspring/schema.sql").read_text())
            conn.executescript((ROOT/"tests/fixtures/v1_records.sql").read_text())
            conn.execute("PRAGMA user_version=1")

    def original_rows(self):
        with self.db.transaction() as conn:
            tables = ("users","circles","memberships","requests","eligible_voters","votes","ledger","comments","audit_events")
            return {t:[tuple(r) for r in conn.execute("SELECT * FROM "+t+" ORDER BY rowid")] for t in tables}

    def test_populated_upgrade_retains_rows_rules_private_fields_and_consent(self):
        before = self.original_rows()
        self.db.initialize()
        self.db.initialize()
        self.assertEqual(before,self.original_rows())
        service = Service(self.db, Clock())
        view = service.circle_detail("b","v1")
        self.assertEqual([view["funds"][k] for k in ("balance","committed","protected_reserve","available")],[920,300,100,520])
        self.assertEqual(service.request_detail("s","pending")["tally"]["abstain"],1)
        self.assertNotIn("private_details",service.request_detail("b","reserved"))
        self.assertEqual(service.request_detail("a","reserved")["private_details"],"Legacy private evidence")
        self.assertEqual(service.request_detail("a","reserved")["agreement_version"],1)
        self.assertFalse(view["accepted_current"])
        self.assertEqual(service.agreement("a","v1",1)["accepted_at"],[30])
        self.assertEqual(service.agreement("a","v1",2)["accepted_at"],[])
        self.assertEqual(service.agreement("z","v1",1)["accepted_at"],[45])
        self.assertIn("Another steward", " ".join(service.agreement("a","v1",1)["rules"]))
        with self.assertRaises(DomainError):
            service.pay("s","reserved")
        service.accept("s","v1",2)
        service.accept("s","v1",2)
        self.assertEqual(service.agreement("s","v1",2)["accepted_at"],[Clock()()])
        with self.assertRaises(DomainError):
            service.pay("s","reserved")
        service.accept("a","v1",2)
        service.accept("b","v1",2)
        service._v2_seed_endorse("a","v1",service._v2_seed_nomination("s","v1","b")["id"])
        proposal=service.pay("s","reserved")
        service.authorize("b",proposal["id"],proposal["digest"])
        service.authorize("s",proposal["id"],proposal["digest"],execute=True)
        self.assertEqual(service.circle_detail("b","v1")["funds"]["available"],520)
        with self.db.transaction() as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(),[])
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0],3)

    def test_failure_rolls_back_ddl_data_and_version_then_retry_works(self):
        before=self.original_rows()
        with patch("commonspring.db.migrate_records",side_effect=RuntimeError("interrupted test")):
            with self.assertRaises(RuntimeError):
                self.db.initialize()
        self.assertEqual(before,self.original_rows())
        with self.db.transaction() as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0],1)
            self.assertFalse(conn.execute("SELECT 1 FROM sqlite_master WHERE name='agreements'").fetchone())
        self.db.initialize()

    def test_concurrent_initialization_creates_one_history(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda _: self.db.initialize(),range(3)))
        with self.db.transaction() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM acceptances").fetchone()[0],4)

    def test_unknown_version_and_nonempty_unversioned_are_preserved(self):
        before=self.original_rows()
        for version in (0,4):
            with self.db.transaction(write=True) as conn:
                conn.execute(f"PRAGMA user_version={version}")
            with self.assertRaises(RuntimeError):
                self.db.initialize()
            self.assertEqual(before,self.original_rows())

    def test_demo_refuses_populated_database_and_seed_rolls_back_as_a_unit(self):
        self.db.initialize()
        before=self.original_rows()
        with self.assertRaises(RuntimeError):
            seed_demo(Service(self.db))
        self.assertEqual(before,self.original_rows())
        empty=Database(Path(self.db.path).with_name("empty.sqlite3"))
        empty.initialize()
        with patch.object(Service,"publish",side_effect=RuntimeError("interrupted seed")):
            with self.assertRaises(RuntimeError):
                seed_demo(Service(empty))
        with empty.transaction() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],0)
        seed_demo(Service(empty))
        seed_demo(Service(empty))
        with empty.transaction() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],6)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ledger").fetchone()[0],6)
