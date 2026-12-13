import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from .support import BaseCase


class FundTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.appoint("cara", "dan")

    def signed(self, proposal, second="cara"):
        self.svc.authorize(second, proposal["id"], proposal["digest"])
        return proposal

    def execute(self, proposal, user="alice"):
        return self.svc.authorize(user, proposal["id"], proposal["digest"], execute=True)

    def test_contribution_idempotency_and_payload_conflict(self):
        first = self.contribute(1000)
        replay = self.contribute(1000)
        self.assertEqual(first["id"], replay["id"])
        self.assertTrue(replay["replayed"])
        self.assertEqual(self.funds()["balance"], 1000)
        self.assert_domain(409, lambda: self.contribute(900))

    def test_whole_positive_amounts_only(self):
        for amount in [0, -1, 2.3, True, "100", 10**13]:
            with self.subTest(amount=amount):
                self.assert_domain(400, lambda: self.contribute(amount))

    def test_reservation_and_payment_are_distinct(self):
        self.contribute()
        request = self.approve()
        self.assertEqual(self.funds()["balance"], 1000)
        self.assertEqual(self.funds()["committed"], 300)
        self.assertEqual(self.funds()["available"], 600)
        self.execute(self.signed(self.svc.pay("alice", request)))
        self.assertEqual(self.funds()["balance"], 700)
        self.assertEqual(self.funds()["committed"], 0)
        self.assertEqual(self.funds()["available"], 600)
        self.assertTrue(self.funds()["reconciled"])

    def test_duplicate_payment_cannot_deduct_twice(self):
        self.contribute()
        request = self.approve()
        action = self.signed(self.svc.pay("alice", request))
        self.execute(action)
        self.assertTrue(self.execute(action)["replayed"])
        self.assertEqual(self.funds()["balance"], 700)
        with self.db.transaction() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ledger WHERE kind='payout'").fetchone()[0], 1)

    def test_concurrent_duplicate_payments(self):
        self.contribute()
        request = self.approve()
        action = self.signed(self.svc.pay("alice", request))
        barrier = Barrier(2)

        def payout():
            barrier.wait()
            return self.execute(action)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: payout(), range(2)))
        self.assertEqual(sorted(r["replayed"] for r in results), [False, True])
        self.assertEqual(self.funds()["balance"], 700)

    def test_concurrent_approvals_cannot_spend_same_funds(self):
        self.contribute(1000)
        first, second = self.request("bob", 600), self.request("cara", 600)
        self.vote_all(first, "bob")
        self.vote_all(second, "cara")
        barrier = Barrier(2)

        def finalize(request):
            barrier.wait()
            return self.svc.finalize("alice", request)["status"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(finalize, [first, second]))
        self.assertEqual(sorted(results), ["approved", "unfunded"])
        self.assertEqual(self.funds()["committed"], 600)
        self.assertEqual(self.funds()["available"], 300)

    def test_concurrent_contribution_retries(self):
        barrier = Barrier(3)

        def contribute():
            barrier.wait()
            return self.contribute(1000)

        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: contribute(), range(3)))
        self.assertEqual(len({r["id"] for r in results}), 1)
        self.assertEqual(self.funds()["balance"], 1000)

    def test_passed_unfunded_request_can_be_funded_later(self):
        self.contribute(350)
        request = self.approve(amount=300)
        self.assertEqual(self.svc.request_detail("bob", request)["status"], "unfunded")
        self.assert_domain(409, lambda: self.svc.reserve_funds("alice", request))
        self.contribute(100, reference="second-contribution")
        self.svc.reserve_funds("alice", request)
        self.assertEqual(self.funds()["available"], 50)
        self.assertTrue(self.svc.reserve_funds("alice", request)["replayed"])

    def test_withdrawal_releases_reservation(self):
        self.contribute()
        request = self.approve()
        self.svc.withdraw("bob", request)
        self.assertEqual(self.funds()["committed"], 0)
        self.assertEqual(self.funds()["available"], 900)
        self.assert_domain(409, lambda: self.svc.pay("alice", request))

    def test_steward_cannot_record_own_payout(self):
        self.contribute()
        request = self.approve("alice")
        self.assert_domain(403, lambda: self.svc.pay("alice", request))
        self.appoint("dan", "cara")
        action = self.signed(self.svc.pay("cara", request), "dan")
        self.execute(action, "cara")
        self.assertEqual(self.funds()["balance"], 700)

    def test_correction_preserves_original_and_is_idempotent(self):
        original = self.contribute()
        reversal = self.svc.reverse("alice", self.circle, original["id"], "Mistyped a synthetic contribution.")
        replay = self.svc.reverse("alice", self.circle, original["id"], "Mistyped a synthetic contribution.")
        self.assertEqual(reversal["id"], replay["id"])
        self.execute(self.signed(reversal))
        self.assertTrue(self.execute(replay)["replayed"])
        self.assertEqual(self.funds()["balance"], 0)
        self.assertTrue(self.funds()["reconciled"])
        self.assertEqual(len(self.svc.ledger("alice", self.circle)), 2)

    def test_correction_cannot_consume_reservations(self):
        original = self.contribute()
        self.approve()
        self.assert_domain(409, lambda: self.svc.reverse("alice", self.circle, original["id"], "Correction would violate the reserve."))
        self.assertEqual(self.funds()["balance"], 1000)

    def test_payout_reversal_closes_request_and_reconciles(self):
        self.contribute()
        request = self.approve()
        payout = self.execute(self.signed(self.svc.pay("alice", request)))
        self.execute(self.signed(self.svc.reverse("alice", self.circle, payout["id"], "The simulated payout was recorded incorrectly.")))
        self.assertEqual(self.funds()["balance"], 1000)
        self.assertEqual(self.svc.request_detail("bob", request)["status"], "reversed")
        self.assert_domain(409, lambda: self.svc.pay("alice", request))

    def test_ledger_and_audit_are_append_only(self):
        self.contribute()
        for sql in ["UPDATE ledger SET amount=2", "DELETE FROM ledger", "DELETE FROM audit_events", "UPDATE audit_events SET event='fake'", "UPDATE circles SET approval_pct=51"]:
            with self.subTest(sql=sql):
                with self.assertRaises(sqlite3.IntegrityError):
                    with self.db.transaction(write=True) as conn:
                        conn.execute(sql)

    def test_small_balance_reserve_goal_does_not_create_money(self):
        self.contribute(50)
        self.assertEqual(self.funds()["protected_reserve"], 50)
        self.assertEqual(self.funds()["available"], 0)
        self.assertEqual(self.funds()["balance"], 50)
