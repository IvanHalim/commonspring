"""Policy six. Real service paths with an injectable clock and synthetic notices."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor

from commonspring import independent, money, notices, participation, support, terms, worker
from commonspring.domain import DomainError
from commonspring.schemas import Body, Decision, Vote
from . import test_money
from .support import PASSWORD_HASH
from .fair_fixture import FairCase, month, DAY


class Participation(FairCase):
    def term(self,who="bob"):
        return terms.page(self.svc,who,term=self.key)["term"]

    def status(self,who="bob"):
        return self.term(who)["participation"]

    def change(self,who,data):
        with self.db.transaction(True) as c:
            return participation.change(c,who,self.key,data,self.clock(),self.svc.protection)

    def case(self,who,kind):
        with self.db.transaction() as c:
            return c.execute("""SELECT case_id FROM relief_requests WHERE user_id=? AND term=?
                AND kind=? ORDER BY rowid DESC""",(who,self.key,kind)).fetchone()[0]

    def decide(self,key,remedy,reviewer="primary",checked=False):
        self.svc.case_step(reviewer,key,"acknowledge",None)
        return self.svc.case_step(reviewer,key,"decide",Decision(remedy=remedy,exceptions_checked=checked,
            body="Synthetic evidence, exceptions and response reviewed."))

    def tick(self,days=0,base=5):
        self.clock.value = month(base)+days*DAY
        worker.tick(self.svc,self.pay,None)
        return self.status()

    def funded(self):
        self.start()
        self.fund()
        key = self.apply()
        self.review(key)
        self.approve(key)
        return self.payout(key)

    def assert_paid_once(self):
        status = self.status()
        self.assertEqual((status["pending"],status["settled"],status["statement"]["gross"],
                          status["statement"]["received"],status["statement"]["financed"]),
                         (0,100000,300000,100000,0))
        with self.db.transaction() as c:
            rows = c.execute("""SELECT owner,amount,state FROM allocations
                WHERE term=? AND kind='grant' ORDER BY owner""",(self.key,)).fetchall()
            self.assertEqual([tuple(r) for r in rows],[(u,25000,"paid") for u in self.users if u!="bob"])
            self.assertEqual(c.execute("SELECT count(*) FROM fair_settlements").fetchone()[0],1)
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchone())

    def test_explicit_budget_consent_and_prospective_increase(self):
        with self.db.transaction(True) as c:
            self.key = terms.create(c,"alice",self.circle,terms.Draft(policy_version=6,
                request_pct=12,rolling_pct=34,ends=month(10)+DAY),self.clock())
            terms.act(c,"alice",self.key,"finalize",1,self.clock())
        for amount in (None,0,True,100.5):
            with self.assertRaises(DomainError), self.db.transaction(True) as c:
                terms.act(c,"bob",self.key,"accept",1,self.clock(),exposure=amount)
        with self.db.transaction(True) as c:
            self.assertFalse(c.execute("SELECT 1 FROM term_acceptances").fetchone())
            for user in self.users:
                terms.act(c,user,self.key,"accept",1,self.clock(),exposure=100009)
            terms.act(c,"alice",self.key,"activate",1,self.clock())
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE exposure_acceptances SET budget=1")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE participation_terms SET ceiling=10")
        p = self.status()
        self.assertEqual((p["exposure"],p["request_limit"],p["rolling_limit"]),(100009,12001,34003))
        money.deposit(self.svc,self.pay,"bob",self.key,300000,"topup-only",top_up=True)
        self.assertEqual(self.status()["exposure"],100009)
        data = terms.Consent(version=1,exposure=200000)
        self.change("bob",data)
        self.assert_domain(409,lambda:self.change("bob",data))
        self.assertEqual(self.status()["request_limit"],24000)
        self.assertEqual(self.status("eve")["request_limit"],12001)

    def test_all_tiers_equal_for_different_payment_sizes_and_no_prepayment(self):
        self.start()
        for m in range(10):
            self.clock.value = month(m+1)
            for who,amount in (("bob",100000),("eve",300000)):
                money.deposit(self.svc,self.pay,who,self.key,amount,"deposit-"+str(m))
                p = self.status(who)
                self.assertEqual((p["months"],p["limit"]),(m,(0,100000,200000,400000)[m//3]))
        self.assertEqual(self.status()["statement"]["gross"],1000000)
        self.assertEqual(self.status("eve")["statement"]["gross"],3000000)

    def test_no_schedule_short_term_late_admission_and_no_artificial_debt(self):
        self.svc.leave("eve",self.circle)
        self.users.remove("eve")
        self.start(monthly=0,ends=month(5))
        self.clock.value=month(2)+12*DAY
        self.svc.join("eve",self.svc.create_invite("alice",self.circle)["token"],2)
        preview = self.status("eve")
        self.assertIsNone(preview["earliest"])
        self.assertEqual(preview["achievable"],0)
        with self.db.transaction(True) as c:
            terms.act(c,"eve",self.key,"join",1,self.clock(),exposure=150000)
        self.clock.value=month(4)
        self.assertEqual((self.status("eve")["months"],self.status("eve")["basis"]),(1,"tenure"))
        self.assertEqual(self.status()["limit"],100000)
        self.assertEqual(self.status()["earliest"],month(4))
        self.assertEqual(self.term()["dues"],{})
        self.assertFalse(self.tick(45)["episodes"])

    def test_adjustments_token_late_cure_and_correction(self):
        self.start()
        for period,amount in (("2027-02",0),("2027-03",30000)):
            with self.db.transaction(True) as c:
                terms.adjust(c,"bob",self.key,terms.Adjustment(version=1,period=period,amount=amount,
                    reason="Synthetic hardship"),self.clock(),self.svc.protection)
            case = self.case("bob","adjustment")
            self.assertNotIn("Synthetic hardship",str(self.term("alice")))
            self.assertEqual(self.svc.case_detail("primary",case)["participation"]["amount"],amount)
            self.decide(case,"allow_relief")
        money.deposit(self.svc,self.pay,"bob",self.key,1,"token-only")
        money.deposit(self.svc,self.pay,"bob",self.key,500000,"wallet-only",top_up=True)
        self.clock.value=month(2)
        self.assertEqual(self.status()["months"],0)
        self.assertEqual(self.svc.participation("bob")["count"],1)
        self.assertEqual(self.term()["dues"]["2027-01"]["paid"],1)
        late = money.deposit(self.svc,self.pay,"bob",self.key,99999,"cure-one")
        self.assertEqual(self.status()["months"],1)
        self.clock.value=month(3)
        money.deposit(self.svc,self.pay,"bob",self.key,30000,"reduced-one")
        self.clock.value=month(4)
        self.assertEqual(self.status()["qualifying_months"],["2027-01","2027-03"])
        with self.db.transaction(True) as c:
            # Linked source correction, same evidence consulted by both calculations.
            c.execute("UPDATE source_contributions SET remaining=0 WHERE id=?",(late["id"],))
        self.assertEqual(self.status()["months"],0)
        self.assertEqual(self.svc.participation("bob")["count"],2)

    def test_funding_pause_preserves_dues_roster_and_ballot(self):
        self.start()
        self.fund()
        key = self.apply()
        self.review(key)
        self.verify(key)
        self.assertEqual(self.status()["pending"],100000)
        case = self.change("dan",terms.Pause(version=1,reason="SYNTHETIC PRIVATE REASON"))["id"]
        self.assert_domain(404,lambda:self.svc.case_detail("alice",case))
        self.assertIn("SYNTHETIC PRIVATE REASON",str(self.svc.case_detail("primary",case)))
        self.decide(case,"allow_relief")
        self.assertTrue(self.status("dan")["paused"])
        self.assertEqual(self.term("dan")["dues"]["2027-04"]["due"],100000)
        self.assertEqual(self.status()["pending"],75000)
        item = self.item(key,"dan")
        self.assertTrue(item["eligible"])
        self.assertEqual((item["funding_count"],item["electorate"]),(4,4))
        self.change("dan",terms.Resume(version=1,consent=True))
        self.assertEqual(self.status()["pending"],75000)
        with self.db.transaction() as c:
            self.assertEqual(dict(c.execute("SELECT owner,state FROM allocations WHERE need=?",(key,))),
                dict(alice="reserved",dan="released",cara="reserved",eve="reserved"))
            self.assertEqual(c.execute("SELECT sum(amount) FROM assessments WHERE need=?",(key,)).fetchone()[0],100000)
        self.assertEqual(self.status("dan")["exposure"],500000)

    def test_exit_at_exact_due_instant_cancels_only_future_expectations(self):
        self.funded()
        self.clock.value = month(5)
        self.leave_term()
        self.assertNotIn("2027-04",self.term()["dues"])
        self.assertEqual(self.status()["state"],"leaving")
        self.assertEqual(self.status()["deadline"],month(5)+14*DAY)
        self.assertEqual(self.tick(14)["statement"]["available"],300000)
        self.assertFalse(self.tick(44)["episodes"])
        self.assert_paid_once()
        self.assert_domain(404,lambda:self.svc.circle_detail("bob",self.circle))
        self.svc.join("bob",self.svc.create_invite("alice",self.circle)["token"],2)
        self.assertNotIn("join",self.term()["actions"])
        self.assert_domain(403,lambda:money.deposit(self.svc,self.pay,"bob",self.key,10000,"after-exit"))
        self.assert_paid_once()

    def test_exit_after_due_keeps_independent_case_and_no_extra_charge(self):
        self.funded()
        self.clock.value = month(5)+1
        self.leave_term()
        status = self.tick(14)
        self.assertEqual(status["episodes"][0]["period"],"2027-04")
        self.assertEqual(status["episodes"][0]["shortfall"],100000)
        case = status["episodes"][0]["case_id"]
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"assigned")
        self.assertEqual(self.tick(15)["statement"]["available"],300000)
        self.assertEqual(self.svc.case_detail("bob",case)["role"],"filer")
        self.assert_paid_once()

    def test_same_second_social_rejoin_does_not_undo_or_repeat_departure(self):
        self.start(monthly=0)
        self.svc.leave("bob",self.circle)
        self.svc.join("bob",self.svc.create_invite("alice",self.circle)["token"],2)
        self.clock.advance(14*DAY)
        self.assertEqual(self.status()["state"],"closed")
        self.assertTrue(self.svc.circle_detail("bob",self.circle))
        self.assertNotIn("join",self.term()["actions"])
        self.assertEqual(len(self.term()["roster"]),1)

    def test_vote_closes_before_delayed_exit_with_three_of_four_yes(self):
        self.start()
        self.fund()
        key=self.apply(target=100000,minimum=75000)
        self.verify(key)
        for user in ("alice","dan","eve"):
            support.step(self.svc,user,key,"vote",Vote(choice="yes"))
        self.clock.advance(7*DAY)
        self.leave_term("eve")
        with self.db.transaction() as c:
            self.assertEqual(support.get(c,key)["decision"],"provisional")
            self.assertEqual(support.tally(c,key)["yes"],3)
        self.assertEqual(self.status()["pending"],75000)

    def test_unreachable_timeline_replay_and_dormant_owner_claim(self):
        order=self.funded()
        self.assertFalse(self.status()["episodes"])
        for day,state in ((1,"active"),(7,"active"),(14,"limited"),(30,"inactive"),(44,"closed")):
            status = self.tick(day)
            self.assertEqual((status["state"],status["episodes"][0]["stage"]),(state,day))
            self.assertEqual(status["episodes"][0]["due_at"],month(5))
            self.assertFalse(status["episodes"][0]["incident"])
            self.assertEqual(status["statement"]["available"],300000 if day==44 else 0)
            self.assertEqual(self.tick(day),self.status())
            self.assert_paid_once()
        with self.db.transaction() as c:
            self.assertEqual(c.execute("""SELECT count(*) FROM episode_notices n JOIN missed_episodes e ON e.id=n.episode
                WHERE e.user_id='bob'""").fetchone()[0],5)
            self.assertEqual(c.execute("SELECT count(*) FROM episode_grants WHERE transfer=?",(order["id"],)).fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM ownership_entries WHERE owner='bob' AND kind='release'").fetchone()[0],1)
            self.assertFalse(c.execute("SELECT 1 FROM destinations WHERE owner='bob'").fetchone())
        self.assertEqual(len(self.term()["dues"]),4)
        self.assertFalse(self.svc.participation("bob")["count"]>3)

    def test_expedited_review_and_late_staff_cannot_postpone_closure(self):
        self.start(monthly=0)
        self.fund(1)
        self.leave_term("bob","hardship")
        self.leave_term("eve","safety")
        case = self.case("bob","exit")
        self.assertEqual(self.svc.case_detail("primary",case)["participation"]["review_at"],self.clock()+72*3600)
        self.assertNotIn("hardship",str(self.term("alice")["exits"]))
        self.decide(case,"allow_relief")
        self.assertEqual((self.status()["state"],self.status()["statement"]["available"]),("closed",100000))
        self.clock.advance(14*DAY)
        self.assertEqual(self.status("eve")["statement"]["available"],100000)
        self.assertEqual(self.status("eve")["state"],"closed")

    def test_explicit_recovery_and_no_retrospective_restart(self):
        self.start()
        self.tick(30,base=2)
        self.assertEqual(self.status()["state"],"inactive")
        self.assert_domain(409,lambda:self.change("bob",terms.Resume(version=1,consent=True)))
        money.deposit(self.svc,self.pay,"bob",self.key,100000,"late-cure")
        self.assertEqual(self.status()["state"],"awaiting consent")
        self.assertEqual(self.status()["months"],1)
        self.assert_domain(409,lambda:self.change("bob",terms.Resume(version=1,consent=False)))
        self.change("bob",terms.Resume(version=1,consent=True))
        self.assertEqual(self.status()["state"],"active")
        self.assertNotIn("2027-02",self.term()["dues"])
        self.assertNotIn("2027-03",self.term()["dues"])
        self.assertIn("2027-04",self.term()["dues"])
        self.assertEqual(self.tick(44,base=2)["state"],"active")

    def test_two_grants_one_referral_incident_and_independent_appeal(self):
        self.start()
        self.fund()
        payments=[]
        for category in ("Health","Housing"):
            key = self.apply(category=category,target=50000,minimum=50000)
            if category=="Housing":
                self.review(key)
            self.approve(key)
            payments.append(self.payout(key)["id"])
        self.tick(1)
        self.tick(7)
        self.clock.value = month(5)+14*DAY
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda i:worker.tick(self.svc,self.pay,None),range(3)))
        episode=self.status()["episodes"][0]
        case=episode["case_id"]
        self.assertCountEqual(self.svc.case_detail("primary",case)["participation"]["grants"],payments)
        self.assertFalse(episode["incident"])
        self.assert_domain(409,lambda:self.decide(case,"incident"))
        self.svc.case_step("primary",case,"decide",Decision(remedy="incident",exceptions_checked=True,
            body="Checked the shortfall and exceptions after delivery."))
        self.assertTrue(self.status()["episodes"][0]["incident"])
        self.svc.case_step("bob",case,"appeal",Body(body="Please review the synthetic provider outage."))
        self.assert_domain(404,lambda:self.svc.case_detail("primary",case))
        self.decide(case,"excused","appeal")
        self.assertFalse(self.status()["episodes"][0]["incident"])
        self.assertEqual(self.status()["settled"],100000)
        self.assertEqual(self.status()["months"],3)
        self.assertEqual(self.term()["dues"]["2027-04"]["due"],0)
        self.change("bob",terms.Resume(version=1,consent=True))
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM missed_episodes WHERE user_id='bob'").fetchone()[0],1)
            self.assertEqual([r[0] for r in c.execute("SELECT status FROM incident_history ORDER BY id")],["incident","excused"])
            self.assertFalse(c.execute("SELECT 1 FROM current_incidents").fetchone())

    def test_catchup_without_delivery_requires_response_opportunity(self):
        self.start()
        self.fund(1)
        self.clock.value=month(3)+50*DAY
        self.db.initialize()
        def bounce(conn,row,now):
            raise OSError("Synthetic bounce")
        with self.db.transaction(True) as c:
            support.tick(c,self.clock())
            for _ in range(5):
                notices.deliver(c,self.clock(),bounce,limit=100)
                self.clock.advance(3600)
        p=self.status()
        self.assertEqual((p["state"],p["statement"]["available"]),("closed",100000))
        episode=p["episodes"][0]
        self.assertEqual([n["state"] for n in episode["notices"]],["failed"]*5)
        self.assert_domain(409,lambda:self.decide(episode["case_id"],"incident",checked=True))
        self.assertFalse(self.status()["episodes"][0]["incident"])
        self.assertNotIn("2027-03",self.term()["dues"])


    def test_last_steward_can_leave_with_scoped_settlement_only(self):
        self.start(monthly=0)
        self.fund(1)
        for u in ("alice","cara","dan"):
            self.svc.leave(u,self.circle)
        self.clock.advance(14*DAY)
        self.assertEqual(self.status("alice")["statement"]["available"],100000)
        self.assert_domain(404,lambda:self.svc.circle_detail("alice",self.circle))
        self.assert_domain(404,lambda:self.svc.circle_detail("first",self.circle))
        independent.availability(self.svc,"first",False)
        self.assert_domain(409,lambda:money.settle(self.svc,self.pay,"alice",self.key,100000,"owner-release"))
        self.assertEqual(self.status("alice")["statement"]["available"],100000)
        independent.availability(self.svc,"first",True)
        order=money.settle(self.svc,self.pay,"alice",self.key,100000,"owner-release")
        self.assert_domain(403,lambda:money.sign(self.svc,self.pay,"primary",order["id"],order["digest"]))
        for u in ("first","second","second"):
            money.sign(self.svc,self.pay,u,order["id"],order["digest"])
        self.assertEqual(self.status("alice")["statement"]["available"],0)
        self.assertEqual(self.status("eve")["statement"]["owner_balance"],100000)
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM order_signatures").fetchone()[0],2)
            self.assertEqual(c.execute("SELECT count(*) FROM ownership_entries WHERE kind='settlement'").fetchone()[0],1)

    def test_scoped_admission_after_incident_and_correction(self):
        self.start(ends=month(2)+19*DAY)
        for day in (1,7,14):
            status=self.tick(day,base=2)
        case=status["episodes"][0]["case_id"]
        self.decide(case,"incident",checked=True)
        self.assertTrue(self.status()["episodes"][0]["incident"])
        self.clock.value=month(2)+19*DAY
        self.start(monthly=0)
        admission=self.case("bob","admission")
        self.assertEqual(self.status()["state"],"active")
        self.assert_domain(404,lambda:self.svc.case_detail("alice",admission))
        detail=self.svc.case_detail("primary",admission)["participation"]
        self.assertIn("total 1",detail["reason"])
        self.assertNotIn("2027-01",str(detail))
        self.assertNotIn("Synthetic evidence",str(detail))
        self.svc.case_step("bob",case,"appeal",Body(body="Synthetic proof of approved hardship."))
        self.decide(case,"excused","appeal")
        corrected=self.svc.case_detail("primary",admission)["participation"]
        self.assertIn("total 0",corrected["reason"])
        self.assertEqual(self.status()["months"],0)
        self.assertNotIn("incident",str(self.term("alice")["participation"]))

    def test_alternate_schedule_and_original_approval_record(self):
        self.start(schedule=dict(first=1,second=2,full=3,restrict_day=10,inactive_day=11,closure_day=12,
                                 reminder_day=1,followup_day=3,notice_days=4))
        self.fund(1)
        self.assertEqual(self.status()["limit"],100000)
        self.assertIn("Day 10",str(self.term()["rules"]))
        self.assertEqual(self.tick(10,base=3)["state"],"limited")
        self.assertEqual(self.tick(11,base=3)["state"],"inactive")
        self.assertEqual(self.tick(12,base=3)["state"],"closed")
        p=self.status()
        self.assertEqual(p["cutoff"],month(3)+10*DAY)
        self.assertEqual(p["deadline"],month(3)+12*DAY)
        self.assertEqual([n["day"] for n in p["episodes"][0]["notices"]],[1,3,10,11,12])
        self.assertEqual(p["statement"]["available"],100000)

    def test_no_future_due_at_term_expiry(self):
        self.start(ends=month(5))
        self.fund()
        key=self.apply()
        self.review(key)
        self.approve(key)
        self.payout(key)
        self.tick(44)
        self.assertFalse(self.status()["episodes"])
        self.assertEqual(self.status()["statement"]["available"],300000)
        self.assert_paid_once()


class OwnerClaims(test_money.MoneySetup):
    """One depositor's exact 100,000 → 80,000 → 70,000 + 10,000 split."""
    mode = "fixture"
    destination = test_money.MoneyProvider.destination

    def start(self,monthly=0):
        w = self.w
        w.ballot("appoint",target="bob")
        w.clock.value = month(2)
        with w.db.transaction(True) as c:
            for user in FairCase.staff:
                c.execute("INSERT INTO users VALUES(?,?,?,?,?)",(user,user,user+"@example.test",PASSWORD_HASH,w.clock()))
            independent.configure(c,w.cid,*FairCase.staff,w.clock())
            self.key=terms.create(c,"alice",w.cid,terms.Draft(policy_version=6,ends=terms.anniversary(w.clock()),
                monthly=monthly,voting_hours=1,opt_out_hours=1),w.clock())
            terms.act(c,"alice",self.key,"finalize",1,w.clock())
            for user in w.members:
                terms.act(c,user,self.key,"accept",1,w.clock(),exposure=500000)
            terms.act(c,"alice",self.key,"activate",1,w.clock())

    def order(self,amount,category):
        w = self.w
        key = support.open_need(self.s,"dan",self.key,support.Application(
            category=category, period="2027-08", summary="Example synthetic support.",
            evidence="Example synthetic evidence.", target=amount, minimum=amount, grant_amount=amount,
            deadline=w.clock()+30*DAY))["id"]
        independent.decide(self.s,"primary",key,independent.Decision(
            result="approve", reason="Verified synthetic beneficiary and receipt."))
        support.step(self.s,"alice",key,"verify",support.Verification(result="verify",reason="Checked synthetic claim."))
        self.vote(key,"dan")
        w.clock.advance(7200)
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        offer = next(r["offer"] for r in support.page(self.s,"dan",self.key)["items"] if r["id"]==key)
        money.respond(self.s,"dan",key,offer["digest"],True)
        return money.finalize(self.s,self.pay,"dan",key)

    def sign(self,order):
        for user in ("bob","cara"):
            money.sign(self.s,self.pay,user,order["id"],order["digest"])

    def statement(self):
        return terms.page(self.s,"eve",term=self.key)["term"]["participation"]["statement"]

    def branch(self,success):
        self.start()
        w = self.w
        for owner in w.members:
            self.deposit(owner,100000)
        w.clock.value = month(8)
        self.destination()
        first = self.order(80000,"Health")
        self.sign(first)
        w.cycle()
        self.confirm(first["intent"])
        second = self.order(40000,"Housing")
        with w.db.transaction(True) as c:
            terms.exit_action(c,"eve",self.key,terms.ExitRequest(version=1,basis="ordinary"),w.clock())
        w.clock.advance(14*DAY)
        item = self.statement()
        self.assertEqual((item["owner_balance"],item["available"],item["financed"]),(80000,70000,20000))
        self.assertEqual(len(item["retained"]),1)
        hold = item["retained"][0]
        self.assertEqual((hold["transfer"],hold["amount"],hold["state"]),(second["id"],10000,"finalized"))
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        if not success:
            w.remote.fail_owner="eve"
        self.sign(second)
        w.cycle()
        if success:
            self.confirm(second["intent"])
        for _ in range(2):
            w.cycle()
            item = self.statement()
            self.assertEqual(item["available"],70000 if success else 80000)
            self.assertEqual(item["owner_balance"],item["available"])
            self.assertFalse(item["retained"])
            self.assertEqual(item["financed"],30000 if success else 20000)
            aid = terms.page(self.s,"dan",term=self.key)["term"]["participation"]
            self.assertEqual((aid["settled"],aid["pending"]),(120000 if success else 80000,0))
            with w.db.transaction() as c:
                self.assertEqual(c.execute("""SELECT count(*) FROM ownership_entries WHERE term=?
                    AND owner='eve' AND kind='release'""",(self.key,)).fetchone()[0],1 if success else 2)
                self.assertEqual(dict(c.execute("SELECT owner,state FROM allocations WHERE transfer=?",(second["id"],))),
                                 dict.fromkeys(set(w.members)-{"dan"},"paid" if success else "released"))

    def test_finalized_order_after_funder_exit_success(self):
        self.branch(True)

    def test_finalized_order_after_funder_exit_conclusive_failure(self):
        self.branch(False)

    def test_unknown_deposit_does_not_prove_missed_commitment(self):
        self.start(monthly=100000)
        w = self.w
        ref = money.deposit(self.s,self.pay,"eve",self.key,100000,"deposit-pending")["id"]
        w.cycle()
        w.clock.value = month(3)+15*DAY
        current = terms.page(self.s,"eve",term=self.key)["term"]
        self.assertEqual(current["dues"]["2027-02"]["status"],"awaiting provider")
        self.assertFalse(current["participation"]["episodes"])
        self.assertEqual(current["participation"]["months"],0)
        self.confirm(ref)
        current = terms.page(self.s,"eve",term=self.key)["term"]
        self.assertEqual(current["dues"]["2027-02"]["paid"],100000)
        self.assertEqual(current["participation"]["months"],1)
        self.assertFalse(current["participation"]["episodes"])

    def test_pending_cure_preserves_existing_restriction_until_confirmed(self):
        self.start(monthly=100000)
        w = self.w
        w.clock.value = month(3)+15*DAY
        def current():
            return terms.page(self.s,"eve",term=self.key)["term"]["participation"]
        case = current()["episodes"][0]["case_id"]
        ref = money.deposit(self.s,self.pay,"eve",self.key,100000,"pending-cure")["id"]
        w.cycle()
        pending = current()
        self.assertEqual(pending["state"],"limited")
        self.assertNotIn("resume",pending["actions"])
        self.assertIsNone(pending["episodes"][0]["resolved"])
        self.assertNotIn("incident",self.s.case_detail("primary",case)["participation"]["remedies"])
        self.confirm(ref)
        corrected = current()
        self.assertEqual((corrected["state"],corrected["months"]),("awaiting consent",1))
        self.assertEqual([e["case_id"] for e in corrected["episodes"]],[case])
        self.assertIn("resume",corrected["actions"])

    def test_pending_cure_never_masks_a_later_missed_obligation(self):
        self.start(monthly=100000)
        w = self.w
        w.clock.value = month(3)+DAY
        def current():
            return terms.page(self.s,"eve",term=self.key)["term"]
        self.assertEqual(current()["participation"]["episodes"][0]["stage"],1)
        ref = money.deposit(self.s,self.pay,"eve",self.key,100000,"pending-february")["id"]
        w.cycle()
        w.clock.value = month(5)+15*DAY
        state = current()
        self.assertEqual(state["dues"]["2027-02"]["status"],"awaiting provider")
        self.assertEqual(state["dues"]["2027-03"]["status"],"overdue")
        self.assertNotIn("2027-04",state["dues"])
        self.assertEqual(state["participation"]["state"],"closed")
        recent, february = state["participation"]["episodes"]
        self.assertEqual((recent["due_at"],recent["stage"]),(month(4),44))
        self.assertIsNotNone(recent["case_id"])
        self.assertEqual((february["stage"],february["case_id"],february["resolved"]),(1,None,None))
        self.assertEqual(current()["participation"]["episodes"],[recent,february])
        with w.db.transaction() as c:
            self.assertFalse(terms.eligible(c,self.key,"eve",w.clock()))
            self.assertEqual(c.execute("""SELECT count(*) FROM episode_notices x JOIN missed_episodes e
                ON e.id=x.episode WHERE e.user_id='eve'""").fetchone()[0],6)
