"""Import a synthetic snapshot made by the unmodified v0.5 archive."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from commonspring import money, support, terms
from commonspring.db import Database
from commonspring.payments import Payments
from commonspring.services import Service
from .support import Clock


class PolicyUpgrade(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Database(Path(temp.name)/"old.db")
        root = Path(__file__).resolve().parents[1]/"commonspring"
        self.clock = Clock()
        self.clock.value = 1801555200
        # Restore in SQLite dump order (tables, rows, then triggers). The
        # operational connection always runs with the original triggers.
        with closing(self.db.connect()) as c:
            c.execute("PRAGMA foreign_keys=OFF")
            c.execute("PRAGMA legacy_alter_table=ON")
            c.execute("BEGIN IMMEDIATE")
            self.db._script(c,root/"schema.sql")
            for name in ("002","003","004a","004b","004c","005a","005b","005c"):
                self.db._script(c,root/"migrations"/(name+".sql"))
            c.execute("INSERT INTO environment VALUES (1,'simulation','local',1800000000,NULL,NULL)")
            triggers = c.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'").fetchall()
            for name, sql in triggers:
                c.execute("DROP TRIGGER "+name)
            self.db._script(c,Path(__file__).parent/"fixtures"/"v5_pending.sql")
            for name, sql in triggers:
                c.execute(sql)
            c.execute("PRAGMA user_version=5")
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())
            c.commit()

    def snapshot(self):
        with self.db.transaction() as c:
            return {name: [tuple(r) for r in c.execute("SELECT * FROM "+name+" ORDER BY rowid")]
                    for name in ("terms","participants","term_acceptances","term_snapshots","term_events",
                        "needs","evidence","need_events","electorate","allowances","vote_openings","assessments",
                        "ownership_entries","ownership_totals","allocations","payment_orders","order_signatures")}

    def test_rollback_retry_then_settle_signed_order_and_running_vote(self):
        old = self.snapshot()
        script = self.db._script

        def stop(c, path):
            script(c, path)
            if path.name=="006b.sql":
                raise RuntimeError("synthetic interruption")

        with patch.object(self.db, "_script", stop), self.assertRaisesRegex(RuntimeError,"interruption"):
            self.db.initialize()
        self.assertEqual(old,self.snapshot())
        with self.db.transaction() as c:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0],5)
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='fair_plans'").fetchone())
        self.db.initialize()
        self.db.initialize()
        self.assertEqual(old,self.snapshot())
        s = Service(self.db,self.clock)
        pay = Payments(s,None,s.protection,None)
        with self.db.transaction() as c:
            o = c.execute("SELECT * FROM payment_orders WHERE state='finalized'").fetchone()
            n = c.execute("SELECT * FROM needs WHERE decision='voting'").fetchone()
            self.assertEqual(terms._term(c,o["term"])["policy_version"],5)
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='eve'").fetchone()[0],"spent")
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())
            self.assertFalse(c.execute("SELECT 1 FROM exposure_acceptances").fetchone())
        self.assertEqual(money.sign(s,pay,"dan",o["id"],o["digest"])["state"],"paid")
        self.clock.value=n["opt_out_until"]
        order=money.finalize(s,pay,"bob",n["id"])
        for who in ("alice","dan"):
            money.sign(s,pay,who,order["id"],order["digest"])
        with self.db.transaction() as c:
            self.assertEqual(support.get(c,n["id"])["status"],"paid")
            self.assertEqual(c.execute("SELECT sum(balance) FROM ownership_totals").fetchone()[0],220000)
            self.assertFalse(c.execute("SELECT 1 FROM fair_offers UNION ALL SELECT 1 FROM missed_episodes").fetchone())
