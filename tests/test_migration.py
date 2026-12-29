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
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0],6)

    def test_populated_v3_preserves_authorizations_cases_and_credit_without_new_consent(self):
        from commonspring.agreements import migrate_records
        with self.db.transaction(True) as c:
            self.db._script(c, ROOT/"commonspring/migrations/002.sql")
            migrate_records(c)
            self.db._script(c, ROOT/"commonspring/migrations/003.sql")
            c.execute("INSERT INTO environment VALUES(1,'simulation','local',100,NULL,NULL)")
            c.execute("PRAGMA user_version=3")
        service = Service(self.db, Clock())
        for account in ("a","s","b"):
            service.accept(account, "v1", 2)
        service._v2_seed_endorse("a","v1",service._v2_seed_nomination("s","v1","b")["id"])
        action = service.pay("s","reserved")
        service.authorize("b", action["id"],action["digest"])
        case = "prior-case"
        with self.db.transaction(True) as c:
            c.execute("""INSERT INTO cases(id,circle_id,filer,category,allegation,concern,requested,link_kind,link_id,
                evidence,urgency,stage,round,created_at,phase_at,due_at) VALUES
                (?,'v1','a','misuse','Fictional concern','Sensitive','Check amount','','','Private old case',
                 'urgent','escalated',1,120,120,86520)""",(case,))
            c.execute("""INSERT INTO case_events(case_id,actor,event,audience,body,round,created_at)
                         VALUES(?,'a','received','shared','Case received.',1,120)""",(case,))
        def saved():
            with self.db.transaction() as c:
                return {t:[tuple(r) for r in c.execute("SELECT * FROM "+t+" ORDER BY rowid")]
                        for t in ("actions","signatures","cases","case_events","acceptances","agreements",
                                  "source_contributions","credit_months","ledger","audit_events","votes","memberships")}
        before = saved()
        self.assertEqual(len(before["signatures"]),2)
        run = self.db._script
        def interrupted(c, path):
            if path.name == "004c.sql":
                raise RuntimeError("Interrupted schema 4")
            run(c, path)
        with patch.object(self.db, "_script", side_effect=interrupted):
            with self.assertRaises(RuntimeError):
                self.db.initialize()
        with self.db.transaction() as c:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0],3)
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='terms'").fetchone())
        self.db.initialize()
        self.db.initialize()
        self.assertEqual(before, saved())
        self.assertEqual(service.case_detail("a",case)["evidence"],"Private old case")
        with self.db.transaction() as c:
            for name in ("tokens","term_acceptances","terms","ownership_entries","veto_evaluations"):
                self.assertFalse(c.execute("SELECT 1 FROM "+name).fetchone())
        service.authorize("s",action["id"],action["digest"],execute=True)
        self.assertEqual(service.circle_detail("s","v1")["funds"]["balance"],620)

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
        for version in (0,7):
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
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],11)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM memberships").fetchone()[0],6)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM independent_staff").fetchone()[0],5)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ledger").fetchone()[0],6)

    def test_simulation_backup_quarantines_copy_and_cascades_session_proof(self):
        import subprocess
        import sys
        self.db.initialize()
        service = Service(self.db, Clock())
        token, _ = service.create_session("s", verified=True)
        dst = Path(self.db.path).with_name("backup.sqlite3")
        subprocess.run([sys.executable, str(ROOT/"scripts/backup.py"), str(dst),
                        "--database", self.db.path], check=True, capture_output=True)
        with closing(sqlite3.connect(dst)) as c:
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertFalse(c.execute("SELECT 1 FROM session_proof").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM sessions").fetchone())
            self.assertIsNotNone(c.execute("SELECT restored FROM environment").fetchone()[0])
        self.assertEqual(service.session(token)["user"]["id"], "s")
        with self.db.transaction() as c:
            self.assertIsNone(c.execute("SELECT restored FROM environment").fetchone()[0])


class PolicyCutover(unittest.TestCase):
    def setUp(self):
        from commonspring.agreements import migrate_records
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        mode = "fixture" if self._testMethodName.startswith("test_pending") else "simulation"
        self.db=Database(Path(self.tmp.name)/"v4.sqlite3",mode)
        with self.db.transaction(True) as c:
            for source in ("commonspring/schema.sql","tests/fixtures/v1_records.sql","commonspring/migrations/002.sql"):
                self.db._script(c,ROOT/source)
            migrate_records(c)
            for part in ("003","004a","004b","004c"):
                self.db._script(c,ROOT/f"commonspring/migrations/{part}.sql")
            c.execute("INSERT INTO environment VALUES(1,?,'local',100,NULL,NULL)",(mode,))
            self.db._script(c,ROOT/"tests/fixtures/v4_agreement.sql")
            c.execute("PRAGMA user_version=4")

    def snapshot(self):
        with self.db.transaction() as c:
            return tuple(c.iterdump()),c.execute("PRAGMA user_version").fetchone()[0]

    def close(self):
        with self.db.transaction(True) as c:
            c.execute("UPDATE terms SET state='ended',ended=2000 WHERE id='old'")

    def test_blocks_active_agreement_before_mutation_and_preserves_records(self):
        before=self.snapshot()
        with self.assertRaisesRegex(RuntimeError,"old / agreement old .active"):
            self.db.initialize()
        self.assertEqual(before,self.snapshot())

    def test_pending_movement_retains_source_and_reference_in_prior_release(self):
        with self.db.transaction(True) as c:
            c.execute("""INSERT INTO payment_orders VALUES
                ('transfer','old',NULL,'a',100,NULL,1,'signature',1500,'uncertain')""")
            c.execute("""INSERT INTO intents(id,kind,circle_id,owner,amount,client_key,policy,fee_cap,digest,state,
                 created,sent,due) VALUES('wire','payout','v1','a',100,'original-id',2,0,'signature','uncertain',1510,1520,1540)""")
            c.execute("INSERT INTO term_intents VALUES('wire','old','transfer')")
        self.close()
        before=self.snapshot()
        with self.assertRaisesRegex(RuntimeError,"payment evidence wire"):
            self.db.initialize()
        self.assertEqual(before,self.snapshot())

    def test_archival_upgrade_interruption_then_retry_and_immutable_evidence(self):
        from commonspring import terms
        self.close()
        before=self.snapshot()
        run=self.db._script
        def interrupt(c,path):
            run(c,path)
            if path.name=="005b.sql":
                raise RuntimeError("power failure")
        with patch.object(self.db,"_script",side_effect=interrupt),self.assertRaisesRegex(RuntimeError,"power failure"):
            self.db.initialize()
        self.assertEqual(before,self.snapshot())
        self.db.initialize()
        self.db.initialize()
        service=Service(self.db,Clock())
        old=terms.page(service,"a",term="old")["term"]
        self.assertTrue(old["archived"])
        self.assertEqual(old["actions"],[])
        self.assertEqual(old["rules"],["Old communal gift and veto"])
        with self.db.transaction(True) as c:
            self.assertEqual(c.execute("SELECT digest FROM term_acceptances WHERE user_id='b'").fetchone()[0],"old-digest")
            self.assertEqual(c.execute("SELECT decision FROM archive_needs").fetchone()[0],"vetoed")
            self.assertEqual(c.execute("SELECT event FROM need_events").fetchone()[0],"vetoed")
            self.assertEqual(c.execute("SELECT choice FROM electorate").fetchone()[0],"no")
            self.assertEqual(c.execute("SELECT reason FROM exercises").fetchone()[0],"Historical reason")
            self.assertEqual(tuple(c.execute("SELECT owner,balance,committed FROM ownership_totals").fetchone()),("",400,0))
            self.assertFalse(c.execute("SELECT 1 FROM allowances").fetchone())
            for sql in ("UPDATE tokens SET state='available'", "DELETE FROM commitments", "DELETE FROM exercises",
                        "DELETE FROM archive_terms","INSERT INTO tokens VALUES('extra','b','old',99,'available',NULL,NULL,0)"):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
            now=service.now()
            key=terms.create(c,"s","v1",terms.Draft(ends=now+86400),now)
            terms.act(c,"s",key,"finalize",3,now)
            for person in ("s","a","b"):
                terms.act(c,person,key,"accept",3,now)
            terms.act(c,"s",key,"activate",3,now)
            self.assertEqual(dict(c.execute("SELECT user_id,state FROM allowances")),dict(a="available",s="available",b="available"))
            self.assertEqual(dict(c.execute("SELECT user_id,state FROM tokens")),dict(a="available",b="consumed"))
