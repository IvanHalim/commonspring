"""Period acceptance, completion evidence and exclusive veto capacity under real SQLite locks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

from commonspring import terms
from commonspring.domain import DomainError
from commonspring.schemas import CircleCreate
from .api_support import ApiCase
from .support import BaseCase


def activate(base, *, circle=None, commits=(), **kwargs):
    """Complete a fresh period's real consent sequence using a deterministic test clock."""
    circle = circle or base.circle
    now = base.clock()
    kwargs.setdefault("ends", terms.anniversary(now))
    with base.db.transaction(True) as c:
        key = terms.create(c, "alice", circle, terms.Draft(**kwargs), now)
        version = c.execute("SELECT version FROM terms WHERE id=?", (key,)).fetchone()[0]
        for who in commits:
            version = terms.act(c, who, key, "commit", version, now)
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

    def mature(self):
        key = activate(self)
        self.clock.value = terms.anniversary(self.clock())
        self.assertEqual(self.view(key)["state"], "ended")
        return key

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

    def test_calendar_boundary_late_admission_and_no_history_inference(self):
        self.clock.value = int(datetime.fromisoformat("2028-02-29T12:00:00+00:00").timestamp())
        self.svc.leave("eve", self.circle)
        expected = int(datetime.fromisoformat("2029-02-28T12:00:00+00:00").timestamp())
        self.contribute(1000000)
        key = activate(self, ends=expected)
        self.assertEqual(terms.page(self.svc, "alice", term=key)["holding"], "none")
        self.clock.advance(1)
        self.svc.join("eve", self.svc.create_invite("alice", self.circle)["token"], 2)
        self.do(key, "join", "eve")
        self.clock.value = expected - 1
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "none")
        self.clock.advance(1)
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "available")
        self.assertEqual(terms.page(self.svc, "eve", term=key)["holding"], "none")
        self.assert_domain(409, lambda: self.do(key, "commit", "bob"))

    def test_late_confirmed_obligation_never_joins_an_active_period(self):
        from commonspring.money import deposit
        from .provider_fixture import World
        w = World(self.temp.name)
        start = int(datetime.fromisoformat("2028-01-01T00:00:00+00:00").timestamp())
        w.clock.value = start
        key = activate(w, circle=w.cid, monthly=100)
        # Each obligation uses a confirmed source. The last one settles remotely
        # while the app is offline, then arrives after activation of the successor.
        for month in range(1, 13):
            w.clock.value = int(datetime.fromisoformat(f"2028-{month:02d}-01T00:00:00+00:00").timestamp())
            ref = deposit(w.s, w.pay, "bob", key, 100, f"agreement-payment-{month}")["id"]
            w.cycle()
            w.remote.settle(ref)
            if month < 12:
                w.pay.ingest(w.remote._token, w.remote.objects[ref])
                w.cycle()
        w.clock.value = terms.anniversary(start)
        self.assertEqual(terms.page(w.s, "bob", term=key)["holding"], "none")
        successor = activate(w, circle=w.cid, veto=True)
        for _ in range(2):
            w.pay.ingest(w.remote._token, w.remote.objects[ref])
            w.cycle()
        result = terms.page(w.s, "bob", term=successor)
        self.assertEqual(result["holding"], "available")
        self.assertEqual(result["term"]["committed"], 0)
        with w.db.transaction(True) as c:
            self.assertFalse(terms.can_consume(c, successor, "bob", w.clock()))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM tokens WHERE user_id='bob'").fetchone()[0], 1)

    def test_release_and_next_commitment_at_exact_boundary(self):
        self.mature()
        first = activate(self, ends=self.clock()+terms.DAY, veto=True, commits=["bob"])
        next_key = self.create(self.another(), veto=True)
        self.clock.advance(terms.DAY-1)
        self.assert_domain(409, lambda: self.do(next_key, "commit", "bob"))
        self.clock.advance(1)
        self.assertTrue(all(r == "ok" for r in self.race(lambda: self.view(first),
                           lambda: self.do(next_key, "commit", "bob"))))
        with self.db.transaction() as c:
            self.assertFalse(terms.can_consume(c, first, "bob", self.clock()))
            self.assertEqual(dict(c.execute("SELECT term,state FROM commitments WHERE user_id='bob'")),
                             {first: "released", next_key: "held"})
            self.assertEqual(c.execute("SELECT COUNT(DISTINCT token) FROM commitments").fetchone()[0], 1)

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

    def test_commitment_revision_and_concurrent_activation_withdrawal(self):
        self.mature()
        key = self.create(veto=True)
        old = self.ready(key)
        self.do(key, "commit", "bob")
        self.assert_domain(409, lambda: self.do(key, "activate", version=old))
        self.assertEqual(self.view(key)["accepted"], 0)
        new = self.ready(key)
        self.assertGreater(new, old)
        self.assertEqual(self.view(key)["committed"], 1)
        self.assertEqual(self.view(key)["my_choice"], None)
        self.assertCountEqual(self.race(lambda: self.do(key, "activate", version=new),
                                        lambda: self.do(key, "withdraw", "bob", new)), ["ok", "conflict"])
        state = self.view(key, "bob")
        self.assertIn((state["state"], state["my_choice"], state["accepted"]),
                      [("active", "committed", 5), ("draft", "released", 0)])
        with self.db.transaction() as c:
            self.assertEqual(10, c.execute("SELECT COUNT(*) FROM term_acceptances WHERE term=?", (key,)).fetchone()[0])

    def test_roster_changes_and_unavailable_commitment_invalidate_activation(self):
        self.mature()
        key = self.create(veto=True)
        self.do(key, "commit", "bob")
        old = self.ready(key)
        self.svc.leave("eve", self.circle)
        self.assert_domain(409, lambda: self.do(key, "activate", version=old))
        self.svc.join("eve", self.svc.create_invite("alice", self.circle)["token"], 2)
        new = self.ready(key)
        with self.db.transaction(True) as c:
            c.execute("UPDATE tokens SET flagged=1 WHERE user_id='bob'")
        self.assert_domain(409, lambda: self.do(key, "activate", version=new))
        self.assertEqual(self.view(key)["state"], "ready")
        self.do(key, "cancel")
        self.assertEqual(self.view(key, "bob")["my_choice"], "released")

    def test_exclusive_holds_expiry_and_decline(self):
        self.mature()
        a, b = self.create(veto=True), self.create(self.another(), veto=True)
        self.assertCountEqual(self.race(lambda: self.do(a, "commit", "bob"),
                                        lambda: self.do(b, "commit", "bob")), ["ok", "conflict"])
        self.assertEqual(self.view(a)["committed"] + self.view(b)["committed"], 1)
        self.clock.advance(7*terms.DAY)
        self.assertEqual(self.view(a)["state"], "expired")
        self.assertEqual(terms.page(self.svc, "bob", term=b)["holding"], "available")
        key = self.create(veto=True)
        self.do(key, "decline", "bob")
        self.assertEqual(self.view(key, "bob")["my_choice"], "declined")
        v = self.ready(key)
        self.assertCountEqual(self.race(lambda: self.do(key, "activate", version=v),
                                        lambda: self.do(key, "activate", version=v)), ["ok", "conflict"])
        self.assert_domain(409, lambda: self.do(key, "commit", "bob"))
        with self.db.transaction() as c:
            self.assertTrue(terms.eligible(c, key, "bob", self.clock()))
            self.assertFalse(terms.can_consume(c, key, "bob", self.clock()))

    def test_overlapping_completions_replay_full_capacity_and_new_year(self):
        first, second = activate(self), activate(self, circle=self.another())
        self.clock.value = terms.anniversary(self.clock())
        self.race(lambda: self.view(first), lambda: self.view(second))
        with self.db.transaction() as c:
            self.assertCountEqual([r[0] for r in c.execute("SELECT outcome FROM veto_evaluations WHERE user_id='bob'")],
                                  ["earned", "overlapping participation"])
        self.db.initialize()
        capacity = activate(self)
        b = self.another()
        active = activate(self, circle=b, veto=True, commits=["bob", "cara", "dan"],
                          ends=terms.anniversary(self.clock())+100)
        self.clock.value = terms.anniversary(self.clock())
        with self.db.transaction(True) as c:
            terms.consume(c, active, "bob", "grant one", self.clock())
            terms.consume(c, active, "bob", "grant one", self.clock())
            self.assertFalse(terms.can_consume(c, active, "bob", self.clock()))
        self.assertIn("at capacity", self.view(capacity, "bob")["progress"])
        self.assertEqual(self.view(active)["committed"], 3)
        self.assertEqual(self.view(active)["exercisable"], 2)
        self.assertEqual(self.view(active)["used"], 1)
        self.clock.advance(100)
        self.assertEqual(terms.page(self.svc, "bob", term=active)["holding"], "none")
        self.assertEqual(terms.page(self.svc, "cara", term=active)["holding"], "available")
        self.view(capacity)
        next_term = activate(self)
        self.clock.value = terms.anniversary(self.clock())
        self.assertEqual(terms.page(self.svc, "bob", term=next_term)["holding"], "available")
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM tokens WHERE user_id='bob'").fetchone()[0], 2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM term_events WHERE event='released' AND term=?", (active,)).fetchone()[0], 2)

    def test_departure_suspension_and_unanimous_early_end(self):
        self.mature()
        key = activate(self, veto=True, commits=["bob", "cara"], monthly=100)
        self.svc.leave("bob", self.circle)
        former = self.view(key, "bob")
        self.assertEqual(former["roster"], ["Bob"])
        self.assertEqual(former["dues"], {})
        self.assertFalse(former["actions"])
        self.assertEqual(former["my_choice"], "committed")
        self.assertEqual(self.view(key)["exercisable"], 1)
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=0 WHERE circle_id=? AND user_id='cara'", (self.circle,))
            self.assertFalse(terms.can_consume(c, key, "cara", self.clock()))
            c.execute("UPDATE memberships SET active=1 WHERE circle_id=? AND user_id='cara'", (self.circle,))
            self.assertTrue(terms.can_consume(c, key, "cara", self.clock()))
        for user in ("alice", "cara", "dan"):
            self.do(key, "terminate", user)
        self.assertEqual(self.view(key)["state"], "active")
        self.do(key, "terminate", "eve")
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "available")
        self.assertIn("ended early", self.view(key)["progress"])
        self.assertEqual(self.view(key)["dues"], {})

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
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "available")
        for who in ("cara", "dan"):
            self.assertEqual(terms.page(self.svc, who, term=key)["holding"], "none")
        with self.db.transaction(True) as c:
            # Inject the same remaining-principal change as a confirmed external refund.
            c.execute("UPDATE source_contributions SET remaining=0 WHERE id=?", (receipt["id"],))
            terms.receipt_changed(c, key, "bob", self.clock())
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "review")

    def test_correction_restores_original_only_and_early_termination_no_credit(self):
        source = self.mature()
        key = activate(self, veto=True, commits=["bob"])
        with self.db.transaction(True) as c:
            terms.consume(c, key, "bob", "invalid grant", self.clock())
            terms.correct_use(c, key, "bob", "invalid grant", self.clock(), "procedural case")
            self.assertTrue(terms.can_consume(c, key, "bob", self.clock()))
            terms.correct_award(c, source, "bob", self.clock(), "award case")
            self.assertFalse(terms.can_consume(c, key, "bob", self.clock()))
        for user in self.users:
            self.do(key, "terminate", user)
        self.assertEqual(terms.page(self.svc, "bob", term=key)["holding"], "none")

    def test_strict_policy_and_cross_circle_privacy(self):
        for invalid in (dict(arrangement="personal", veto=True), dict(arrangement="hybrid"),
                        dict(urgent=True), dict(veto=True, urgent=True, urgent_hours=48),
                        dict(arrangement="shared", personal_pct=20), dict(cooldown=0), dict(monthly=True)):
            with self.assertRaises(ValueError):
                terms.Draft(ends=self.clock()+10000, **invalid)
        self.assert_domain(409, lambda: self.create(starts=self.clock()-1))
        circle = self.svc.create_circle("alice", CircleCreate(
            name="Separate", description="No shared members here.", accept_rules=True, version=2))["id"]
        key = self.create(circle)
        self.assert_domain(404, lambda: self.view(key, "bob"))
        self.assert_domain(404, lambda: self.do(key, "finalize", "eve"))

    def test_older_restore_does_not_unlock_spent_or_held_token(self):
        from cryptography.fernet import Fernet
        from commonspring import recovery
        from commonspring.db import Database
        from commonspring.money import deposit
        self.mature()
        key = activate(self, veto=True, commits=["bob", "cara", "dan"], arrangement="hybrid", personal_pct=80)
        deposit(self.svc, None, "alice", key, 10001, "test-receipt")
        with self.db.transaction(True) as c:
            terms.consume(c, key, "dan", "first-grant", self.clock())
        secret = Fernet.generate_key()
        saved = self.path.parent / "backup.fernet"
        restored = self.path.parent / "new.sqlite3"
        recovery.backup(self.path, saved, secret)
        with self.db.transaction(True) as c:
            terms.consume(c, key, "bob", "other-grant", self.clock())
        recovery.restore(saved, restored, secret, now=self.clock())
        copy = Database(restored)
        copy.initialize()
        with copy.transaction(True) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM tokens").fetchone()[0], 5)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM commitments WHERE state='consumed'").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT balance FROM ownership_totals WHERE owner='alice'").fetchone()[0], 8000)
            self.assert_domain(409, lambda: terms.consume(c, key, "bob", "replay", self.clock()))
            self.assert_domain(409, lambda: terms.tick(c, terms.anniversary(self.clock())))
        self.assertEqual(self.view(key)["used"], 2)


