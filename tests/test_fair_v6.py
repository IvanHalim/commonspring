"""Acceptance examples for equal shares, tiered aid and recipient consent."""
import json
import sqlite3
from commonspring import fair, money, participation, support, terms
from commonspring.domain import DomainError
from commonspring.schemas import Decision, Vote
from .fair_fixture import FairCase, DAY, month
from .support import PASSWORD_HASH
from .test_support_v4 import race
from .test_terms import activate


class FairFunding(FairCase):
    def usage(self, who="bob"):
        with self.db.transaction() as c:
            return fair.usage(c, terms._term(c, self.key), who)

    def allocations(self, key, state="reserved"):
        with self.db.transaction() as c:
            return dict(c.execute("SELECT owner,amount FROM allocations WHERE need=? AND state=? AND kind='grant'",
                                  (key, state)))

    def check_plan(self, key, share, gap, requester="bob"):
        data = self.item(key, requester)
        owners = set(self.users)-{requester}
        self.assertEqual(self.allocations(key), dict.fromkeys(owners, share))
        self.assertEqual((data["common_share"], data["funding_count"], data["breakdown"]["recipient_share"]),
                         (share, len(owners), 0))
        self.assertEqual(data["breakdown"]["remaining"], gap)
        self.assertEqual(self.usage(requester), dict(pending=len(owners)*share, settled=0))
        with self.db.transaction() as c:
            plan = json.loads(c.execute("SELECT snapshot FROM fair_plans WHERE need=?", (key,)).fetchone()[0])
            self.assertEqual(set(plan["roster"]), owners)
            self.assertEqual(plan["gap"], gap)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM need_events WHERE need=? AND event='equal shares reserved'",
                                       (key,)).fetchone()[0], 1)
        self.assert_domain(409, lambda: self.verify(key))

    def balances(self, amounts, legacy=False, **kwargs):
        if len(amounts) == 4:
            self.svc.leave(self.users.pop(), self.circle)
        if legacy:
            self.key = activate(self)
        else:
            self.start(monthly=0, **kwargs)
        for u, a in zip(self.users, amounts, strict=True):
            if a:
                money.deposit(self.svc, self.pay, u, self.key, a, "initial-funds")
        self.clock.value = month(10)

    def test_legacy_clipping(self):
        self.balances([100000, 50000, 50000, 50000], legacy=True)
        n = self.apply(250000)
        self.verify(n)
        self.assertEqual(self.allocations(n), dict(alice=62500, bob=50000, cara=50000, dan=50000))
        self.assertEqual(self.item(n)["breakdown"]["total"], 212500)

    def test_high_balance_requester(self):
        self.balances([50000, 100000, 50000, 50000])
        key = self.apply(250000)
        self.verify(key)
        self.check_plan(key, 50000, 100000)

    def test_low_balance_requester(self):
        self.balances([100000, 50000, 50000, 50000])
        key = self.apply(250000)
        self.verify(key)
        self.check_plan(key, 50000, 100000)

    def test_four_funders_and_fifth_requester(self):
        self.balances([100000, 0, 50000, 50000, 50000])
        key = self.apply(250000)
        self.review(key)
        self.approve(key)
        self.check_plan(key, 50000, 50000)
        self.payout(key)
        self.assertEqual(money.view(self.svc, self.pay, "alice", self.key)["committed"], 50000)
        self.assertEqual(self.usage(), dict(pending=0, settled=200000))

    def test_zero_balance_requester_and_single_exemption(self):
        self.balances([100000, 0, 50000, 50000])
        key = self.apply(250000)
        self.review(key)
        self.verify(key)
        self.check_plan(key, 50000, 100000)
        for _ in range(2):
            support.step(self.svc, "cara", key, "opt-out")
        self.assertEqual(self.allocations(key), {"alice": 50000, "dan": 50000})
        self.assertEqual(self.usage()["pending"], 100000)
        for who in ("alice", "cara", "dan"):
            support.step(self.svc, who, key, "vote", Vote(choice="yes"))
        self.clock.advance(9*DAY)
        self.payout(key)
        money.deposit(self.svc, self.pay, "dan", self.key, 50000, "new-commitment")
        second = self.apply(100000, minimum=1, period="2027-06")
        self.verify(second)
        self.assert_domain(403, lambda: support.step(self.svc, "cara", second, "opt-out"))
        self.leave_term("cara")
        self.assertEqual(self.allocations(second), {"alice": 33333, "dan": 33333})
        self.assertEqual(self.item(second)["electorate"], 3)

    def exempt_one(self, pause):
        self.balances([100000,50000,50000,50000])
        n = self.apply(250000)
        self.review(n)
        self.verify(n)
        self.check_plan(n,50000,100000)
        if pause:
            with self.db.transaction(True) as c:
                case = participation.change(c, "cara", self.key, terms.Pause(
                    version=1,reason="Synthetic hardship"), self.clock(), self.svc.protection)["id"]
            self.svc.case_step("primary",case,"acknowledge",None)
            self.svc.case_step("primary",case,"decide",Decision(
                remedy="allow_relief",body="Synthetic pause request independently checked."))
        else:
            self.leave_term("cara")
        for _ in range(2):
            item = self.item(n)
            self.assertEqual((item["electorate"],item["required_yes"],item["breakdown"]["remaining"]),
                             (3,3,150000))
            self.assertEqual(self.allocations(n), dict(alice=50000,dan=50000))
            self.assertEqual(self.allocations(n,"released"), dict(cara=50000))
            self.assertEqual(self.usage(),dict(pending=100000,settled=0))
            with self.db.transaction() as c:
                self.assertEqual(c.execute("""SELECT COUNT(*) FROM need_events
                    WHERE need=? AND event='tentative source released'""",(n,)).fetchone()[0],1)

    def test_three_exact_shares_funding_pause(self):
        self.exempt_one(True)

    def test_three_exact_shares_departure(self):
        self.exempt_one(False)

    def test_zero_funder_no_hidden_exclusion_and_preview(self):
        self.balances([100000, 50000, 50000, 0])
        key = self.apply(250000)
        args = support.Preview(target=250000, grant_amount=250000, minimum=100000)
        data = support.preview(self.svc, "bob", self.key, args)
        self.assertEqual((data["funding_count"], data["gap"], data["required_yes"]), (3, 250000, 3))
        self.assertIn("reviewed pause", self.assert_domain(409, lambda: self.verify(key)))
        self.assertFalse(self.allocations(key))
        money.deposit(self.svc, self.pay, "dan", self.key, 50000, "fixed-source")
        self.verify(key)
        self.check_plan(key, 50000, 100000)

    def test_no_funders_and_no_voters(self):
        self.start(monthly=0)
        self.clock.value = month(4)
        key = self.apply()
        for u in set(self.users)-{"bob"}:
            self.leave_term(u)
        self.assertEqual(support.preview(self.svc, "bob", self.key,
            support.Preview(target=100000, grant_amount=100000, minimum=1))["common_share"], 0)
        self.assertFalse(self.allocations(key))

    def test_odd_rupiah_untouched(self):
        self.balances([100000, 50000, 50000, 50000])
        key = self.apply(100000, 99999)
        self.verify(key)
        self.check_plan(key, 33333, 1)

    def test_three_funders_cap_leaves_one(self):
        self.svc.leave(self.users.pop(), self.circle)
        self.start()
        self.fund()
        key = self.apply(minimum=99999)
        self.verify(key)
        self.check_plan(key, 33333, 300001)
        self.assertEqual(support.page(self.svc, "bob", self.key)["aid"]["remaining"], 1)

    def test_five_after_one_month_emergency_once(self):
        self.start()
        self.fund(1)
        self.assert_domain(409, self.apply)
        self.assertEqual(self.usage(), dict(pending=0, settled=0))
        n = self.apply(urgent=True)
        self.assert_domain(409, lambda: self.verify(n))
        self.review(n)
        self.approve(n)
        self.check_plan(n, 25000, 300000)
        self.payout(n)
        new = self.apply(urgent=True, period="2027-04")
        self.review(new)
        self.assert_domain(409, lambda: self.verify(new))
        self.assertEqual(self.usage(), dict(pending=0, settled=100000))

    def test_five_immediate_exit(self):
        self.start()
        self.fund()
        key = self.apply()
        self.review(key)
        self.approve(key)
        self.check_plan(key, 25000, 300000)
        order = self.payout(key)
        self.assertEqual(money.finalize(self.svc, self.pay, "bob", key)["id"], order["id"])
        self.leave_term()
        self.clock.advance(14*DAY)
        self.assertEqual(money.view(self.svc, self.pay, "bob", self.key)["available"], 300000)
        self.assertEqual(self.allocations(key, "paid"), dict.fromkeys(set(self.users)-{"bob"}, 25000))
        self.assertEqual(self.usage(), dict(pending=0, settled=100000))
        self.assert_domain(404, lambda: support.page(self.svc, "bob", self.key))
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fair_settlements").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT SUM(balance) FROM ownership_totals").fetchone()[0], 1400000)
            self.assertFalse(c.execute("SELECT 1 FROM missed_episodes").fetchone())

    def test_five_stay_through_month_nine(self):
        self.start()
        self.fund()
        key = self.apply()
        self.review(key)
        self.approve(key)
        self.payout(key)
        for expected in (100000, 300000):
            self.fund(3)
            aid = support.page(self.svc, "bob", self.key)["aid"]
            self.assertEqual((aid["remaining"], aid["settled"], aid["pending"]), (expected,100000,0))

    def test_budget_per_request_controls_the_five_person_case(self):
        self.start(exposure=100000)
        self.fund()
        key = self.apply(minimum=80000)
        self.review(key)
        self.approve(key)
        self.check_plan(key, 20000, 320000)
        self.assertEqual(self.payout(key)["amount"], 80000)

    def test_payable_offer_waits_for_distinct_signers(self):
        self.start()
        self.fund()
        n = self.apply(minimum=50000)
        self.review(n)
        self.approve(n)
        self.leave_term("dan")
        item = self.item(n)
        self.assertIn("approvers", item["blocker"])
        self.assertIsNone(item["offer"])
        self.assertEqual(self.usage(),dict(settled=0,pending=75000))
        self.appoint("eve", "cara")
        self.assertEqual(self.item(n)["offer"]["amount"],75000)

    def test_five_full_minimum_and_separate_gift(self):
        self.start()
        self.fund()
        n = self.apply(minimum=400000)
        self.review(n)
        self.approve(n)
        self.assertIsNone(self.item(n)["offer"])
        self.assert_domain(409, lambda: money.finalize(self.svc, self.pay, "bob", n))
        self.assert_domain(409, lambda: money.pledge(self.svc,"eve",n,300000,"not-free"))
        money.deposit(self.svc, self.pay, "eve", self.key, 300000, "free-wallet", top_up=True)
        money.pledge(self.svc, "eve", n, 300000, "extra-aid")
        old = self.item(n)["offer"]
        self.confirm(n)
        money.pledge(self.svc, "eve", n, 0, "no-extra")
        self.assertIsNone(self.item(n)["offer"])
        money.pledge(self.svc, "eve", n, 300000, "new-extra")
        self.assertNotEqual(old["digest"], self.item(n)["offer"]["digest"])
        self.assert_domain(409, lambda: money.finalize(self.svc, self.pay, "bob", n))
        self.assertEqual(self.payout(n)["amount"], 400000)
        self.assertEqual(self.usage(), dict(pending=0, settled=100000))
        self.assertEqual(money.view(self.svc,self.pay,"eve",self.key)["gifts_paid"],300000)

    def test_restriction_releases_both_tentative_gift_and_assessment(self):
        self.start()
        self.fund()
        for who in set(self.users)-{"eve"}:
            money.deposit(self.svc, self.pay, who, self.key, 100000, "paid-april")
        self.clock.value = month(5)+4*DAY
        n = self.apply(minimum=120000)
        self.review(n)
        self.approve(n)
        money.deposit(self.svc, self.pay, "eve", self.key, 60000, "free-wallet", top_up=True)
        money.pledge(self.svc, "eve", n, 60000, "separate-gift")
        before = self.item(n)["offer"]
        self.assertEqual(before["amount"],160000)
        self.clock.advance(DAY)
        for _ in range(2):
            item = self.item(n)
            self.assertEqual(item["breakdown"]["total"],75000)
            self.assertIsNone(item["offer"])
            self.assertEqual(self.usage(),dict(settled=0,pending=75000))
            self.assertEqual(self.allocations(n),dict(alice=25000,cara=25000,dan=25000))
            self.assert_domain(409,lambda: money.respond(self.svc,"bob",n,before["digest"],True))
            with self.db.transaction() as c:
                self.assertEqual(dict(c.execute("""SELECT kind,amount FROM allocations
                    WHERE need=? AND owner='eve' AND state='released'""",(n,))),dict(grant=25000,gift=60000))
                self.assertEqual(c.execute("""SELECT COUNT(*) FROM need_events
                    WHERE need=? AND event='tentative source released'""",(n,)).fetchone()[0],2)

    def test_ten_members_cannot_pass_with_five_allies(self):
        for index in range(5):
            u = f"member{index}"
            with self.db.transaction(True) as c:
                c.execute("INSERT INTO users VALUES(?,?,?,?,?)", (u,u,u+"@example.test",PASSWORD_HASH,self.clock()))
            self.svc.join(u,self.svc.create_invite("alice",self.circle)["token"],2)
            self.users.append(u)
        self.start(monthly=0)
        self.fund(1)
        self.clock.value = month(4)
        for index, choices in enumerate((["yes"]*5, ["yes"]*5+["no"]*4, ["yes"]*6+["abstain"]*3, ["yes"]*7)):
            n = self.apply(90000, 90000, period=f"2027-0{index+1}")
            self.verify(n)
            for user, choice in zip(sorted(set(self.users)-{"bob"}), choices):
                support.step(self.svc, user, n, "vote", Vote(choice=choice))
            self.clock.advance(9*DAY)
            item = self.item(n)
            self.assertEqual((item["required_yes"], item["electorate"], item["did_not_vote"]), (7,9,9-len(choices)))
            self.assertEqual(item["decision"], "approved" if index==3 else "rejected")
            self.assertEqual(self.usage()["pending"], 90000 if index==3 else 0)
            self.assertEqual(item["abstain"], choices.count("abstain"))

    def test_simultaneous_applications_and_revision_keep_allowance(self):
        self.start()
        self.fund()
        keys = [self.apply(80000, minimum=80000, period=period) for period in ("2027-04","2027-05")]
        self.assertTrue(all(race(*(lambda k=k: self.verify(k) for k in keys))))
        self.assertEqual(sorted(self.item(k)["breakdown"]["total"] for k in keys), [20000,80000])
        self.assertEqual(self.usage(), dict(pending=100000, settled=0))
        smaller = next(k for k in keys if self.item(k)["common_share"]==5000)
        self.assertIsNone(self.item(smaller)["offer"])
        support.step(self.svc, "bob", smaller, "cancel")
        self.assertEqual(self.usage()["pending"], 80000)
        new = self.apply(80000, minimum=20000, period=self.item(smaller)["period"])
        self.verify(new)
        self.assertEqual(self.item(new)["prior"], smaller)
        self.assertEqual(self.usage()["pending"], 100000)
        self.assertEqual(self.usage("eve")["pending"], 0)

    def test_reserve_rolling_term_and_pilot_caps(self):
        self.balances([100000]*5, reserve=430000)
        key = self.apply()
        self.verify(key)
        self.check_plan(key, 17500, 330000)
        support.step(self.svc, "bob", key, "cancel")
        with self.db.transaction(True) as c:
            c.execute("UPDATE pilot_limits SET outgoing=40000")
        key = self.apply()
        self.verify(key)
        self.check_plan(key, 10000, 360000)

    def test_all_pending_count_after_30_days_and_tighter_personal_limit(self):
        self.start(monthly=0, exposure=dict.fromkeys(self.users,500000) | {"dan":100000})
        self.fund(1)
        self.clock.value = month(10)
        for i in range(2):
            n = self.apply(100000, 80000, period=f"2027-0{i+1}", deadline=self.clock()+60*DAY)
            self.review(n)
            self.approve(n)
            self.confirm(n)
            money.finalize(self.svc,self.pay,"bob",n)
        self.clock.advance(31*DAY)
        n = self.apply(100000, 80000, period="2027-08")
        self.assertIn("rolling", self.assert_domain(409, lambda: self.verify(n)))
        self.assertEqual(self.usage()["pending"],160000)


