"""Real SQLite reservations, dual authorization, and disconnected provider evidence."""
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Barrier

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from commonspring import money, support, terms
from commonspring.app import create_app
from commonspring.db import Database
from commonspring.domain import DomainError, uid
from commonspring.payments import Payments
from commonspring.protection import Protection
from commonspring.recovery import backup, restore
from commonspring.schemas import Vote
from commonspring.services import Service
from .provider_fixture import World
from .support import PASSWORD
from .test_terms import activate


def race(*operations):
    start = Barrier(len(operations))

    def attempt(fn):
        start.wait(10)
        try:
            return fn()
        except DomainError:
            return None
    with ThreadPoolExecutor(len(operations)) as pool:
        return list(pool.map(attempt, operations))


class MoneySetup(unittest.TestCase):
    mode = "simulation"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.w = w = World(self.temp.name, mode=self.mode)
        self.s, self.pay = w.s, w.pay

    def begin(self, arrangement="personal", **params):
        params.setdefault("voting_hours",1)
        params.setdefault("opt_out_hours",1)
        self.key = activate(self.w, circle=self.w.cid, arrangement=arrangement, **params)

    def deposit(self, who, amount, fee=0):
        item = money.deposit(self.s, self.pay, who, self.key, amount, uid())
        if self.mode == "fixture":
            self.w.cycle()
            self.confirm(item["id"], fee)
        return item["id"]

    def confirm(self, ref, fee=0):
        w = self.w
        w.remote.settle(ref, fee)
        for _ in range(3):
            w.pay.ingest(w.remote._token, w.remote.objects[ref])
        w.cycle()

    def funds(self, who="bob"):
        return money.view(self.s, self.pay, who, self.key)

    def apply(self, target, *, own=0, grant=0, minimum=None, who="dan", period="2026-12"):
        return support.open_need(self.s, who, self.key, support.Application(
            category="Housing", period=period, summary="Fictional support example",
            evidence="Synthetic receipt", target=target, minimum=minimum or target,
            own=own, grant_amount=grant, deadline=self.w.clock()+604800))["id"]

    def request(self, *args, **kwargs):
        key = self.apply(*args, **kwargs)
        support.step(self.s, "alice", key, "verify",
                     support.Verification(result="verify", reason="Reviewed synthetic record"))
        return key

    def vote(self, key, applicant):
        for m in self.w.members:
            if m != applicant:
                support.step(self.s, m, key, "vote", Vote(choice="yes"))

    def pledge(self, key, amount, who="bob"):
        return money.pledge(self.s, who, key, amount, uid())

    def authorize(self, order):
        for signer in ("alice", "cara"):
            money.sign(self.s, self.pay, signer, order["id"], order["digest"])

    def pay_request(self, key, who="dan"):
        order = money.finalize(self.s, self.pay, who, key)
        self.authorize(order)
        return order


