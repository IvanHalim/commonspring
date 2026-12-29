"""Synthetic five-member policy 6 agreement, through real service methods."""
from commonspring import independent, money, support, terms
from commonspring.payments import Payments
from commonspring.schemas import Vote
from .support import BaseCase, PASSWORD_HASH
from .test_five_legacy import month
from .test_support_v4 import application, APPROVE, DAY


class FairCase(BaseCase):
    staff = ("primary", "backup", "appeal", "first", "second")

    def setUp(self):
        super().setUp()
        self.clock.value = month(1)
        self.pay = Payments(self.svc, None, self.svc.protection, None)
        self.appoint("dan", "cara")
        self.appoint("cara", "dan")
        with self.db.transaction(True) as c:
            for user in self.staff:
                c.execute("INSERT INTO users VALUES (?,?,?,?,?)",
                          (user, user, user+"@example.test", PASSWORD_HASH, self.clock()))
            for user in (*self.staff, *self.users):
                c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,X'00',1,?)",
                          (user, self.clock()))
            independent.configure(c, self.circle, *self.staff, self.clock())

    def start(self, monthly=100000, exposure=500000, **options):
        now = self.clock()
        options.setdefault("ends", terms.anniversary(now))
        with self.db.transaction(True) as c:
            self.key = terms.create(c, "alice", self.circle,
                terms.Draft(policy_version=6, monthly=monthly, **options), now)
            self.version = terms._term(c, self.key)["version"]
            terms.act(c, "alice", self.key, "finalize", self.version, now)
            for user in self.users:
                budget = exposure[user] if isinstance(exposure, dict) else exposure
                terms.act(c, user, self.key, "accept", self.version, now, exposure=budget)
            terms.act(c, "alice", self.key, "activate", self.version, now)
        return self.key

    def fund(self, months=3, amount=100000):
        for _ in range(months):
            m = terms._date(self.clock()).month
            for who in self.users:
                if amount:
                    money.deposit(self.svc, self.pay, who, self.key, amount, f"monthly-{m}")
            self.clock.value = month(m+1)

    def apply(self, target=400000, minimum=100000, **options):
        options.setdefault("grant_amount", target)
        options.setdefault("deadline", self.clock()+20*DAY)
        applicant = options.pop("who", "bob")
        return support.open_need(self.svc, applicant, self.key,
            application(self, target=target, minimum=minimum, **options))["id"]

    def review(self, key, maximum=100000):
        return independent.decide(self.svc, "primary", key, independent.Decision(
            result="approve", reason="Verified synthetic receipt and beneficiary.",
            maximum=maximum, expires=self.clock()+21*DAY))

    def verify(self, key):
        return support.step(self.svc, "alice", key, "verify", APPROVE)

    def approve(self, key):
        self.verify(key)
        for user in self.users:
            if user != "bob":
                support.step(self.svc, user, key, "vote", Vote(choice="yes"))
        self.clock.advance(9*DAY)

    def item(self, key, who="bob"):
        return next(r for r in support.page(self.svc, who, self.key)["items"] if r["id"] == key)

    def confirm(self, key):
        offer = self.item(key)["offer"]
        return money.respond(self.svc, "bob", key, offer["digest"], True)

    def payout(self, key):
        self.confirm(key)
        order = money.finalize(self.svc, self.pay, "bob", key)
        for user in ("cara", "dan"):
            money.sign(self.svc, self.pay, user, order["id"], order["digest"])
        return order

    def leave_term(self, user="bob", basis="ordinary"):
        with self.db.transaction(True) as c:
            return terms.exit_action(c, user, self.key, terms.ExitRequest(
                version=self.version, basis=basis), self.clock())
