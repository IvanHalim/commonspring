import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from commonspring.domain import DomainError
from commonspring.provider import iso
from commonspring.release_api import FeeImport
from commonspring.worker import tick
from scripts.cost_model import DEFAULT,estimate,reports
from .provider_fixture import World


class OperatingTests(unittest.TestCase):
    def test_fee_allocation_exact_match_two_stewards_and_no_cross_funding(self):
        with tempfile.TemporaryDirectory() as t:
            w=World(t)
            w.pay.daily_fee_hold=25
            i=w.collect(1000)
            self.assertEqual(w.funds()["unbilled_fee_hold"],25)
            self.assertEqual(w.funds()["available"],875)
            obj=dict(id="daily-fee",type="OTHER",currency="IDR",business_id=w.remote.account,cashflow="MONEY_OUT",status="SUCCESS",
                    settlement_status="SETTLED",updated=iso(w.clock()),created=iso(w.clock()),amount=25,reference_id="daily",fee={"xendit_fee":0})
            w.remote.rows[obj["id"]]=obj
            data=FeeImport(report="synthetic-billing-01",external_id=obj["id"],lines=[dict(intent=i,amount=25)])
            with self.assertRaises(DomainError):
                w.recon.import_fee("bob",data)
            with self.assertRaises(DomainError):
                w.recon.import_fee("alice",FeeImport(report="bad",external_id=obj["id"],lines=[dict(intent=i,amount=24)]))
            key=w.recon.import_fee("alice",data)["digest"]
            self.assertEqual(w.recon.sign_fee("alice",w.cid,obj["id"],key)["state"],"awaiting approvals")
            self.assertEqual(w.funds()["balance"],1000)
            self.assertEqual(w.recon.sign_fee("cara",w.cid,obj["id"],key)["state"],"posted")
            w.recon.sign_fee("cara",w.cid,obj["id"],key)
            self.assertEqual(w.funds()["balance"],975)
            self.assertEqual(w.funds()["unbilled_fee_hold"],0)
            self.assertEqual(w.funds()["available"],875)
            self.assertEqual(w.recon.run()["state"],"matched")
            self.assertEqual(w.s.participation("bob")["count"],1)

    def test_stale_or_overloaded_blocks_outbound_but_income_processed(self):
        with tempfile.TemporaryDirectory() as t:
            w=World(t)
            w.collect()
            w.recon.run()
            w.clock.advance(86401)
            req,i=w.payout()
            w.cycle()
            self.assertNotIn(i["id"],w.remote.objects)
            second=w.collect(100,ref="incoming-during-hold")
            self.assertEqual(w.funds()["balance"],2100)
            with w.db.transaction(True) as c:
                w.pay.backlog_limit=1
                c.execute("INSERT INTO inbox VALUES('synthetic-burst',?,?,'queued',?,'status notification')",(second,w.clock(),w.clock()+60))
                self.assertFalse(w.pay._open(c,w.cid))
            w.recon.run(full=True)
            with w.db.transaction() as c:
                self.assertFalse(w.pay._open(c,w.cid))
            w.pay.backlog_limit=2
            w.clock.advance(61)
            tick(w.s,w.pay,w.recon)
            self.assertEqual(w.remote.sends,3)
            with w.db.transaction() as c:
                self.assertEqual(c.execute("SELECT state FROM inbox WHERE id='synthetic-burst'").fetchone()[0],"processed")

    def test_partial_page_checkpoint_and_wrong_provider_amount(self):
        with tempfile.TemporaryDirectory() as t:
            w=World(t)
            ref=w.collect()
            item=next(iter(w.remote.rows.values()))
            for k in range(102):
                key="outside-"+str(k)
                w.remote.rows[key]=item|{"id":key,"reference_id":key}
            first=w.recon.run(pages=1)
            self.assertEqual(first["state"],"scanning")
            self.assertFalse(first["complete"])
            final=w.recon.run(pages=1)
            self.assertEqual((first["id"],final["seen"],final["complete"]),(final["id"],103,1))
            item["amount"]+=1
            w.recon.run(full=True)
            with w.db.transaction() as c:
                self.assertTrue(c.execute("SELECT 1 FROM findings WHERE kind='statement details disagree'").fetchone())
            self.assertEqual(w.funds()["balance"],2000)

    def test_cost_minimum_tax_distribution_and_growth(self):
        cfg=json.loads(DEFAULT.read_text())
        # Isolate the original rail tariff from the new per-member account charge.
        self.assertEqual(estimate(cfg,{"active":1,"contributions_per_member":0,"payouts_per_circle":0})["provider_idr"],888000)
        cfg["assumptions"]["member_account_idr"]=0
        zero=estimate(cfg,{"active":1,"contributions_per_member":0,"payouts_per_circle":0})
        self.assertEqual(zero["provider_idr"],0)
        single={"active":1,"contributions_per_member":1,"payouts_per_circle":0,"refund_rate":0,"assumed_fee_tax":0}
        once=estimate(cfg,single)
        self.assertEqual(once["provider_idr"],800000)
        first=estimate(cfg,single|{"first_month":True})
        self.assertEqual(first["provider_idr"],13000)
        small=estimate(cfg,single|{"first_month":True,"size_mix":[[1,1.0]]})
        self.assertEqual(small["payment_pct"],1300000.)
        self.assertTrue(all(v["increment_100_active_idr"]>0 and v["steward_hours"]>0 for _,v in reports(cfg)))