class AgreementApi(ApiCase):
    def test_explicit_acceptance_and_step_up_private_projection(self):
        activate(self)
        self.clock.value = terms.anniversary(self.clock())
        self.sign_in("alice")
        url = f"/circles/{self.circle}/terms"
        invalid = self.post(url, {"ends": self.clock()+3600, "arrangement": "personal", "veto": True})
        self.assertEqual(invalid.status_code, 422)
        creation = self.post(url, {"ends": self.clock()+3600, "arrangement": "hybrid", "personal_pct": 80,
                                   "veto": True, "cap": True})
        self.assertEqual(creation.status_code, 200, creation.text)
        key, version = creation.json()["id"], creation.json()["version"]
        path = f"/terms/{key}"
        data = {"version": version}
        self.assertEqual(self.post(path+"/commit", data).status_code, 403)
        self.assertEqual(self.client.get("/api"+path).json()["holding"], "available")
        self.enroll_current()
        held = self.post(path+"/commit", data)
        self.assertEqual(held.status_code, 200, held.text)
        data["version"] = held.json()["version"]
        self.assertEqual(self.post(path+"/finalize", data).status_code, 200)
        self.assertEqual(self.post(path+"/accept", data).status_code, 200)
        self.sign_in("bob")
        view = self.client.get("/api"+path).json()
        self.assertEqual(view["holding"], "available")
        self.assertEqual(view["term"]["committed"], 1)
        self.assertIsNone(view["term"]["my_choice"])
        self.assertNotIn("commitments", view["term"])
        self.assertEqual(view["term"]["accepted"], 1)
        self.assertEqual(self.post(path+"/cancel", data).status_code, 409)
        self.assertEqual(self.post(path+"/accept", data).status_code, 200)
        self.assertEqual(self.client.get("/api"+url).json()["terms"][0]["accepted"], 2)
