"""Synthetic money. Verify ownership through dispatch, evidence failures and release."""
import unittest

from commonspring import money, support
from commonspring.domain import DomainError, uid
from commonspring.provider import MEMBER_CAPABILITIES, iso
from commonspring.release_api import FeeImport
from . import test_money
from .support import PASSWORD_HASH
from .test_terms import activate


class Commitments(test_money.MoneySetup):
    def ten(self):
        w = self.w
        for person in ("zoe", "li", "rui", "lin", "nina"):
            with w.db.transaction(True) as c:
                c.execute("INSERT INTO users VALUES(?,?,?,?,?)",
                          (person,person,person+"@example.test",PASSWORD_HASH,w.clock()))
            self.s.join(person,self.s.create_invite("alice",w.cid)["token"],3)
            w.members.append(person)
        self.begin("shared", ends=w.clock()+7*86400)
        for member in w.members:
            self.deposit(member,100_000)
        self.assertEqual(self.funds()["shared_total"],1_000_000)

    def test_canonical_exemption_and_close(self):
        self.ten()
        n = self.request(200_000,grant=200_000,minimum=180_000)
        support.step(self.s,"bob",n,"opt-out")
        self.vote(n,"dan")
        with self.assertRaises(DomainError):
            money.finalize(self.s,self.pay,"dan",n)
        self.w.clock.advance(7200)
        order = self.pay_request(n)
        self.assertEqual(order["amount"],180_000)
        self.assertEqual(self.funds()["shared_total"],820_000)
        for person in self.w.members:
            self.assertEqual(self.funds(person)["committed"],100_000 if person=="bob" else 80_000)
        self.w.clock.advance(7*86400)
        for person in self.w.members:
            f = self.funds(person)
            expected = 100_000 if person=="bob" else 80_000
            self.assertEqual((f["released"],f["available"],f["committed"]),(expected,expected,0))
        with self.w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='bob'").fetchone()[0],"spent")
            self.assertEqual(c.execute("SELECT SUM(amount) FROM ownership_entries").fetchone()[0],820_000)

    def test_canonical_wallet_delivery_and_no_double_count(self):
        self.ten()
        n = self.request(200_000,grant=200_000)
        self.vote(n,"dan")
        self.w.clock.advance(7200)
        order = money.finalize(self.s,self.pay,"dan",n,destination="wallet")
        with self.assertRaises(DomainError):
            money.finalize(self.s,self.pay,"dan",n,destination="bank")
        self.authorize(order)
        self.assertEqual(self.funds("dan")["available"],200_000)
        self.assertEqual(self.funds("dan")["shared_total"],800_000)
        for person in self.w.members:
            self.assertEqual(self.funds(person)["committed"],80_000)
        with self.w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT SUM(amount) FROM ownership_entries").fetchone()[0],1_000_000)
            self.assertEqual(c.execute("SELECT SUM(amount) FROM ownership_entries WHERE event=?",
                                       (order["id"],)).fetchone()[0],0)

    def test_full_minimum_requires_authorized_extra(self):
        self.ten()
        n = self.request(200_000,grant=200_000)
        support.step(self.s,"bob",n,"opt-out")
        self.vote(n,"dan")
        self.w.clock.advance(7200)
        with self.assertRaises(DomainError):
            money.finalize(self.s,self.pay,"dan",n)
        with self.assertRaises(DomainError):
            self.pledge(n,20_000,"li")
        money.deposit(self.s,self.pay,"li",self.key,20_000,uid(),top_up=True)
        self.pledge(n,20_000,"li")
        self.assertEqual(self.pay_request(n)["amount"],200_000)
        self.assertEqual(self.funds("li")["committed"],80_000)
        self.assertEqual(self.funds("li")["gifts_paid"],20_000)
        self.assertEqual(self.funds()["shared_total"],820_000)

    def test_unequal_commitments_and_odd_target(self):
        self.begin("shared")
        for person,amount in zip(self.w.members,(9000,12,2000,2000,800)):
            self.deposit(person,amount)
        n = self.request(1003,grant=1003,minimum=813)
        with self.w.db.transaction() as c:
            shares = [tuple(r) for r in c.execute("""SELECT owner,baseline,amount FROM assessments
                                                 WHERE need=? ORDER BY ordinal""",(n,))]
            self.assertEqual(shares,[("alice",201,201),("bob",201,12),("cara",201,201),
                                     ("dan",200,200),("eve",200,200)])
            self.assertEqual(sum(r[1] for r in shares),1003)
            current = money.breakdown(c,support.get(c,n),"bob")
            self.assertEqual((current["assessed"],current["recipient_share"],current["net_help"]),
                             (12,200,614))
        self.vote(n,"dan")
        self.w.clock.advance(7200)
        self.assertEqual(self.pay_request(n)["amount"],814)
        self.assertEqual(self.funds()["total"],0)
        self.assertEqual(self.funds("alice")["committed"],8799)

    def test_two_contracts_one_personal_wallet(self):
        self.begin("shared")
        w = self.w
        other = activate(w,circle=w.circle(),arrangement="shared")
        money.deposit(self.s,self.pay,"bob",self.key,1000,uid(),top_up=True)
        self.assertEqual((self.funds()["wallet_available"],self.funds()["shared_total"]),(1000,0))
        def lock(term):
            return money.commit(self.s,self.pay,"bob",term,900,term)
        results = test_money.race(lambda:lock(self.key),lambda:lock(other))
        self.assertEqual(results.count(None),1)
        winner = self.key if results[0] else other
        self.assertEqual(lock(winner),results[0] or results[1])
        self.assertEqual(self.funds()["wallet_available"],100)
        self.assertEqual(self.funds()["wallet_total"],1000)
        self.assertEqual(self.funds()["commitments"][0]["term"],winner)
        self.assertEqual(self.funds("alice")["wallet_total"],0)
        self.assertEqual(self.funds("alice")["commitments"],[])
        for term in (self.key,other):
            with self.assertRaises(DomainError):
                money.settle(self.s,self.pay,"bob",term,101,uid())
        with w.db.transaction() as c:
            self.assertEqual(tuple(c.execute("SELECT SUM(balance),SUM(committed) FROM ownership_totals").fetchone()),
                             (1000,900))

    def test_concurrent_limits_count_held_activity(self):
        self.begin("shared")
        with self.w.db.transaction(True) as c:
            c.execute("UPDATE pilot_limits SET outgoing=100, member=190, funds=300, deduction=100")
        with self.assertRaises(DomainError):
            self.deposit("bob",191)
        self.deposit("bob",150)
        self.deposit("cara",150)
        with self.assertRaises(DomainError):
            self.deposit("bob",1)
        with self.assertRaises(DomainError):
            self.request(501,grant=501)
        results = test_money.race(lambda:self.request(200,grant=200),
                                  lambda:self.request(200,grant=200,who="eve"))
        self.assertEqual(results.count(None),1)
        self.assertEqual(self.funds()["shared_reserved"],80)


