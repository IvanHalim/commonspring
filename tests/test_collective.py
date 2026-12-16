"""Whole-circle acceptance examples, deadlines, exposure and notification boundaries."""
import sqlite3
from unittest.mock import Mock

from commonspring import money, notices, limits, support, terms, worker
from commonspring.payments import Payments
from commonspring.schemas import Vote
from .support import BaseCase, PASSWORD_HASH
from .test_terms import activate
from .test_support_v4 import application, APPROVE, DAY


class Collective(BaseCase):
    def setUp(self):
        super().setUp()
        self.pay = Payments(self.svc, None, self.svc.protection, None)
        for i in range(5):
            user = "member"+str(i)
            with self.db.transaction(True) as c:
                c.execute("INSERT INTO users VALUES (?,?,?,?,?)", (user,user,user+"@example.test",PASSWORD_HASH,self.clock()))
            self.svc.join(user,self.svc.create_invite("alice",self.circle)["token"],2)
            self.users.append(user)
        self.appoint("dan","cara")
        with self.db.transaction(True) as c:
            for who in ("alice","dan"):
                c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,X'00',1,?)",(who,self.clock()))
        self.end = self.clock()+100*DAY

    def start(self, amounts=None, **policy):
        self.key = activate(self,ends=self.end,**policy)
        for who,amount in zip(self.users,amounts or [100000]*10,strict=True):
            if amount:
                money.deposit(self.svc,self.pay,who,self.key,amount,"fund-agreement")

    def request_aid(self, minimum=180000, target=200000, **kw):
        self.need = support.open_need(self.svc,"bob",self.key,application(
            self,minimum=minimum,target=target,grant_amount=target,**kw))["id"]
        support.step(self.svc,"alice",self.need,"verify",APPROVE)
        return self.need

    def ballots(self, yes=4, no=1):
        for user,choice in zip(["alice","dan","eve","member0","member1"],["yes"]*yes+["no"]*no):
            support.step(self.svc,user,self.need,"vote",Vote(choice=choice))

    def item(self, user="bob"):
        return next(row for row in support.page(self.svc,user,self.key)["items"] if row["id"]==self.need)

    def account(self,user):
        return money.view(self.svc,self.pay,user,self.key)

    def settle(self, amount, destination="bank"):
        order=money.finalize(self.svc,self.pay,"bob",self.need,destination=destination)
        self.assertEqual(order["amount"],amount)
        for user in ("alice","dan"):
            money.sign(self.svc,self.pay,user,order["id"],order["digest"])
        self.assertEqual(self.item()["status"],"paid")

    def test_canonical_partial_own_shares_release_and_renewal(self):
        self.start()
        self.assertEqual(self.account("alice")["shared_available"],1000000)
        self.request_aid()
        self.ballots()
        self.assert_domain(409,lambda:support.step(self.svc,"bob",self.need,"close"))
        self.assertEqual(self.item()["did_not_vote"],4)
        for user in self.users:
            self.assertEqual(self.account(user)["committed_reserved"],20000)
        support.step(self.svc,"cara",self.need,"opt-out")
        self.assertFalse(self.item("bob")["opted_out"])
        self.assertEqual(self.item("bob")["breakdown"]["net_help"],160000)
        self.assertEqual(self.account("cara")["committed_available"],100000)
        self.clock.advance(9*DAY)
        self.settle(180000)
        self.assertEqual(self.account("bob")["shared_available"],820000)
        self.assertEqual(terms.page(self.svc,"cara",term=self.key)["term"]["allowance"],"spent")
        self.assert_domain(409,lambda:self.request_aid(minimum=10000,target=20000))
        self.clock.value=self.end
        for user in self.users:
            account=self.account(user)
            self.assertEqual(account["committed"],0)
            self.assertEqual(account["available"],100000 if user=="cara" else 80000)
        fresh=activate(self)
        self.assertEqual(terms.page(self.svc,"cara",term=fresh)["term"]["allowance"],"available")
        self.assertEqual(money.view(self.svc,self.pay,"cara",fresh)["committed"],0)

    def test_full_payment_into_wallet_no_extra_assets_or_exemptions(self):
        self.start()
        self.request_aid(200000)
        self.ballots()
        self.clock.advance(9*DAY)
        self.settle(200000,"wallet")
        for user in self.users:
            self.assertEqual(self.account(user)["committed"],80000)
            self.assertEqual(self.account(user)["available"],200000 if user=="bob" else 0)
        self.assertEqual(self.account("bob")["shared_available"],800000)
        self.clock.value=self.end
        self.assertEqual(sum(self.account(u)["available"] for u in self.users),1000000)

    def test_unfunded_expires_or_requires_explicit_topup(self):
        self.start()
        for month in (1,2):
            self.request_aid(200000,period=f"2027-0{month}")
            self.ballots()
            support.step(self.svc,"cara",self.need,"opt-out")
            self.clock.advance(9*DAY)
            self.assertEqual(self.item()["breakdown"]["shortfall"],20000)
            self.assert_domain(409,lambda:money.finalize(self.svc,self.pay,"bob",self.need))
            if month==1:
                self.clock.advance(DAY)
                self.assertEqual(self.item()["status"],"expired")
                self.assertEqual(self.account("bob")["shared_available"],1000000)
        money.deposit(self.svc,self.pay,"alice",self.key,20000,"extra-gift",top_up=True)
        money.pledge(self.svc,"alice",self.need,20000,"voluntary-gift")
        self.settle(200000)
        self.assertEqual(self.account("alice")["committed"],80000)

    def test_odd_shares_shortfalls_and_fixed_material_terms(self):
        self.start([1000,90000,0]+[110000]*7)
        self.request_aid(150000,200003)
        with self.db.transaction(True) as c:
            data=c.execute("SELECT owner,baseline,amount FROM assessments WHERE need=? ORDER BY ordinal",(self.need,)).fetchall()
            self.assertEqual([r[1] for r in data],[20001]*3+[20000]*7)
            self.assertEqual(sum(r[2] for r in data),161001)
            for sql in ("UPDATE needs SET target=300000","UPDATE needs SET deadline=deadline+1",
                        "UPDATE assessments SET amount=0","UPDATE terms SET quorum_pct=1",
                        "UPDATE needs SET closes_at=0","DELETE FROM electorate"):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
        self.assert_domain(403,lambda:support.step(self.svc,"cara",self.need,"opt-out"))
        money.deposit(self.svc,self.pay,"cara",self.key,100000,"later-deposit")
        self.assertEqual(self.item()["breakdown"]["grant"],161001)

    def test_rejected_and_missing_quorum_include_abstention_boundary(self):
        self.start()
        for i,outcome in enumerate(("rejected","expired_no_quorum","expired_no_quorum")):
            self.request_aid(period=f"2027-0{i+1}")
            self.ballots(3,0 if i else 2)
            if i==1:
                for user in ("member0","member1"):
                    support.step(self.svc,user,self.need,"vote",Vote(choice="abstain"))
            support.step(self.svc,"cara",self.need,"opt-out")
            self.clock.advance(7*DAY)
            self.assert_domain(409,lambda:support.step(self.svc,"dan",self.need,"vote",Vote(choice="yes")))
            item=self.item()
            self.assertEqual(item["decision"],outcome)
            self.assertEqual(item["cooldown_until"] is None,bool(i))
            self.assertEqual(item["did_not_vote"],6 if i==2 else 4)
            self.assertEqual(item["abstain"],2 if i==1 else 0)
            self.assertEqual(terms.page(self.svc,"cara",term=self.key)["term"]["allowance"],"available")

    def test_large_threshold_and_delivery_retries_do_not_cast_ballots(self):
        self.start(large_threshold=190000)
        self.assert_domain(409,lambda:self.request_aid())
        self.request_aid(deadline=self.clock()+19*DAY)
        self.assertEqual(self.item()["closes_at"],self.clock()+14*DAY)
        self.clock.advance(13*DAY)
        with self.db.transaction(True) as c:
            notices.remind(c,self.clock())
            notices.remind(c,self.clock())
            self.assertEqual(c.execute("SELECT count(*) FROM support_notices WHERE event='vote reminder'").fetchone()[0],9)
            notices.deliver(c,self.clock(),Mock(side_effect=OSError("synthetic outage")),limit=1)
            self.assertEqual(c.execute("SELECT count(*) FROM deliveries WHERE attempts=1 AND state='queued'").fetchone()[0],1)
        self.clock.advance(60)
        for _ in range(4):
            worker.tick(self.svc,self.pay,None)
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM deliveries WHERE attempts=2 AND state='delivered'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM test_receipts").fetchone()[0],
                             c.execute("SELECT count(*) FROM deliveries WHERE state='delivered'").fetchone()[0])
        self.assertEqual(self.item()["did_not_vote"],9)

    def test_restricted_pilot_exposure_includes_held_sources(self):
        start=self.clock()+1
        with self.db.transaction(True) as c:
            limits.configure_pilot(c,self.circle,start,self.end)
        self.assert_domain(409,lambda:activate(self,starts=start,ends=self.end,arrangement="personal"))
        self.assert_domain(409,lambda:self.contribute())
        self.key=activate(self,starts=start,ends=self.end)
        self.clock.advance(1)
        for user in self.users:
            money.deposit(self.svc,self.pay,user,self.key,100000,"pilot-initial")
        self.assert_domain(409,lambda:money.deposit(self.svc,self.pay,"alice",self.key,1,"over-cap"))
        self.assert_domain(409,lambda:money.deposit(self.svc,self.pay,"alice",self.key,200001,"over-funds",top_up=True))
        self.assert_domain(409,lambda:self.request_aid(target=200001))
        with self.db.transaction(True) as c:
            c.execute("UPDATE pilot_limits SET outgoing=250000")
        self.request_aid()
        self.assert_domain(409,lambda:self.request_aid(period="2027-07"))
        self.assertEqual(self.account("bob")["shared_reserved"],200000)

    def test_test_outbox_exhaustion_has_no_side_effect_on_request(self):
        self.start()
        self.request_aid()
        with self.db.transaction(True) as c:
            key=c.execute("SELECT id FROM notifications WHERE need_id=? LIMIT 1",(self.need,)).fetchone()[0]
            def failing_adapter(conn,row,now):
                if row["id"]==key:
                    raise OSError("private transport details")
                notices.test_delivery(conn,row,now)
            for attempt in range(5):
                notices.deliver(c,self.clock(),failing_adapter,100)
                self.clock.advance(60*2**attempt)
            notices.deliver(c,self.clock())
            result=c.execute("SELECT state,attempts,delivered,error FROM deliveries WHERE id=?",(key,)).fetchone()
            self.assertEqual(tuple(result),("failed",5,None,"Test delivery unavailable"))
        self.assertEqual(self.item()["did_not_vote"],9)
        self.assertEqual(self.item()["decision"],"voting")
