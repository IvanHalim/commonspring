import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from cryptography.fernet import Fernet,InvalidToken
from commonspring.db import Database
from commonspring.domain import DomainError
from commonspring.payments import Payments
from commonspring.protection import Protection
from commonspring.provider import Xendit,canonical,iso
from commonspring.reconciliation import Reconciliation
from commonspring.recovery import backup,restore
from commonspring.services import Service
from .provider_fixture import World


class PaymentsTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.w=World(self.temp.name)
        self.p,self.f,self.r=self.w.pay,self.w.remote,self.w.recon

    def test_exactly_once_concurrent_send_confirm_and_fee(self):
        w=self.w
        w.collect(fee=25)
        self.assertEqual(w.funds()["balance"],1975)
        self.assertEqual(w.s.participation("bob")["count"],1)
        self.assertEqual(w.pay.collection("bob",w.cid,2000,"test-contribution")["state"],"confirmed")
        with self.assertRaises(DomainError):
            w.pay.collection("bob",w.cid,10,"test-contribution")
        self.assertEqual(self.r.run()["state"],"matched")
        req,i=w.payout()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _:self.p.work(),range(8)))
        self.assertEqual(self.f.sends,2)
        self.assertEqual(w.funds()["committed"],300)
        self.f.settle(i["id"],10)
        for _ in range(4):
            self.p.ingest(self.f._token,self.f.objects[i["id"]])
        w.cycle()
        self.assertEqual(w.funds()["balance"],1665)
        self.assertEqual(w.funds()["committed"],0)
        self.assertEqual(self.r.run()["state"],"matched")
        with w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM movements").fetchone()[0],2)
            self.assertEqual(c.execute("SELECT count(*) FROM inbox").fetchone()[0],2)
            self.assertEqual(c.execute("SELECT status FROM requests WHERE id=?",(req,)).fetchone()[0],"paid")

    def test_timeout_holds_and_recovery_get_only(self):
        w=self.w
        w.collect()
        self.r.run()
        req,i=w.payout()
        self.f.lose_response=True
        w.cycle()
        with self.assertRaises(DomainError):
            w.s.withdraw("bob",req)
        self.assertEqual(w.funds()["committed"],300)
        w.s.leave("bob",w.cid)
        self.assertEqual(w.funds()["committed"],300)
        self.f.settle(i["id"])
        w.clock.advance(180)
        w.cycle()
        self.assertEqual(w.funds()["payouts"],300)
        self.assertEqual(self.f.sends,2)

    def test_forged_mismatched_delayed_unknown_and_isolation(self):
        w=self.w
        i=self.p.collection("bob",w.cid,123,"new")
        w.cycle()
        real=deepcopy(self.f.objects[i["id"]])
        with self.assertRaises(DomainError):
            self.p.ingest("forged",real)
        for change in ({"user_id":"foreign"},{"amount":200},{"currency":"USD"},{"status":"UNKNOWN"}):
            self.p.ingest(self.f._token,real|change)
        self.assertEqual(w.funds()["balance"],0)
        self.f.settle(i["id"],settled=False)
        self.p.ingest(self.f._token,self.f.objects[i["id"]])
        w.cycle()
        self.assertEqual(w.funds()["pending"],123)
        self.assertEqual(w.funds()["balance"],0)
        self.f.settle(i["id"])
        w.clock.advance(180)
        w.cycle()
        self.p.ingest(self.f._token,real)
        w.cycle()
        self.assertEqual(w.funds()["balance"],123)
        other=w.circle()
        self.assertEqual(w.funds(other)["balance"],0)
        with self.assertRaises(RuntimeError):
            Database(w.db.path).initialize()
        with self.assertRaises((DomainError,sqlite3.IntegrityError)):
            w.s.contribute("bob",other,2000,"manual")
        with w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inbox WHERE state='quarantine'").fetchone()[0],4)

    def test_stale_destination_applicant_and_approval_binding(self):
        w=self.w
        w.collect()
        self.r.run()
        req,i=w.payout()
        with self.assertRaises(DomainError):
            self.p.sign("bob",i["id"],i["digest"])
        with self.assertRaises(DomainError):
            self.p.sign("cara",i["id"],"0"*64)
        new=self.p.destination("bob",w.cid,"22222222","Changed Member")
        with self.assertRaises(DomainError):
            self.p.review_destination("bob",w.cid,new["id"])
        w.cycle()
        self.assertEqual(self.f.sends,1)
        self.p.review_destination("cara",w.cid,new["id"])
        current=self.p.payout("alice",req)
        self.assertNotEqual(i["digest"],current["digest"])
        self.p.sign("cara",current["id"],current["digest"])
        with w.db.transaction(True) as c:
            c.execute("UPDATE memberships SET role='member' WHERE user_id='cara' AND circle_id=?",(w.cid,))
        w.cycle()
        self.assertEqual(self.f.sends,1)

    def test_reconciliation_missing_dashboard_repeat_partial_and_review(self):
        w=self.w
        ref=w.collect()
        row=deepcopy(next(iter(self.f.rows.values())))
        extra=row|{"reference_id":"dashboard-only","id":"txn-outside","amount":7}
        self.f.rows[extra["id"]]=extra
        self.assertEqual(self.r.run()["state"],"review")
        self.r.run()
        with w.db.transaction() as c:
            cases=[dict(r) for r in c.execute("SELECT * FROM findings")]
            self.assertEqual({f["kind"] for f in cases},{"unallocated provider transaction","account cash difference"})
            self.assertFalse(self.p._open(c,w.cid))
        key=cases[0]["id"]
        self.r.review("alice",key,"Statement evidence retained","assign")
        with self.assertRaises(DomainError):
            self.r.review("alice",key,"Second reviewer required","resolve")
        with self.assertRaises(DomainError):
            self.r.review("cara",key,"Difference persists","resolve")
        self.f.rows.pop(extra["id"])
        self.r.run(full=True)
        self.r.review("cara",key,"Corrected source export verified","resolve")
        original=self.f.rows.pop(row["id"])
        self.r.run(full=True)
        with w.db.transaction() as c:
            self.assertTrue(c.execute("SELECT 1 FROM findings WHERE kind='local entry absent from provider page'").fetchone())
        self.f.rows[original["id"]]=original
        old=self.f.statement
        self.f.statement=lambda *a,**kw:{"has_more":True,"data":[]}
        self.assertEqual(self.r.run()["state"],"incomplete")
        self.f.statement=old
        self.assertEqual(w.funds()["balance"],2000)

    def test_refunds_partial_full_credit_two_reviewers(self):
        w=self.w
        ref=w.collect(500)
        for amt,suffix,remaining in ((300,"partial",200),(200,"final",0)):
            self.f.posting(ref,"REFUND",amt,suffix=suffix)
            self.r.run(full=True)
            with w.db.transaction() as c:
                f=c.execute("SELECT * FROM findings WHERE kind='linked provider correction' ORDER BY rowid DESC LIMIT 1").fetchone()
                intent=c.execute("SELECT * FROM intents WHERE id=?",(ref,)).fetchone()
                sig=self.r.correction_terms(c,intent,json.loads(f["evidence"])[1])["digest"]
            self.assertEqual(self.r.correction("alice",f["id"],sig)["state"],"awaiting second steward")
            self.assertEqual(self.r.correction("cara",f["id"],sig)["state"],"recorded")
            self.assertEqual(w.funds()["balance"],remaining)
            self.assertEqual(w.s.participation("bob")["count"],int(remaining>0))
            self.r.correction("cara",f["id"],sig)
            self.assertEqual(w.funds()["balance"],remaining)

    def test_restore_older_queued_payout_cannot_resend(self):
        w=self.w
        w.collect()
        self.r.run()
        req,i=w.payout()
        root=Path(self.temp.name)
        key=Fernet.generate_key()
        backup(w.db.path,root/"protected",key)
        w.cycle()
        self.f.settle(i["id"])
        with self.assertRaises(InvalidToken):
            restore(root/"protected",root/"wrong",Fernet.generate_key())
        restore(root/"protected",root/"restored",key,w.clock())
        db=Database(root/"restored","fixture",self.f.account)
        db.initialize()
        s=Service(db,w.clock)
        pay=Payments(s,self.f,Protection(s,w.key),50)
        with db.transaction() as c:
            self.assertFalse(pay._open(c,w.cid))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM approvals").fetchone()[0],2)
            self.assertGreater(c.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0],0)
        pay.work()
        self.assertEqual(self.f.sends,2)
        r=Reconciliation(pay,["alice","cara"])
        run=r.run(full=True)
        self.assertTrue(run["complete"])
        r.control("alice","account","pause","Restore inspection complete")
        r.control("cara","account","resume","Full coverage and original payout verified")
        with db.transaction() as c:
            self.assertTrue(pay._open(c,w.cid))
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(c.execute("SELECT status FROM requests WHERE id=?",(req,)).fetchone()[0],"paid")

    def test_restore_before_proposal_recovers_by_request_identity_after_days(self):
        w=self.w
        w.collect()
        self.r.run()
        req=w.reserved()
        path=Path(self.temp.name)
        encryption=Fernet.generate_key()
        backup(w.db.path,path/"preproposal",encryption)
        item=self.p.payout("alice",req)
        self.p.sign("cara",item["id"],item["digest"])
        w.cycle()
        self.f.settle(item["id"],9)
        w.clock.advance(5*86400)
        restore(path/"preproposal",path/"older",encryption,w.clock())
        restored=Database(path/"older","fixture",self.f.account)
        restored.initialize()
        svc=Service(restored,w.clock)
        pay=Payments(svc,self.f,Protection(svc,w.key),50)
        same=pay.payout("alice",req)
        pay.sign("cara",same["id"],same["digest"])
        self.assertEqual(item["reference"],same["reference"])
        pay.work()
        self.assertEqual(self.f.sends,2)
        self.assertEqual(svc.request_detail("bob",req)["status"],"paid")
        self.assertEqual(svc.circle_detail("alice",w.cid)["funds"]["balance"],1691)

    def test_delayed_paid_month_and_expired_invoice(self):
        from datetime import datetime,timezone
        w=self.w
        w.clock.value=int(datetime(2027,1,31,23,59,59,tzinfo=timezone.utc).timestamp())
        key=self.p.collection("bob",w.cid,1,"month-end")["id"]
        w.cycle()
        self.f.settle(key)
        w.clock.advance(172800)
        self.p.ingest(self.f._token,self.f.objects[key])
        w.cycle()
        self.assertEqual(w.s.participation("bob")["periods"],["2027-01"])
        expired=self.p.collection("bob",w.cid,50000,"unpaid")["id"]
        w.cycle()
        self.f.objects[expired]["status"]="EXPIRED"
        self.p.ingest(self.f._token,self.f.objects[expired])
        w.cycle()
        self.assertEqual(w.funds()["balance"],1)
        with w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT state FROM intents WHERE id=?",(expired,)).fetchone()[0],"failed")

    def test_bad_destination_failed_payout_and_provider_return_evidence(self):
        w=self.w
        w.collect()
        self.r.run()
        req,i=w.payout()
        w.cycle()
        obj=self.f.objects[i["id"]]
        bad=deepcopy(obj)
        bad["channel_properties"]["account_number"]="87654321"
        self.p.ingest(self.f._token,bad)
        self.assertEqual(w.funds()["committed"],300)
        obj["status"]="FAILED"
        self.p.ingest(self.f._token,obj)
        w.cycle()
        self.assertEqual(w.funds()["committed"],300)
        self.assertEqual(w.funds()["payouts"],0)
        # Separate provider-fault fixture: a completed original has an inbound, linked return.
        with tempfile.TemporaryDirectory() as tmp:
            v=World(tmp)
            v.collect()
            v.recon.run()
            req,item=v.payout()
            v.cycle()
            v.remote.settle(item["id"],7)
            v.pay.ingest(v.remote._token,v.remote.objects[item["id"]])
            v.cycle()
            ref=v.remote.posting(item["id"],"REFUND",300,suffix="return")
            v.remote.rows[ref]["cashflow"]="MONEY_IN"
            v.remote.objects[item["id"]]["status"]="REVERSED"
            v.recon.run(full=True)
            with v.db.transaction() as c:
                f=c.execute("SELECT * FROM findings WHERE kind='linked provider correction'").fetchone()
                intent=c.execute("SELECT * FROM intents WHERE id=?",(item["id"],)).fetchone()
                sig=v.recon.correction_terms(c,intent,json.loads(f["evidence"])[1])["digest"]
            v.recon.correction("alice",f["id"],sig)
            v.recon.correction("cara",f["id"],sig)
            self.assertEqual(v.funds()["balance"],1993)
            self.assertEqual(v.s.request_detail("bob",req)["status"],"reversed")

    def test_test_only_wire_contract(self):
        for key in ("production","xnd_production_never_send_this","",None):
            with self.assertRaises(ValueError):
                Xendit(key,"business","fixture-callback-token")
        calls=[]
        p=Xendit("xnd_development_offline_contract","business","fixture-callback-token",transport=lambda *args:calls.append(args) or {})
        i={"id":"cs-synthetic","amount":100,"kind":"payout"}
        p.send(i,{"account_number":"123456","account_holder_name":"Test"})
        self.assertEqual(calls[-1][1],"/v2/payouts")
        self.assertEqual(calls[-1][4]["Idempotency-key"],i["id"])
        p.send(i|{"kind":"collection"},None)
        self.assertEqual(calls[-1][3]["payment_methods"],["BCA"])
        p.statement(10,20,"txn-page-1")
        self.assertEqual(calls[-1][2]["updated[gte]"],iso(10))
