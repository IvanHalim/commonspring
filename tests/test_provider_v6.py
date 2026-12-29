"""Disconnected provider readback, claims and exact source returns on policy 6."""
from unittest.mock import patch
from commonspring import fair, independent, money, support, terms
from commonspring.domain import DomainError
from . import test_money
from .fair_fixture import FairCase, DAY, month
from .support import PASSWORD_HASH


class Disconnected(test_money.MoneySetup):
    mode = "fixture"
    correct = test_money.MoneyProvider.correct
    destination = test_money.MoneyProvider.destination

    def setUp(self):
        super().setUp()
        w = self.w
        w.ballot("appoint", target="bob")
        w.clock.value = month(2)
        with w.db.transaction(True) as c:
            for user in FairCase.staff:
                c.execute("INSERT INTO users VALUES(?,?,?,?,?)",
                          (user,user,user+"@example.test",PASSWORD_HASH,w.clock()))
            independent.configure(c, w.cid, *FairCase.staff, w.clock())
            self.key = terms.create(c, "alice", w.cid, terms.Draft(
                policy_version=6, ends=terms.anniversary(w.clock()), voting_hours=1, opt_out_hours=1), w.clock())
            terms.act(c, "alice", self.key, "finalize", 1, w.clock())
            for u in w.members:
                terms.act(c,u,self.key,"accept",1,w.clock(),exposure=500000)
            terms.act(c,"alice",self.key,"activate",1,w.clock())
        for u in w.members:
            self.deposit(u,100000)
        w.clock.value = month(5)
        self.destination()
        self.n = self.request(400000, grant=400000, minimum=100000)
        independent.decide(self.s,"primary",self.n,independent.Decision(
            result="approve", reason="Checked the underlying provider and expense."))
        self.vote(self.n,"dan")
        w.clock.advance(7200)
        self.assertEqual(w.recon.run(full=True)["state"],"matched")

    def offer(self):
        return support.page(self.s,"dan",self.key)["items"][0]["offer"]

    def order(self):
        money.respond(self.s, "dan", self.n, self.offer()["digest"], True)
        o = money.finalize(self.s, self.pay, "dan", self.n)
        for signer in ("bob","cara"):
            money.sign(self.s,self.pay,signer,o["id"],o["digest"])
        return o

    def check(self, pending, paid, state):
        with self.w.db.transaction() as c:
            self.assertEqual(fair.usage(c,terms._term(c,self.key),"dan"), dict(settled=paid,pending=pending))
            self.assertEqual(dict(c.execute("SELECT owner,amount FROM allocations WHERE need=? AND state=?",
                (self.n,state))), dict.fromkeys(set(self.w.members)-{"dan"},25000))
            self.assertEqual(c.execute("SELECT sum(balance) FROM ownership_totals").fetchone()[0],500000-paid)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fair_settlements").fetchone()[0],int(paid>0))

    def exit(self):
        with self.w.db.transaction(True) as c:
            terms.exit_action(c,"dan",self.key,terms.ExitRequest(version=1,basis="ordinary"),self.w.clock())

    def test_lost_response_exit_and_late_readback_then_partial_return(self):
        w = self.w
        o = self.order()
        w.remote.lose_response=True
        w.cycle()
        self.check(100000,0,"uncertain")
        self.exit()
        w.clock.advance(15*DAY)
        self.assertEqual(self.funds("dan")["available"],100000)
        self.assertFalse(self.funds("dan")["payments"][0]["can_sign"])
        self.check(100000,0,"uncertain")
        self.confirm(o["intent"])
        self.check(0,100000,"paid")
        self.correct(o["intent"],40000,incoming=True)
        self.check(0,60000,"paid")
        self.assertEqual(w.remote.sends,6)
        for owner in set(w.members)-{"dan"}:
            self.assertEqual(self.funds(owner)["total"],85000)

    def test_crash_after_dispatch_claim_only_looks_up_original(self):
        w = self.w
        o = self.order()
        with patch.object(w.remote,"send",side_effect=SystemExit("simulated crash")):
            with self.assertRaises(SystemExit):
                self.pay.work()
        with w.db.transaction() as c:
            self.assertTrue(c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (o["id"],)).fetchone())
        self.exit()
        for _ in range(2):
            w.clock.advance(3601)
            w.cycle()
        self.check(100000,0,"uncertain")
        self.assertEqual(w.remote.sends,5)

    def test_failure_clears_source_claims_once(self):
        self.w.remote.fail_owner="eve"
        self.order()
        for _ in range(2):
            self.w.cycle()
            self.check(0,0,"released")
        self.assertEqual(self.w.remote.sends,5)

    def test_exit_before_worker_claim_wins(self):
        self.order()
        self.exit()
        self.w.cycle()
        self.check(0,0,"released")
        self.assertEqual(self.w.remote.sends,5)

    def test_change_after_confirmation_needs_new_consent_same_deadline(self):
        first = self.offer()
        money.respond(self.s,"dan",self.n,first["digest"],True)
        self.w.clock.advance(300)
        self.destination()
        latest = self.offer()
        self.assertNotEqual(latest["digest"],first["digest"])
        self.assertEqual(latest["deadline"],first["deadline"])
        with self.assertRaises(DomainError):
            money.finalize(self.s,self.pay,"dan",self.n)
        self.order()
        self.destination()
        self.w.cycle()
        self.assertEqual(self.w.remote.sends,5)
        self.check(100000,0,"finalized")

    def test_conflict_before_parent_claim_requires_a_fresh_review(self):
        w = self.w
        order = self.order()
        original = w.remote.secure_source
        def disclose(expected):
            if not getattr(disclose, "recorded", False):
                independent.declare(self.s, "eve", self.n, "I have a material conflict.")
                disclose.recorded = True
            return original(expected)
        with patch.object(w.remote,"secure_source",side_effect=disclose):
            w.cycle()
        w.cycle()
        self.assertEqual(w.remote.sends,5)
        self.check(0,0,"released")
        with w.db.transaction() as c:
            self.assertFalse(c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (order["id"],)).fetchone())
            self.assertEqual(c.execute("SELECT revoked FROM electorate WHERE need=? AND voter='eve'",
                                       (self.n,)).fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM review_plans WHERE need=?",(self.n,)).fetchone()[0],2)

    def test_revoked_authority_during_provider_queue(self):
        self.order()
        independent.declare(self.s,"bob",self.n,"Material involvement in the proposed payment.")
        self.w.cycle()
        self.assertEqual(self.w.remote.sends,5)
        self.check(100000,0,"finalized")