class Offers(FairCase):
    def setUp(self):
        super().setUp()
        self.start()
        self.fund()
        self.key1 = self.apply(minimum=75000)
        self.review(self.key1)
        self.approve(self.key1)
        self.offer = self.item(self.key1)["offer"]

    def answer(self, who="bob", yes=True):
        return money.respond(self.svc, who, self.key1, self.offer["digest"], yes)

    def check_cancelled(self):
        with self.db.transaction(True) as c:
            for _ in range(2):
                support.tick(c,self.clock())
            self.assertEqual(fair.usage(c,terms._term(c,self.key),"bob"),dict(settled=0,pending=0))
            self.assertEqual(c.execute("SELECT count(*) FROM allocations WHERE state='released'").fetchone()[0],4)
            self.assertFalse(c.execute("SELECT 1 FROM fair_settlements").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM incident_history").fetchone())

    def test_wrong_actor_and_decline(self):
        for who in ("alice","primary","eve"):
            self.assert_domain(403,lambda: self.answer(who))
            if who != "primary":
                self.assertIsNone(self.item(self.key1,who)["offer"])
        self.assertEqual(self.answer(yes=False), self.answer(yes=False))
        self.check_cancelled()

    def test_last_tick_timely_then_quiet(self):
        self.clock.value = self.offer["deadline"]-1
        self.answer()
        self.clock.advance(2*DAY)
        self.assert_domain(409, lambda: money.finalize(self.svc,self.pay,"bob",self.key1,destination="wallet"))
        self.assertEqual(self.payout(self.key1)["amount"],100000)

    def test_exact_boundary_delayed_worker(self):
        self.clock.value = self.offer["deadline"]
        self.assert_domain(409, self.answer)
        self.clock.advance(DAY)
        self.assert_domain(409, self.answer)
        self.check_cancelled()
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM need_events WHERE event='expired'").fetchone()[0],1)

    def test_confirmation_expires_on_tentative_exit(self):
        self.answer()
        self.clock.advance(600)
        self.leave_term("eve")
        current = self.item(self.key1)
        self.assertEqual((current["offer"]["amount"],current["offer"]["deadline"]),(75000,self.offer["deadline"]))
        self.assert_domain(409,self.answer)
        self.assert_domain(409,lambda:money.finalize(self.svc,self.pay,"bob",self.key1))
        self.assertEqual(self.payout(self.key1)["amount"],75000)

    def test_funder_exit_after_finalization_keeps_exact_sources(self):
        self.answer()
        o = money.finalize(self.svc,self.pay,"bob",self.key1)
        self.leave_term("eve")
        for signer in ("cara","dan"):
            money.sign(self.svc,self.pay,signer,o["id"],o["digest"])
        self.assertEqual(money.view(self.svc,self.pay,"eve",self.key)["total"],275000)

    def test_recipient_leaves_before_finalization(self):
        self.answer()
        self.leave_term()
        self.assert_domain(409,lambda:money.finalize(self.svc,self.pay,"bob",self.key1))
        self.check_cancelled()

    def test_recipient_leaves_after_finalization_before_dispatch(self):
        self.answer()
        o = money.finalize(self.svc,self.pay,"bob",self.key1)
        money.sign(self.svc,self.pay,"cara",o["id"],o["digest"])
        self.leave_term()
        with self.assertRaises(DomainError):
            money.sign(self.svc,self.pay,"dan",o["id"],o["digest"])
        self.check_cancelled()
        with self.db.transaction(True) as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("DELETE FROM fair_responses")
            self.assertEqual(money._order(c,o["id"])["state"],"cancelled")

    def test_simultaneous_cutoff_and_finalization(self):
        self.answer()
        race(self.leave_term, lambda:money.finalize(self.svc,self.pay,"bob",self.key1))
        self.check_cancelled()


class Accounting(FairCase):
    def test_term_budget_never_resets_on_top_up_or_rolling_boundary(self):
        self.start(monthly=0,exposure=100000,request_pct=50,rolling_pct=60,
                   beneficiary_ceiling=1000000, schedule={"rolling_days": 21})
        self.fund(1,200000)
        self.clock.value = month(4)
        key = self.apply(target=200000,minimum=200000)
        self.review(key)
        self.approve(key)
        self.payout(key)
        money.deposit(self.svc,self.pay,"eve",self.key,200000,"free-top-up",top_up=True)
        self.clock.advance(21*DAY-1)
        aid = support.page(self.svc,"eve",self.key)["aid"]
        self.assertEqual((aid["capacity"],aid["exposure_used"],aid["rolling_used"]),(10000,50000,50000))
        self.clock.advance(1)
        self.assertEqual(support.page(self.svc,"eve",self.key)["aid"]["capacity"],50000)
        self.clock.value = month(7)
        second = self.apply(target=200000,minimum=200000,period="2027-06")
        self.review(second)
        self.approve(second)
        self.payout(second)
        self.clock.advance(22*DAY)
        aid = support.page(self.svc,"eve",self.key)["aid"]
        self.assertEqual((aid["capacity"],aid["exposure_used"],aid["rolling_used"]),(0,100000,0))
        self.assertEqual(money.view(self.svc,self.pay,"eve",self.key)["committed_available"],100000)

    def test_separate_settlement_after_aid_limit(self):
        self.start()
        self.fund()
        with self.db.transaction(True) as c:
            c.execute("UPDATE pilot_limits SET outgoing=100000")
        k = self.apply()
        self.review(k)
        self.approve(k)
        self.payout(k)
        self.leave_term()
        self.clock.advance(14*DAY)
        o = money.settle(self.svc,self.pay,"bob",self.key,300000,"claim-one")
        for signer in ("alice","dan"):
            money.sign(self.svc,self.pay,signer,o["id"],o["digest"])
        self.assertEqual(money.settle(self.svc,self.pay,"bob",self.key,300000,"claim-one"),o)
        self.assertEqual(money.view(self.svc,self.pay,"bob",self.key)["total"],0)
        with self.db.transaction() as c:
            self.assertEqual(fair.usage(c,terms._term(c,self.key),"bob"),dict(pending=0,settled=100000))
            self.assertEqual(c.execute("SELECT SUM(amount) FROM ownership_entries WHERE kind='settlement'").fetchone()[0],-300000)

    def test_hybrid_early_block_then_three_sources_beneficiary_usage(self):
        self.start(arrangement="hybrid",personal_pct=50)
        self.fund(1)
        options = dict(target=200000,minimum=200000,own=50000,grant_amount=100000)
        self.assert_domain(409, lambda:self.apply(**options))
        self.assertEqual(money.view(self.svc,self.pay,"bob",self.key)["reserved"],0)
        self.fund(2)
        key = self.apply(**options)
        self.review(key)
        self.approve(key)
        money.pledge(self.svc,"alice",key,50000,"free-gift")
        self.assertEqual(self.payout(key)["amount"],200000)
        with self.db.transaction() as c:
            self.assertEqual(dict(c.execute("SELECT kind,-sum(amount) FROM ownership_entries WHERE amount<0 GROUP BY kind")),
                             dict(own=50000,gift=50000,grant=100000))
            self.assertEqual(fair.usage(c,terms._term(c,self.key),"bob"),dict(pending=0,settled=100000))

    def test_no_collective_gate_for_gift_only_request_or_private_funds(self):
        self.start()
        self.fund(1)
        money.deposit(self.svc,self.pay,"alice",self.key,50000,"available",top_up=True)
        n = self.apply(50000,50000,grant_amount=0)
        self.verify(n)
        money.pledge(self.svc,"alice",n,50000,"own-choice")
        self.assertIsNone(self.item(n)["offer"])
        o = money.finalize(self.svc,self.pay,"bob",n)
        for u in ("cara","dan"):
            money.sign(self.svc,self.pay,u,o["id"],o["digest"])
        with self.db.transaction() as c:
            self.assertEqual(fair.usage(c,terms._term(c,self.key),"bob"),dict(pending=0,settled=0))
            self.assertFalse(c.execute("SELECT 1 FROM electorate").fetchone())
        self.assertEqual(money.view(self.svc,self.pay,"alice",self.key)["committed"],100000)

    def test_shorter_window_and_rejection_do_not_unlock_early_commitment(self):
        self.start(schedule={"offer_hours": 24})
        self.fund()
        first = self.apply()
        self.verify(first)
        self.clock.advance(9*DAY)
        self.assertEqual(self.item(first)["decision"],"rejected")
        self.assertEqual(money.view(self.svc,self.pay,"bob",self.key)["available"],0)
        k = self.apply(period="2027-04")
        self.review(k)
        self.approve(k)
        self.assertEqual(self.item(k)["offer"]["deadline"],self.clock()+DAY)
        self.leave_term()
        self.clock.advance(14*DAY)
        self.assertEqual(money.view(self.svc,self.pay,"bob",self.key)["available"],300000)