class MoneyFlows(MoneySetup):
    def test_example_history_receiving_above_deposits_and_partial_minimum(self):
        self.begin()
        item = money.deposit(self.s, self.pay, "bob", self.key, 1_000_000, "demo-deposit")
        self.assertEqual(item, money.deposit(self.s, self.pay, "bob", self.key, 1_000_000, "demo-deposit"))
        with self.assertRaises(DomainError):
            money.deposit(self.s, self.pay, "bob", self.key, 999, "demo-deposit")
        req = self.request(400_000, minimum=300_000)
        self.pledge(req, 300_000)
        self.pledge(req, 0)
        self.assertEqual(self.funds()["available"], 1_000_000)
        self.pledge(req, 299_999)
        with self.assertRaises(DomainError):
            money.finalize(self.s, self.pay, "dan", req)
        self.pledge(req, 300_000)
        order = self.pay_request(req)
        self.assertEqual(money.sign(self.s, self.pay, "cara", order["id"], order["digest"])["state"], "paid")
        self.assertEqual(self.funds("dan")["available"], 0)
        self.assertEqual(self.funds("dan")["payments"][0]["amount"], 300_000)
        own = self.request(200_000, own=200_000, who="bob")
        with self.assertRaises(DomainError):
            self.pledge(own, 0, "dan")
        self.pay_request(own, "bob")
        f = self.funds()
        self.assertEqual((f["available"], f["gifts_paid"], f["withdrawn"]), (500_000, 300_000, 200_000))
        second = self.request(300_000, period="2027-01")
        self.pledge(second, 200_000)
        self.assertEqual(self.funds()["available"], 300_000)
        with self.assertRaises(DomainError):
            self.apply(300_001, own=300_001, who="bob")
        self.assertEqual(self.w.funds()["balance"], 0)
        with self.w.db.transaction(True) as c, self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE ownership_entries SET amount=9999999")

    def test_race_pledges_vs_target_then_private_withdrawal(self):
        self.begin()
        for who in ("bob", "eve"):
            self.deposit(who, 600)
        key = self.request(900)
        result = race(lambda: self.pledge(key, 600), lambda: self.pledge(key, 600, "eve"))
        self.assertEqual(result.count(None), 1)
        winner = "bob" if result[0] else "eve"
        self.assertEqual(self.funds(winner)["available"], 0)
        self.pledge(key, 0, winner)
        result = race(lambda: self.pledge(key, 400), lambda: self.apply(400, own=400, who="bob"))
        self.assertEqual(result.count(None), 1)
        self.assertEqual(self.funds()["available"], 200)

    def test_changed_funding_requires_new_confirmation_and_end_releases_without_worker(self):
        self.begin(ends=self.w.clock()+604800)
        self.deposit("bob", 1_000)
        first = self.request(500, minimum=300)
        second = self.request(500, period="2027-02")
        self.pledge(first, 500)
        self.pledge(first, 350)
        self.pledge(second, 500)
        for amount, version in ((500, 1), (350, 2)):
            with self.assertRaises(DomainError):
                money.finalize(self.s, self.pay, "dan", first, amount=amount, destination_version=version)
        order = money.finalize(self.s, self.pay, "dan", first, amount=350, destination_version=1)
        money.sign(self.s, self.pay, "alice", order["id"], order["digest"])
        self.assertEqual(self.funds()["reserved"], 850)
        self.w.clock.advance(604800)
        f = self.funds()
        self.assertEqual((f["available"], f["reserved"], f["can_settle"]), (1_000, 0, True))
        with self.assertRaises(DomainError):
            money.sign(self.s, self.pay, "cara", order["id"], order["digest"])
        result = race(lambda: money.settle(self.s, self.pay, "bob", self.key, 900, "exit-a"),
                      lambda: money.settle(self.s, self.pay, "bob", self.key, 900, "exit-b"))
        self.assertEqual(result.count(None), 1)
        self.assertEqual(self.funds()["available"], 100)

    def test_shared_floor_competition_and_legacy_isolation(self):
        self.begin("shared", reserve=100)
        self.s.contribute("bob", self.w.cid, 5_000, "historical-gift")
        for person in self.w.members:
            self.deposit(person, 200)
        self.assertEqual(self.funds()["available"], 0)
        self.assertEqual(self.w.funds()["balance"], 5_000)
        with self.assertRaises(DomainError):
            self.apply(100, own=100, who="bob")
        a,b = race(lambda: self.request(500, grant=500),
                   lambda: self.request(500, grant=500, who="eve"))
        f = self.funds()
        self.assertEqual((f["shared_available"], f["shared_reserved"], f["protected"]), (0, 900, 100))
        with self.w.db.transaction() as c:
            totals = [money.breakdown(c, support.get(c,key), "bob")["grant"] for key in (a,b)]
            self.assertEqual(sorted(totals), [400,500])
        self.vote(a, "dan")
        self.vote(b, "eve")
        self.w.clock.advance(7200)
        with self.w.db.transaction(True) as c:
            support.tick(c,self.w.clock())
            self.assertEqual([support.get(c,x)["decision"] for x in (a,b)], ["approved"]*2)
        # Financial sufficiency is distinct from collective approval.
        smaller = (a,b)[totals.index(400)]
        with self.assertRaises(DomainError):
            money.finalize(self.s, self.pay, "dan" if smaller==a else "eve", smaller)

    def test_private_receipts_are_bounded_and_retain_original_split(self):
        self.begin("hybrid", personal_pct=80)
        for amount in range(1000, 1026):
            self.deposit("bob", amount)
        first = self.funds()
        second = money.view(self.s, self.pay, "bob", self.key, 2)
        self.assertTrue(first["more"])
        self.assertFalse(second["more"])
        self.assertEqual([r["amount"] for r in first["receipts"] + second["receipts"]],
                         list(range(1025, 999, -1)))
        self.assertEqual(self.funds("alice")["receipts"], [])
        self.assertEqual(sum(r["personal"] for r in first["receipts"] + second["receipts"]),
                         first["available"])

    def test_finalization_cancellation_expiry_and_member_exit(self):
        self.begin("hybrid", personal_pct=80)
        self.deposit("bob", 1_001)
        self.assertEqual((self.funds()["available"], self.funds()["shared_total"]), (800, 201))
        key = self.request(400)
        self.pledge(key, 400)
        order = money.finalize(self.s, self.pay, "dan", key)
        with self.assertRaises(DomainError):
            self.pledge(key, 0)
        with self.assertRaises(DomainError):
            money.cancel(self.s, self.pay, "bob", order["id"])
        money.cancel(self.s, self.pay, "dan", order["id"])
        self.assertEqual(self.funds()["available"], 800)
        key = self.request(400, period="2027-01")
        self.pledge(key, 400)
        money.finalize(self.s, self.pay, "dan", key)
        self.w.clock.advance(604800)
        with self.w.db.transaction(True) as c:
            support.tick(c, self.w.clock())
        self.assertEqual(self.funds()["available"], 800)
        key = self.request(400, period="2027-02")
        self.pledge(key, 400)
        self.s.leave("bob", self.w.cid)
        self.assertEqual(self.funds()["available"], 800)
        self.assertTrue(self.funds()["can_settle"])
        order = money.settle(self.s, self.pay, "bob", self.key, 800, "close-out")
        self.authorize(order)
        self.assertEqual(self.funds()["available"], 0)
        self.assertEqual(self.funds("eve")["shared_total"], 201)

    def test_api_requires_recent_proof_and_does_not_disclose_balances(self):
        self.begin()
        self.deposit("bob", 451_237)
        key = self.request(400)
        w = self.w
        w.clock.advance(30)
        with TestClient(create_app(w.db.path, clock=w.clock, key=w.key)) as client:
            url = "/api/needs/" + key + "/pledge"
            user = client.post("/api/login", json=dict(email="bob@example.test", password=PASSWORD,
                code=Protection.code(w.secrets["bob"], w.clock()//30))).json()
            headers = {"X-CSRF-Token": user["csrf_token"]}
            w.clock.advance(301)
            payload = dict(amount=300, reference=uid())
            self.assertEqual(client.post(url, json=payload, headers=headers).status_code, 403)
            self.assertEqual(self.funds()["reserved"], 0)
            proof = client.post("/api/security/step", headers=headers, json=dict(password=PASSWORD,
                code=Protection.code(w.secrets["bob"], w.clock()//30)))
            self.assertEqual(proof.status_code, 200)
            self.assertEqual(client.post(url, json=payload, headers=headers).status_code, 200)
            client.post("/api/login", json=dict(email="eve@example.test", password=PASSWORD))
            response = client.get("/api/terms/" + self.key + "/money")
            self.assertEqual(response.json()["available"], 0)
            self.assertNotIn("451237", response.text)
            self.assertNotIn("451237", client.get("/api/circles/" + w.cid).text)

    def test_replacement_credentials_and_stale_signature(self):
        self.begin()
        self.deposit("bob", 1000)
        key = self.request(400)
        self.pledge(key, 400)
        order = money.finalize(self.s, self.pay, "dan", key)
        with self.assertRaises(DomainError):
            money.sign(self.s, self.pay, "alice", order["id"], "0"*64)
        money.sign(self.s, self.pay, "alice", order["id"], order["digest"])
        with self.w.db.transaction(True) as c:
            self.s.protection.invalidate(c, "alice")
        with self.assertRaises(DomainError):
            money.sign(self.s, self.pay, "cara", order["id"], order["digest"])
        self.assertEqual(self.funds()["reserved"], 400)
        self.assertEqual(self.funds("dan")["payments"][0]["state"], "stale")


class MoneyProvider(MoneySetup):
    mode = "fixture"

    def destination(self, who="dan"):
        d = self.pay.destination(who, self.w.cid, "12345678", "Synthetic member")
        self.pay.review_destination("cara", self.w.cid, d["id"])

    def correct(self, ref, amount, suffix="refund", incoming=False):
        w = self.w
        rid = w.remote.posting(ref, "REFUND", amount, suffix=suffix)
        if incoming:
            w.remote.rows[rid]["cashflow"] = "MONEY_IN"
            w.remote.objects[ref]["status"] = "REVERSED"
        w.recon.run(full=True)
        with w.db.transaction() as c:
            f = c.execute("""SELECT * FROM findings WHERE intent=? AND kind='linked provider correction'
                          ORDER BY rowid DESC LIMIT 1""", (ref,)).fetchone()
            i = c.execute("SELECT * FROM intents WHERE id=?", (ref,)).fetchone()
            sig = w.recon.correction_terms(c, i, json.loads(f["evidence"])[1])["digest"]
        w.recon.correction("alice", f["id"], sig)
        w.recon.correction("cara", f["id"], sig)
        w.recon.correction("cara", f["id"], sig)

    def test_pending_forged_duplicate_reversed_and_hybrid_refund(self):
        self.begin("hybrid", personal_pct=80)
        ref = money.deposit(self.s, self.pay, "bob", self.key, 1_011, uid())["id"]
        self.w.cycle()
        with self.assertRaises(DomainError):
            self.pay.ingest("forged", self.w.remote.objects[ref])
        self.assertEqual(self.funds()["pending"], 1_011)
        self.assertEqual(self.w.s.participation("bob")["count"], 0)
        key = self.request(400)
        with self.assertRaises(DomainError):
            self.pledge(key, 400)
        self.confirm(ref, 10)
        f = self.funds()
        self.assertEqual((f["available"], f["shared_total"]), (800, 201))
        self.assertEqual(self.w.funds()["balance"], 0)
        self.assertEqual(self.w.recon.run(full=True)["state"], "matched")
        # Other cash keeps the fixture account positive after a full refund
        # with a retained fee. That shortfall must not debit the other circle.
        other = self.w.circle()
        self.w.collect(50, member="eve", circle=other, ref="other-circle")
        self.correct(ref, 500)
        f = self.funds()
        self.assertEqual((f["available"], f["shared_total"]), (400, 101))
        self.correct(ref, 511, "final")
        self.assertEqual(self.w.s.participation("bob")["count"], 0)
        self.assertEqual(self.funds()["shared_total"], 0)
        self.assertTrue(self.funds()["blocked"])  # unallocated retained collection fee
        self.assertEqual(self.w.funds(other)["balance"], 50)

    def test_unsent_invoice_expires_and_fee_allowance_needs_new_terms(self):
        self.begin()
        self.deposit("bob", 1000)
        key = self.request(1000)
        self.pledge(key, 1000)
        self.destination()
        money.deposit(self.s, self.pay, "bob", self.key, 300, uid())
        self.pay.daily_fee_hold = 5000
        self.assertFalse(self.funds()["payout_supported"])
        with self.assertRaises(DomainError):
            money.finalize(self.s, self.pay, "dan", key)
        self.s.leave("bob", self.w.cid)
        self.w.cycle()
        self.assertEqual(self.w.remote.sends, 1)
        self.assertEqual(self.funds()["pending"], 0)
        self.assertEqual(self.funds()["available"], 1000)

    def test_hybrid_three_sources_lost_response_replay_and_linked_return(self):
        self.begin("hybrid", personal_pct=80)
        self.deposit("bob", 2_000)
        self.deposit("dan", 1_000)
        for member in ("alice","cara","eve"):
            self.deposit(member, 500)
        self.destination()
        self.assertEqual(self.w.recon.run()["state"], "matched")
        n = self.request(1_200, own=300, grant=500)
        self.vote(n, "dan")
        self.pledge(n, 400)
        self.w.clock.advance(7200)
        support.step(self.s, "alice", n, "close")
        order = self.pay_request(n)
        self.w.remote.lose_response = True
        self.w.cycle()
        self.assertEqual(self.funds()["history"][0]["state"], "uncertain")
        self.assertEqual(self.funds()["reserved"], 400)
        with self.assertRaises(DomainError):
            money.cancel(self.s, self.pay, "dan", order["id"])
        self.w.clock.advance(180)
        self.confirm(order["intent"])
        f = self.funds()
        self.assertEqual((f["available"], f["gifts_paid"], f["shared_total"]), (1200, 400, 400))
        self.assertEqual(self.funds("dan")["available"], 500)
        self.assertEqual(self.w.recon.run(full=True)["state"], "matched")
        self.assertEqual(self.w.remote.sends, 6)
        self.correct(order["intent"], 300, "part", incoming=True)
        self.assertEqual(self.funds()["gifts_paid"], 300)
        self.correct(order["intent"], 900, "rest", incoming=True)
        self.assertEqual(self.funds()["gifts_paid"], 0)
        self.assertEqual(self.funds()["available"], 1600)
        self.assertEqual(self.funds()["shared_total"], 900)
        self.assertEqual(self.funds("dan")["available"], 800)
        self.assertEqual(self.funds("dan")["payments"][0]["state"], "reversed")

    def test_changed_destination_and_hold_rechecked_at_dispatch(self):
        self.begin()
        self.deposit("bob", 500)
        self.destination()
        self.w.recon.run()
        n = self.request(500)
        self.pledge(n, 500)
        order = self.pay_request(n)
        with self.w.db.transaction(True) as c:
            c.execute("UPDATE needs SET held=1 WHERE id=?", (n,))
        self.w.cycle()
        self.assertEqual(self.w.remote.sends, 1)
        self.assertEqual(self.funds()["reserved"], 500)
        with self.w.db.transaction(True) as c:
            c.execute("UPDATE needs SET held=0 WHERE id=?", (n,))
        self.destination()
        self.w.clock.advance(120)
        self.w.cycle()
        self.assertEqual(self.w.remote.sends, 1)
        self.assertEqual(self.funds("dan")["payments"][0]["state"], "stale")
        money.cancel(self.s, self.pay, "dan", order["id"])
        self.assertEqual(self.funds()["available"], 500)

    def test_cancel_and_worker_claim_have_one_winner(self):
        self.begin()
        self.deposit("bob", 500)
        self.destination()
        self.w.recon.run()
        n = self.request(500)
        self.pledge(n, 500)
        order = self.pay_request(n)
        cancelled, claimed = race(lambda: money.cancel(self.s, self.pay, "dan", order["id"]),
                                  self.pay.work)
        self.assertNotEqual(bool(cancelled), bool(claimed))
        if cancelled:
            self.assertEqual(self.w.remote.sends, 1)
        else:
            self.assertEqual(self.w.remote.sends, 2)
            self.assertEqual(self.funds()["reserved"], 500)
            obj = self.w.remote.objects[order["intent"]]
            obj["status"] = "FAILED"
            for _ in range(2):
                self.pay.ingest(self.w.remote._token, obj)
            self.w.cycle()
        self.assertEqual(self.funds()["available"], 500)
        self.assertEqual(self.funds()["gifts_paid"], 0)

    def test_unexpected_payout_fee_blocks_without_silent_debit(self):
        self.begin()
        self.deposit("bob", 500)
        self.deposit("eve", 1200)
        self.destination()
        self.w.recon.run()
        n = self.request(500)
        self.pledge(n, 500)
        order = self.pay_request(n)
        self.w.cycle()
        self.confirm(order["intent"], fee=7)
        self.assertEqual(self.funds()["gifts_paid"], 500)
        self.assertEqual(self.funds("eve")["balance"], 1200)
        self.assertTrue(self.funds("eve")["blocked"])
        self.assertEqual(self.w.recon.run(full=True)["state"], "review")
        with self.assertRaises(DomainError):
            self.apply(100, own=100, who="eve")

    def test_late_settlement_then_reviewed_refund_retains_personal_claim(self):
        w = self.w
        w.clock.value = int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp())
        self.begin(monthly=100)
        for month in range(1, 12):
            w.clock.value = int(datetime(2027, month, 1, tzinfo=timezone.utc).timestamp())
            self.deposit("bob", 100)
        w.clock.value = int(datetime(2027, 12, 31, tzinfo=timezone.utc).timestamp())
        ref = money.deposit(self.s, self.pay, "bob", self.key, 100, uid())["id"]
        w.cycle()
        w.remote.settle(ref)
        w.clock.advance(86400)
        self.assertEqual(self.funds()["available"],1100)
        self.pay.ingest(w.remote._token, w.remote.objects[ref])
        w.cycle()
        self.assertEqual(self.funds()["available"],1200)
        self.correct(ref, 1)
        # Independent operator review is still pending. The owner's recorded
        # personal claim remains visible, without authorizing another payout.
        self.assertTrue(self.funds()["blocked"])
        self.assertFalse(self.funds()["can_settle"])
        self.assertEqual(self.funds()["available"], 1199)

    def test_snapshot_before_send_cannot_release_or_duplicate_payment(self):
        self.begin()
        self.deposit("bob", 1_000)
        self.destination()
        self.w.recon.run()
        n = self.request(500)
        self.pledge(n, 500)
        order = self.pay_request(n)
        path = Path(self.temp.name)
        key = Fernet.generate_key()
        backup(self.w.db.path, path/"protected", key)
        self.w.cycle()
        self.confirm(order["intent"])
        restore(path/"protected", path/"restored", key, self.w.clock())
        db = Database(path/"restored", "fixture", self.w.remote.account)
        db.initialize()
        service = Service(db, self.w.clock)
        pay = Payments(service, self.w.remote, Protection(service, self.w.key))
        pay.work()
        self.assertEqual(self.w.remote.sends, 2)
        with self.assertRaises(DomainError):
            money.cancel(service, pay, "dan", order["id"])
        frozen = money.view(service, pay, "bob", self.key)
        self.assertTrue(frozen["restored"] and frozen["blocked"])
        self.assertEqual((frozen["available"], frozen["reserved"]), (0, 500))
        self.assertEqual(self.funds()["gifts_paid"], 500)
