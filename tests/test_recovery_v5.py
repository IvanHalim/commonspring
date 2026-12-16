"""Protected writer and recovery drill. All remote outcomes are disconnected fixtures."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet, InvalidToken

from commonspring import money, operations, recovery, support, terms
from commonspring.db import Database
from commonspring.domain import DomainError
from commonspring.payments import Payments
from commonspring.reconciliation import Reconciliation
from commonspring.schemas import Vote
from commonspring.services import Service
from .provider_fixture import World
from .test_terms import activate


class ProtectedWriter(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.records = self.root/"independent-fixture"
        self.records.mkdir()
        self.primary = self.root/"primary"
        self.snapshot = self.root/"baseline.csbackup"
        self.rebuilt = self.root/"rebuilt"
        self.key = Fernet.generate_key()
        self.field = Fernet.generate_key()
        env = patch.dict(os.environ,COMMONSPRING_BACKUP_KEY=self.key.decode(),
                         COMMONSPRING_FIELD_KEY=self.field.decode(),COMMONSPRING_RECOVERY_DIR=str(self.records))
        env.start()
        self.addCleanup(env.stop)

    def setup_history(self):
        db = Database(self.primary)
        db.initialize()
        for step in (1,2,3):
            with db.transaction(True) as c:
                c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('test','observed','test',?)",(step,))
            if step==1:
                recovery.backup(self.primary,self.snapshot,self.key)
                self.first = recovery.witness(self.primary)
        self.tip = recovery.witness(self.primary)
        return db

    def test_storage_failure_before_and_after_commit_never_acknowledged(self):
        db = self.setup_history()
        def mutate():
            with db.transaction(True) as c:
                c.execute("DELETE FROM ops_log WHERE at=1")
        with patch.dict(os.environ,COMMONSPRING_RECOVERY_DIR=""):
            with self.assertRaises(DomainError):
                mutate()
        with db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM ops_log").fetchone()[0],3)
        publish = recovery._publish
        def interrupted(path, data):
            if path.suffix == ".ack":
                raise OSError("Receipt destination failed")
            publish(path,data)
        with patch.object(recovery,"_publish",side_effect=interrupted):
            with self.assertRaises(DomainError):
                mutate()
        with self.assertRaises(DomainError):
            mutate()
        with self.assertRaises(ValueError):
            recovery.reconstruct(self.snapshot,self.rebuilt,self.tip)
        self.assertFalse(self.rebuilt.exists())

    def test_missing_tampered_or_stale_history_stays_quarantined(self):
        self.setup_history()
        self.primary.unlink()
        recovery.restore(self.snapshot,self.rebuilt,self.key)
        def attempt():
            return recovery.reconstruct(self.snapshot,self.root/"blocked",self.tip)
        with self.assertRaises(ValueError):
            recovery.reconstruct(self.snapshot,self.root/"blocked",self.first)
        path = self.records/"0000000000000002.db"
        original = path.read_bytes()
        path.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            attempt()
        path.unlink()
        with self.assertRaises((ValueError,OSError)):
            attempt()
        path.write_bytes(original)
        with patch.dict(os.environ,COMMONSPRING_FIELD_KEY=Fernet.generate_key().decode()):
            with self.assertRaises(InvalidToken):
                attempt()
        with self.assertRaises(FileExistsError):
            recovery.reconstruct(self.snapshot,self.rebuilt,self.tip)
        self.assertFalse((self.root/"blocked").exists())
        db = Database(self.rebuilt)
        with db.transaction() as c:
            self.assertIsNotNone(c.execute("SELECT restored FROM environment").fetchone()[0])
            self.assertFalse(recovery.reconstructed(c))
        with self.assertRaises(DomainError):
            with db.transaction(True) as c:
                c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('fail','write','test',1)")

    def test_rotate_portable_copy_and_key_rings_preserve_old_history(self):
        db = self.setup_history()
        new = Fernet.generate_key()
        newfield = Fernet.generate_key()
        rotated = self.root/"rotated"
        recovery.rotate(self.snapshot,rotated,self.key,new)
        with self.assertRaises(InvalidToken):
            recovery.restore(rotated,self.rebuilt,self.key)
        first = Service(db).protection.encrypt("First encrypted field")
        with patch.dict(os.environ,COMMONSPRING_BACKUP_KEY=(new+b","+self.key).decode(),
                        COMMONSPRING_FIELD_KEY=(newfield+b","+self.field).decode()):
            sec = Service(db).protection
            self.assertEqual(sec.decrypt(first),"First encrypted field")
            self.assertEqual(Fernet(newfield).decrypt(sec.encrypt("second")),b"second")
            with db.transaction(True) as c:
                c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('rotation','done','test',4)")
            self.assertEqual(recovery.reconstruct(rotated,self.rebuilt,recovery.witness(self.primary)),4)
        with patch.object(recovery,"LIMIT",1024):
            with self.assertRaises(ValueError):
                recovery.backup(self.primary,self.root/"oversize",new)

    def test_lost_primary_rebuilds_governance_sources_and_submitted_reference_without_resend(self):
        self.drill()

    def test_crash_during_source_batch_resumes_only_after_child_evidence(self):
        self.drill(interrupted=True)

    def drill(self, interrupted=False):
        # The account lives in the fixture, separate from the application database.
        w = World(self.root)
        w.s.protection.external = self.field
        # The standard fixture generated its own key. Rebind the test seeds before
        # the baseline so that the same protected keys are used on both sides.
        with w.db.transaction(True) as c:
            for account, secret in w.secrets.items():
                c.execute("UPDATE factors SET secret=? WHERE user_id=?", (w.s.protection.encrypt(secret),account))
        term = activate(w,circle=w.cid)
        recovery.backup(w.db.path,self.snapshot,self.key)
        for who in w.members:
            ref = money.deposit(w.s,w.pay,who,term,100000,"seed-"+who+"-001")["id"]
            w.cycle()
            w.remote.settle(ref)
            w.pay.ingest(w.remote._token,w.remote.objects[ref])
            w.cycle()
        n = support.open_need(w.s,"bob",term,support.Application(
            category="Housing", period="2027-03", summary="Synthetic housing support", evidence="Synthetic practice record",
            target=100000,grant_amount=100000,minimum=80000,deadline=w.clock()+12*terms.DAY))["id"]
        support.step(w.s,"alice",n,"verify",support.Verification(result="verify",reason="Checked the practice record"))
        for who in ("alice","cara","dan"):
            support.step(w.s,who,n,"vote",Vote(choice="yes"))
        support.step(w.s,"eve",n,"opt-out")
        w.clock.advance(9*terms.DAY)
        with w.db.transaction(True) as c:
            support.tick(c,w.clock())
        dest = w.pay.destination("bob",w.cid,"123456789","Synthetic Member")
        w.pay.review_destination("cara",w.cid,dest["id"])
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        order = money.finalize(w.s,w.pay,"bob",n)
        for signer in ("alice","cara"):
            money.sign(w.s,w.pay,signer,order["id"],order["digest"])
        if interrupted:
            w.remote.lose_source_reply = "alice"
        else:
            w.remote.lose_response = True
        w.cycle()
        self.assertEqual(order["intent"] in w.remote.objects,not interrupted)
        def tracked(database):
            with database.transaction() as c:
                return {table:[tuple(row) for row in c.execute("SELECT * FROM "+table+" ORDER BY rowid")]
                        for table in ("ownership_entries","allocations","assessments","electorate","allowances",
                                      "vote_openings","payment_orders","order_signatures","term_intents","source_claims")}
        history = tracked(w.db)
        witness = recovery.witness(w.db.path)
        Path(w.db.path).unlink()
        start = time.monotonic()
        seq = recovery.reconstruct(self.snapshot,self.rebuilt,witness,w.clock())
        elapsed = time.monotonic()-start
        if os.getenv("COMMONSPRING_DRILL_REPORT"):
            print({"seconds":round(elapsed,4),"checkpoints":seq,
                   "checkpoint_bytes":sum(p.stat().st_size for p in self.records.iterdir()),
                   "sqlite_bytes":self.rebuilt.stat().st_size})
        db = Database(self.rebuilt,"fixture",w.remote.account)
        db.initialize()
        self.assertEqual(tracked(db),history)
        s = Service(db,w.clock)
        pay = Payments(s,w.remote,s.protection,fee_cap=50)
        recon = Reconciliation(pay,["alice","cara"])
        note = "Independently checked the source history."
        with self.assertRaises(DomainError):
            operations.review_reconstruction(s,recon,"alice",note)
        with self.assertRaises(DomainError):
            money.deposit(s,pay,"bob",term,1,"another-deposit")
        self.assertTrue(operations.health(s,None)["paused"])
        if interrupted:
            self.assertEqual(recon.run(full=True)["state"],"matched")
            with patch.object(w.remote, "lookup_source", return_value=None):
                with self.assertRaises(DomainError):
                    operations.review_reconstruction(s,recon,"alice",note)
            self.assertEqual(w.remote.sends,5)
        else:
            w.remote.settle(order["intent"])
            w.clock.advance(180)
            pay.work()
            self.assertEqual(w.remote.sends,6)
            self.assertEqual(recon.run(full=True)["state"],"matched")
        self.assertEqual(operations.review_reconstruction(s,recon,"alice",note)["status"],"awaiting second review")
        with self.assertRaises(DomainError):
            operations.review_reconstruction(s,recon,"alice",note)
        path = self.records/"0000000000000002.db"
        original = path.read_bytes()
        path.write_bytes(b"interrupted evidence")
        with self.assertRaises(DomainError):
            operations.review_reconstruction(s,recon,"cara",note)
        path.write_bytes(original)
        self.assertEqual(operations.review_reconstruction(s,recon,"cara",note)["status"],"resumed")
        if interrupted:
            self.assertEqual(w.remote.sends,5)
            pay.work()
            self.assertEqual(w.remote.source_attempts,4)
            w.remote.settle(order["intent"])
            w.clock.advance(180)
            pay.work()
            self.assertEqual(recon.run(full=True)["state"],"matched")
        with db.transaction() as c:
            self.assertEqual(dict(c.execute("SELECT owner,committed FROM ownership_totals")),
                             {who:(100000 if who=="eve" else 80000) for who in w.members})
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='eve'").fetchone()[0],"spent")
            self.assertEqual(c.execute("SELECT state FROM payment_orders").fetchone()[0],"paid")
        self.assertFalse(operations.health(s,None)["paused"])
        money.deposit(s,pay,"bob",term,1,"another-deposit")
        with self.assertRaises(DomainError):
            support.step(s,"eve",n,"vote",Vote(choice="no"))
        self.assertEqual(w.remote.sends,6)