class SandboxChecklist(unittest.TestCase):
    def test_never_prints_credentials_or_conflates_with_real_support(self):
        from scripts.sandbox_check import inspect_boundary
        values = {"XENDIT_SECRET_KEY":"xnd_development_synthetic_private",
                  "XENDIT_BUSINESS_ID":"synthetic-business",
                  "XENDIT_CALLBACK_TOKEN":"synthetic-private-callback"}
        result = inspect_boundary(values)
        for v in values.values():
            self.assertNotIn(v,str(result))
        self.assertEqual(result["credentials"],"development format only")
        self.assertEqual(result["external_trial"],"blocked")
        self.assertIn("authorized_debit",result["missing_member_capabilities"])
        self.assertEqual(result["network_calls"],0)
        self.assertFalse(result["authorized_for_live_money"])


class Custodian(test_money.MoneySetup):
    mode = "fixture"
    destination = test_money.MoneyProvider.destination
    correct = test_money.MoneyProvider.correct

    def funded(self,*,exempt=False):
        self.begin("shared", ends=self.w.clock()+7*86400)
        for person in self.w.members:
            self.deposit(person,1000)
        self.destination()
        n = self.request(500,grant=500,minimum=400)
        if exempt:
            support.step(self.s,"bob",n,"opt-out")
        self.vote(n,"dan")
        self.w.clock.advance(7200)
        self.assertEqual(self.w.recon.run(full=True)["state"],"matched")
        return n

    def test_missing_capability_cannot_collect_or_dispatch(self):
        self.begin("shared")
        self.w.remote.capabilities = MEMBER_CAPABILITIES - {"commitment_reservation"}
        with self.assertRaisesRegex(DomainError,"commitment_reservation"):
            self.deposit("bob",1000)
        self.assertFalse(self.funds()["provider_supported"])
        self.assertEqual(self.w.remote.sends,0)

    def test_source_failure_and_release_before_no_payment(self):
        n = self.funded(exempt=True)
        self.w.remote.fail_owner = "dan"
        self.pay_request(n)
        self.w.cycle()
        self.assertEqual(self.w.remote.sends,5)
        self.assertEqual(self.funds()["shared_reserved"],0)
        self.assertEqual(self.funds()["shared_total"],5000)
        with self.w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='bob'").fetchone()[0],"available")
            self.assertEqual(c.execute("SELECT state FROM payment_orders").fetchone()[0],"failed")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM claim_events WHERE state='released'").fetchone()[0],2)
            self.assertFalse(c.execute("SELECT 1 FROM batch_dispatch").fetchone())

    def test_lost_release_reply_never_promotes_a_failed_batch_to_payout(self):
        n = self.funded()
        self.w.remote.fail_owner = "dan"
        self.w.remote.lose_release_reply = "alice"
        self.pay_request(n)
        self.w.cycle()
        self.assertEqual(self.funds()["shared_reserved"],500)
        self.assertEqual(self.w.remote.sends,5)
        self.w.clock.advance(61)
        self.w.cycle()
        self.assertEqual(self.funds()["shared_reserved"],0)
        self.assertEqual(self.w.remote.sends,5)
        self.assertEqual(self.w.remote.source_attempts,4)
        with self.w.db.transaction() as c:
            self.assertTrue(c.execute("SELECT 1 FROM batch_cancellations").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM batch_dispatch").fetchone())

    def test_emergency_before_batch_completion_stops_additional_holds(self):
        n = self.funded()
        self.w.remote.lose_source_reply = "alice"
        self.pay_request(n)
        self.w.cycle()
        self.assertEqual(self.w.remote.source_attempts,1)
        with self.w.db.transaction(True) as c:
            c.execute("INSERT INTO pauses VALUES('account','test pause','emergency',?)",(self.w.clock(),))
        self.w.clock.advance(61)
        self.w.cycle()
        self.assertEqual(self.w.remote.sends,5)
        self.assertEqual(self.w.remote.source_attempts,1)
        self.assertEqual(self.funds()["shared_reserved"],0)
        self.assertTrue(self.funds()["blocked"])

    def test_partial_external_reservation_and_readback_recovery(self):
        n = self.funded()
        self.w.remote.lose_source_reply = "cara"
        order = self.pay_request(n)
        self.w.cycle()
        self.assertEqual(self.w.remote.sends,5)
        self.assertEqual(self.funds()["shared_reserved"],500)
        states = self.funds("dan")["payments"][0]["source_status"]
        self.assertEqual(states,{"prepared":2,"unknown":1,"secured":2})
        with self.assertRaises(DomainError):
            money.cancel(self.s,self.pay,"dan",order["id"])
        self.w.clock.advance(61)
        self.w.cycle()
        self.assertEqual(self.w.remote.source_attempts,5)
        self.assertEqual(self.w.remote.sends,6)
        self.confirm(order["intent"])
        self.assertEqual(self.funds()["shared_total"],4500)
        self.assertEqual(self.w.recon.run(full=True)["state"],"matched")
        self.w.remote.member_delta.update(bob=10,dan=-10)
        self.assertEqual(self.w.recon.run(full=True)["state"],"review")
        self.assertTrue(self.funds()["blocked"])
        self.deposit("bob",100)
        self.assertEqual(self.funds()["committed"],1000)
        self.assertTrue(self.funds()["blocked"])

    def test_expiry_under_uncertainty_then_return(self):
        n = self.funded(exempt=True)
        self.w.remote.lose_response=True
        order = self.pay_request(n)
        self.w.cycle()
        self.w.clock.advance(7*86400)
        f = self.funds("alice")
        self.assertEqual((f["available"],f["committed"],f["in_flight"],f["shared_total"]),(900,100,100,400))
        self.assertEqual(f["holds"][0]["amount"],100)
        self.assertEqual(self.funds()["available"],1000)
        with self.w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='bob'").fetchone()[0],"reserved_for_request")
        self.confirm(order["intent"])
        self.assertEqual(self.w.remote.sends,6)
        self.assertEqual(self.funds("alice")["total"],900)
        self.correct(order["intent"],400,incoming=True)
        self.assertEqual(self.funds("alice")["available"],1000)
        self.assertEqual(self.funds()["shared_total"],0)
        with self.w.db.transaction() as c:
            self.assertEqual(c.execute("SELECT state FROM allowances WHERE user_id='bob'").fetchone()[0],"spent")

    def test_missing_sponsor_then_immediate_and_delayed_fees(self):
        w = self.w
        w.pay.daily_fee_hold = 25
        w.remote.payout_fee_cap = 15
        n = self.funded()
        with self.assertRaisesRegex(DomainError,"Sponsor fee coverage"):
            money.finalize(self.s,self.pay,"dan",n)
        w.remote.fund_sponsor(40)
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        order = self.pay_request(n)
        self.assertEqual(self.funds()["sponsor_available"],0)
        w.cycle()
        ref = order["intent"]
        transaction = w.remote.settle(ref,10)
        w.remote.rows[transaction]["fee"]["value_added_tax"] = 1
        w.pay.ingest(w.remote._token,w.remote.objects[ref])
        w.cycle()
        self.assertEqual(self.funds()["sponsor_available"],4)
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        w.remote.rows["fee1"]=dict(id="fee1",type="OTHER",currency="IDR",business_id=w.remote.account,
            cashflow="MONEY_OUT",status="SUCCESS",settlement_status="SETTLED",updated=iso(w.clock()),
            created=iso(w.clock()),amount=20,reference_id="daily",fee={"xendit_fee":0})
        data = FeeImport(report="synthetic-invoice",external_id="fee1",lines=[dict(intent=ref,amount=20)])
        approval = w.recon.import_fee("alice",data)["digest"]
        for who in ("alice","cara"):
            w.recon.sign_fee(who,w.cid,"fee1",approval)
        self.assertEqual(w.recon.run(full=True)["state"],"matched")
        self.assertEqual(self.funds()["sponsor_available"],9)
        self.assertEqual(self.funds()["shared_total"],4500)
        payment = self.funds("dan")["payments"][0]
        self.assertEqual((payment["fee_cap"],payment["fee_charged"],payment["fee_released"]),(40,31,9))


if __name__ == "__main__":
    unittest.main()
