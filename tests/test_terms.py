"""Period acceptance, consent and per-contract allowances under real SQLite locks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

from commonspring import terms
from commonspring.domain import DomainError
from commonspring.schemas import CircleCreate
from .api_support import ApiCase
from .support import BaseCase


def activate(base, *, circle=None, **kwargs):
    """Complete a fresh period's real consent sequence using a deterministic test clock."""
    circle = circle or base.circle
    now = base.clock()
    kwargs.setdefault("ends", terms.anniversary(now))
    with base.db.transaction(True) as c:
        key = terms.create(c, "alice", circle, terms.Draft(**kwargs), now)
        version = c.execute("SELECT version FROM terms WHERE id=?", (key,)).fetchone()[0]
        terms.act(c, "alice", key, "finalize", version, now)
        for who, in c.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active", (circle,)).fetchall():
            terms.act(c, who, key, "accept", version, now)
        terms.act(c, "alice", key, "activate", version, now)
        return key


class Agreements(BaseCase):
    def another(self):
        key = self.svc.create_circle("alice", CircleCreate(
            name="Overlap", description="A separate agreement and fund.", accept_rules=True, version=2))["id"]
        for who in self.users[1:]:
            self.svc.join(who, self.svc.create_invite("alice", key)["token"], 2)
        return key

    def create(self, circle=None, **kw):
        kw.setdefault("ends", self.clock() + 30*terms.DAY)
        with self.db.transaction(True) as c:
            return terms.create(c, "alice", circle or self.circle, terms.Draft(**kw), self.clock())

    def view(self, key, who="alice"):
        return terms.page(self.svc, who, term=key)["term"]

    def do(self, key, action, who="alice", version=None):
        with self.db.transaction(True) as c:
            if version is None:
                version = c.execute("SELECT version FROM terms WHERE id=?", (key,)).fetchone()[0]
            return terms.act(c, who, key, action, version, self.clock())

    def ready(self, key):
        v = self.do(key, "finalize")
        for who in self.users:
            self.do(key, "accept", who, v)
        return v

    def race(self, *calls):
        barrier = Barrier(len(calls))

        def run(call):
            barrier.wait()
            try:
                call()
            except DomainError:
                return "conflict"
            return "ok"

        with ThreadPoolExecutor(max_workers=len(calls)) as work:
            return list(work.map(run, calls))

    def test_scheduled_start_cannot_be_backdated(self):
        start = self.clock()+3600
        scheduled = activate(self, starts=start, ends=terms.anniversary(start))
        with self.db.transaction() as c:
            self.assertFalse(terms.eligible(c, scheduled, "bob", self.clock()))
            self.assertTrue(terms.eligible(c, scheduled, "bob", start))
        delayed = self.create(self.another(), starts=start)
        v = self.ready(delayed)
        self.clock.value = start+1
        self.assert_domain(409, lambda: self.do(delayed, "activate", version=v))
        self.assertEqual(self.view(delayed)["state"], "expired")


    def test_frozen_consent_and_roster_changes(self):
        key = self.create()
        version = self.ready(key)
        self.svc.leave("eve",self.circle)
        self.assert_domain(409,lambda:self.do(key,"activate",version=version))
        self.assertEqual(self.view(key)["state"],"draft")
        self.assertEqual(self.view(key)["accepted"],0)
        self.do(key,"finalize")
        for user in self.users[:-1]:
            self.do(key,"accept",user)
        self.assertCountEqual(self.race(lambda:self.do(key,"activate"), lambda:self.do(key,"cancel")), ["ok","conflict"])
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM term_acceptances WHERE term=? AND version=?",
                                       (key,version)).fetchone()[0],5)

    def test_calendar_late_admission_expiry_renewal_and_two_circles(self):
        self.clock.value = int(datetime.fromisoformat("2028-02-29T12:00:00+00:00").timestamp())
        expected = int(datetime.fromisoformat("2029-02-28T12:00:00+00:00").timestamp())
        self.assertEqual(terms.anniversary(self.clock()),expected)
        self.svc.leave("eve",self.circle)
        key = activate(self)
        other = activate(self,circle=self.another())
        self.svc.join("eve",self.svc.create_invite("alice",self.circle)["token"],2)
        self.assertIsNone(self.view(key,"eve")["allowance"])
        self.do(key,"join","eve")
        self.assert_domain(409,lambda:self.do(key,"join","eve"))
        self.assertEqual(self.view(key,"eve")["allowance"],"available")
        self.assertEqual(self.view(other,"eve")["allowance"],"available")
        self.clock.value = expected
        self.assertEqual(self.view(key,"eve")["allowance"],"expired")
        fresh = activate(self)
        self.assertEqual(self.view(fresh,"eve")["allowance"],"available")
        with self.db.transaction() as c:
            self.assertFalse(c.execute("SELECT 1 FROM ownership_totals WHERE term=?", (fresh,)).fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM tokens").fetchone())

    def test_departure_suspension_and_unanimous_early_end(self):
        key = activate(self,monthly=100)
        self.svc.leave("bob",self.circle)
        former = self.view(key, "bob")
        self.assertEqual(former["roster"], ["Bob"])
        self.assertEqual(former["dues"], {})
        self.assertEqual(former["actions"],["exit"])
        self.svc.join("bob",self.svc.create_invite("alice",self.circle)["token"],2)
        self.assert_domain(409,lambda:self.do(key,"join","bob"))
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=0 WHERE user_id='cara'")
            self.assertFalse(terms.eligible(c,key,"cara",self.clock()))
            c.execute("UPDATE memberships SET active=1 WHERE user_id='cara'")
            self.assertTrue(terms.eligible(c,key,"cara",self.clock()))
        for user in ("alice","cara","dan"):
            self.do(key,"terminate",user)
        self.assertEqual(self.view(key)["state"],"active")
        self.do(key,"terminate","eve")
        self.assertEqual(self.view(key,"bob")["allowance"],"expired")
        self.assertEqual(self.view(key)["dues"],{})

    def test_exit_requires_independent_review_and_releases_actual_remainder(self):
        from commonspring import money
        from commonspring.payments import Payments
        pay=Payments(self.svc,None,self.svc.protection,None)
        key=activate(self)
        money.deposit(self.svc,None,"bob",key,12000,"first-deposit")
        self.svc.leave("bob",self.circle)
        self.assertEqual(money.view(self.svc,pay,"bob",key)["committed"],12000)
        with self.db.transaction(True) as c:
            ref=terms.exit_action(c,"bob",key,terms.ExitRequest(version=1,basis="hardship"),self.clock())
            review=terms.ExitReview(version=1,exit_id=ref,approve=True)
        for who in ("bob","eve"):
            with self.assertRaises(DomainError), self.db.transaction(True) as c:
                terms.exit_action(c,who,key,review,self.clock())
        self.assertNotIn("hardship",str(self.view(key,"eve")["exits"]))
        with self.db.transaction(True) as c:
            terms.exit_action(c,"alice",key,review,self.clock())
        self.assertEqual(money.view(self.svc,pay,"bob",key)["available"],12000)
        self.assertEqual(self.view(key,"bob")["allowance"],"expired")

    def test_private_monthly_adjustment_verified_receipts_and_refund(self):
        from commonspring.money import deposit
        self.clock.value = int(datetime.fromisoformat("2027-01-01T00:00:00+00:00").timestamp())
        key = activate(self, monthly=100)
        with self.db.transaction(True) as c:
            adjustment = terms.Adjustment(version=1, period="2027-02", reason="PRIVATE ADJUSTMENT", amount=0)
            ref = terms.adjust(c, "bob", key, adjustment, self.clock(), self.svc.protection)
            review = terms.Review(version=1, adjustment=ref)
            with self.assertRaises(DomainError):
                terms.review_adjustment(c, "bob", key, "approve", review, self.clock())
            terms.review_adjustment(c, "alice", key, "approve", review, self.clock())
        self.assertNotIn("PRIVATE ADJUSTMENT", str(self.view(key, "cara")))
        self.assertIn("PRIVATE ADJUSTMENT", str(self.view(key, "bob")))
        self.assertEqual(len(self.view(key, "bob")["dues"]), 12)
        deposit(self.svc, None, "cara", key, 1000000, "single-large")
        for month in range(1, 13):
            self.clock.value = int(datetime.fromisoformat(f"2027-{month:02d}-01T00:00:00+00:00").timestamp())
            deposit(self.svc, None, "dan", key, 99, "underpaid-" + str(month))
            if month != 2:
                receipt = deposit(self.svc, None, "bob", key, 100, "enough-" + str(month))
        self.clock.value = int(datetime.fromisoformat("2028-01-01T00:00:00+00:00").timestamp())
        self.assertEqual(self.view(key,"bob")["dues"]["2027-02"]["due"],0)
        self.assertEqual(self.view(key,"bob")["dues"]["2027-12"]["paid"],100)
        self.assertEqual(self.view(key,"dan")["dues"]["2027-12"]["paid"],99)
        with self.db.transaction(True) as c:
            c.execute("UPDATE source_contributions SET remaining=0 WHERE id=?", (receipt["id"],))
        self.assertEqual(self.view(key,"bob")["dues"]["2027-12"]["paid"],0)
        self.assertEqual(self.view(key,"bob")["allowance"],"expired")

    def test_strict_policy_and_cross_circle_privacy(self):
        for invalid in (dict(arrangement="personal", veto=True), dict(arrangement="hybrid"),
                        dict(large_threshold=-1), dict(opt_out_hours=0),
                        dict(arrangement="shared", personal_pct=20), dict(cooldown=0), dict(monthly=True)):
            with self.assertRaises(ValueError):
                terms.Draft(ends=self.clock()+10000, **invalid)
        self.assert_domain(409, lambda: self.create(starts=self.clock()-1))
        circle = self.svc.create_circle("alice", CircleCreate(
            name="Separate", description="No shared members here.", accept_rules=True, version=2))["id"]
        key = self.create(circle)
        self.assert_domain(404, lambda: self.view(key, "bob"))
        self.assert_domain(404, lambda: self.do(key, "finalize", "eve"))

class AgreementApi(ApiCase):
    def test_explicit_acceptance_and_step_up_private_projection(self):
        activate(self)
        self.clock.value = terms.anniversary(self.clock())
        self.sign_in("alice")
        url = f"/circles/{self.circle}/terms"
        invalid = self.post(url, {"ends": self.clock()+3600, "arrangement": "personal", "veto": True})
        self.assertEqual(invalid.status_code, 422)
        creation = self.post(url, {"ends": self.clock()+3600, "arrangement": "hybrid", "personal_pct": 80,
                                   "cap": True})
        self.assertEqual(creation.status_code, 200, creation.text)
        key, version = creation.json()["id"], creation.json()["version"]
        path = f"/terms/{key}"
        data = {"version": version}
        self.assertEqual(self.post(path+"/decline",data).status_code,404)
        self.assertEqual(self.post("/needs/unknown/veto",{}).status_code,404)
        self.assertEqual(self.post(path+"/commit",data).status_code,403)
        self.enroll_current()
        self.assertEqual(self.post(path+"/commit",data).status_code,422)
        self.assertEqual(self.post(path+"/finalize", data).status_code, 200)
        self.assertEqual(self.post(path+"/accept", data).status_code, 200)
        self.sign_in("bob")
        view = self.client.get("/api"+path).json()
        self.assertIsNone(view["term"]["allowance"])
        self.assertNotIn("commitments", view["term"])
        self.assertEqual(view["term"]["accepted"], 1)
        self.assertEqual(self.post(path+"/cancel", data).status_code, 409)
        self.assertEqual(self.post(path+"/accept", data).status_code, 200)
        self.assertEqual(self.client.get("/api"+url).json()["terms"][0]["accepted"], 2)
