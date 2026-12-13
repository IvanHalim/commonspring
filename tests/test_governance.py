from commonspring.schemas import AidRequest, CircleCreate

from .support import BaseCase


class GovernanceTests(BaseCase):
    def test_applicant_is_excluded(self):
        request = self.request()
        self.assert_domain(403, lambda: self.svc.vote("bob", request, "yes"))
        self.assertEqual(self.svc.request_detail("bob", request)["tally"]["eligible"], 4)

    def test_one_ballot_per_member_with_changes(self):
        request = self.request()
        self.svc.vote("cara", request, "yes")
        self.svc.vote("cara", request, "no")
        tally = self.svc.request_detail("alice", request)["tally"]
        self.assertEqual(tally["cast"], 1)
        self.assertEqual(tally["yes"], 0)
        self.assertEqual(tally["no"], 1)

    def test_no_early_finalization_even_with_quorum(self):
        request = self.request()
        self.svc.vote("alice", request, "yes")
        self.svc.vote("cara", request, "yes")
        self.assert_domain(409, lambda: self.svc.finalize("alice", request))

    def test_deadline_and_quorum(self):
        self.contribute()
        request = self.request()
        self.svc.vote("alice", request, "yes")
        self.svc.vote("cara", request, "abstain")
        self.clock.advance(3600)
        self.assertEqual(self.svc.finalize("dan", request)["status"], "approved")
        self.assert_domain(409, lambda: self.svc.vote("eve", request, "no"))

    def test_no_quorum_expires(self):
        request = self.request()
        self.svc.vote("alice", request, "yes")
        self.clock.advance(3600)
        self.assertEqual(self.svc.finalize("cara", request)["status"], "expired")

    def test_all_abstentions_do_not_approve(self):
        self.contribute()
        request = self.request()
        self.vote_all(request, choice="abstain")
        self.assertEqual(self.svc.finalize("alice", request)["status"], "rejected")

    def test_threshold_exactly_75_percent(self):
        self.contribute()
        request = self.request()
        for user in ["alice", "cara", "dan"]:
            self.svc.vote(user, request, "yes")
        self.svc.vote("eve", request, "no")
        self.assertEqual(self.svc.finalize("alice", request)["status"], "approved")

    def test_two_thirds_is_below_threshold(self):
        self.contribute()
        request = self.request()
        for user, choice in [("alice","yes"),("cara","yes"),("dan","no"),("eve","abstain")]:
            self.svc.vote(user, request, choice)
        self.assertEqual(self.svc.finalize("alice", request)["status"], "rejected")

    def test_new_members_cannot_vote_on_old_requests(self):
        other = self.svc.create_circle("alice", CircleCreate(name="Small circle", description="An additional private circle.", accept_rules=True, version=2))["id"]
        for user in ["bob", "cara"]:
            self.svc.join(user, self.svc.create_invite("alice", other)["token"], 2)
        request = self.svc.create_request("bob", other, AidRequest(title="A need", category="Other", summary="A sufficiently detailed request.", amount=100))["id"]
        self.svc.join("dan", self.svc.create_invite("alice", other)["token"], 2)
        self.assert_domain(403, lambda: self.svc.vote("dan", request, "yes"))

    def test_departure_preserves_denominator_and_existing_vote(self):
        request = self.request()
        self.svc.vote("cara", request, "yes")
        self.svc.leave("cara", self.circle)
        tally = self.svc.request_detail("alice", request)["tally"]
        self.assertEqual(tally["eligible"], 4)
        self.assertEqual(tally["yes"], 1)
        self.assert_domain(404, lambda: self.svc.vote("cara", request, "no"))

    def test_rejoin_does_not_restore_old_voting_right(self):
        request = self.request()
        self.svc.leave("cara", self.circle)
        self.svc.join("cara", self.svc.create_invite("alice", self.circle)["token"], 2)
        self.assert_domain(403, lambda: self.svc.vote("cara", request, "yes"))
        self.assertFalse(self.svc.request_detail("cara", request)["can_vote"])

    def test_leaving_with_request_releases_funds(self):
        self.contribute()
        request = self.approve()
        self.svc.leave("bob", self.circle)
        self.assertEqual(self.funds()["committed"], 0)
        self.assertEqual(self.svc.request_detail("alice", request)["status"], "withdrawn")
        self.assert_domain(404, lambda: self.svc.request_detail("bob", request))

    def test_final_steward_must_transfer_responsibility(self):
        self.assert_domain(409, lambda: self.svc.leave("alice", self.circle))
        nomination = self.svc._v2_seed_nomination("alice", self.circle, "cara")
        self.svc._v2_seed_endorse("dan", self.circle, nomination["id"])
        self.svc.leave("alice", self.circle)
        self.assertEqual(self.svc.circle_detail("cara", self.circle)["role"], "steward")

    def test_one_open_request_and_amount_cap(self):
        self.assert_domain(400, lambda: self.request(amount=5001))
        self.request()
        self.assert_domain(409, lambda: self.request())

    def test_reconsideration_once_with_fresh_vote(self):
        original = self.request()
        self.vote_all(original, choice="no")
        self.svc.finalize("alice", original)
        revised = self.request(reconsideration_of=original)
        self.assertEqual(self.svc.request_detail("bob", revised)["tally"]["cast"], 0)
        self.vote_all(revised, choice="no")
        self.svc.finalize("alice", revised)
        self.assert_domain(409, lambda: self.request(reconsideration_of=original))
        self.assert_domain(409, lambda: self.request(reconsideration_of=revised))

    def test_invites_single_use_expiring_and_private(self):
        token = self.svc.create_invite("alice", self.circle)["token"]
        self.clock.advance(7 * 86400)
        self.assert_domain(404, lambda: self.svc.invite_preview(token))
        self.assert_domain(404, lambda: self.svc.join("bob", token, 2))
        self.assert_domain(403, lambda: self.svc.create_invite("bob", self.circle))

    def test_circle_member_cap_enforced(self):
        small = self.svc.create_circle("alice", CircleCreate(name="Limited circle", description="Three people maximum in this circle.", member_cap=3, accept_rules=True, version=2))["id"]
        for user in ["bob","cara"]:
            self.svc.join(user, self.svc.create_invite("alice", small)["token"], 2)
        token = self.svc.create_invite("alice", small)["token"]
        self.assert_domain(409, lambda: self.svc.join("dan", token, 2))

    def test_reminder_rate_limit(self):
        self.svc.reminders("alice", self.circle)
        self.assert_domain(429, lambda: self.svc.reminders("alice", self.circle))
        self.clock.advance(86400)
        self.svc.reminders("alice", self.circle)
