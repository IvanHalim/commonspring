"""Service-level control for the original five-person departure, without any new gates."""
from datetime import datetime, timezone
from commonspring import money, terms, support
from commonspring.payments import Payments
from commonspring.schemas import Vote
from .support import BaseCase
from .test_terms import activate
from .test_support_v4 import application, APPROVE, DAY


def month(number):
    return int(datetime(2027, number, 1, tzinfo=timezone.utc).timestamp())


class LegacyFive(BaseCase):
    def test_five_original_payment_then_departure(self):
        self.clock.value = month(1)
        self.appoint("dan", "cara")
        pay = Payments(self.svc, None, self.svc.protection, None)
        with self.db.transaction(True) as c:
            for signer in ("alice", "dan"):
                c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,X'00',1,?)",
                          (signer, self.clock()))
        term = activate(self, monthly=100000)
        for m in range(1, 4):
            self.clock.value = month(m)
            for user in self.users:
                money.deposit(self.svc, pay, user, term, 100000, f"deposit-{m}")
        self.clock.value = month(4)
        key = support.open_need(self.svc, "bob", term, application(
            self, target=400000, minimum=100000, grant_amount=400000))["id"]
        support.step(self.svc, "alice", key, "verify", APPROVE)
        for user in self.users:
            if user != "bob":
                support.step(self.svc, user, key, "vote", Vote(choice="yes"))
        self.clock.advance(9*DAY)
        order = money.finalize(self.svc, pay, "bob", key)
        self.assertEqual(order["amount"], 400000)
        for user in ("alice", "dan"):
            money.sign(self.svc, pay, user, order["id"], order["digest"])
        with self.db.transaction(True) as c:
            exit_id = terms.exit_action(c, "bob", term, terms.ExitRequest(
                version=1, basis="agreed termination"), self.clock())
            self.assertTrue(terms.eligible(c, term, "bob", self.clock()))
            terms.exit_action(c, "alice", term, terms.ExitReview(
                version=1, exit_id=exit_id, approve=True), self.clock())
            self.assertEqual(dict(c.execute("SELECT owner,amount FROM allocations WHERE need=? AND state='paid'",
                                            (key,))), dict.fromkeys(self.users, 80000))
        self.assertEqual(money.view(self.svc, pay, "bob", term)["available"], 220000)
