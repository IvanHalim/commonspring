"""Private, outside-circle decisions and their payment consequences."""
from commonspring import fair, independent, money, review, support
from commonspring.schemas import Body, CaseFile, ConflictRuling, Decision, Empty, Statement, Vote
from .fair_fixture import FairCase, DAY
from .test_support_v4 import NOTE, STATEMENT, race


class Independent(FairCase):
    def ready(self, months=3, **options):
        self.start()
        self.fund(months)
        return self.apply(**options)

    def tick(self):
        with self.db.transaction(True) as c:
            support.tick(c, self.clock())

    def report(self, need, user="eve", **options):
        return self.svc.file_case(user, self.circle, CaseFile(
            category="misuse", allegation="Please verify this synthetic expense.",
            requested="Review urgently.", evidence="Private synthetic evidence.",
            link_kind="need", link_id=need, **options))["id"]

    def act(self, case, action, data=Empty(), actor="primary"):
        return self.svc.case_step(actor, case, action, data)

    def case_id(self, user="primary"):
        return self.svc.list_cases(user)["items"][0]["id"]

    def usage(self, pending, settled=0):
        with self.db.transaction() as c:
            t = support.get_term(c, self.key)
            self.assertEqual(fair.usage(c, t, "bob"), dict(pending=pending, settled=settled))

    def test_appointments_are_scoped_and_coverage_is_required_at_activation(self):
        independent.availability(self.svc, "appeal", False)
        self.assert_domain(409, self.start)
        with self.db.transaction() as c:
            self.assertFalse(c.execute("SELECT 1 FROM terms").fetchone())
            self.assertEqual(c.execute("SELECT COUNT(*) FROM memberships").fetchone()[0], 5)
        independent.availability(self.svc, "appeal", True)
        self.start()
        self.assert_domain(403, lambda: independent.availability(self.svc, "alice", False))
        with self.db.transaction() as c:
            t = support.get_term(c, self.key)
            self.assertEqual(independent.settlement_signers(c, t, "bob", self.clock()), {"first", "second"})

    def test_exact_tenth_snapshot_and_log_scoped_evidence_without_membership(self):
        k = self.ready(target=150000)
        money.deposit(self.svc, self.pay, "alice", self.key, 150000, "later-deposit")
        case = self.case_id()
        item = self.svc.case_detail("primary", case)
        self.assertEqual(item["review_plan"]["capacity"], 1500000)
        self.assertEqual(item["decision_due"], self.clock() + 7*DAY)
        self.assertEqual(item["due_at"], review.due(self.clock(), "standard"))
        self.assertEqual(self.svc.channels("primary"), [])
        self.assertEqual(self.svc.notifications("primary")[0]["message"], "A private case has an update.")
        self.assertNotIn(STATEMENT, str(self.svc.notifications("primary")))
        self.assert_domain(404, lambda: support.page(self.svc, "primary", self.key))
        self.assert_domain(404, lambda: self.svc.case_detail("first", case))
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "backup", k))
        self.assertIn(STATEMENT, str(support.read_evidence(self.svc, "primary", k)))
        with self.db.transaction() as c:
            self.assertEqual([r[0] for r in c.execute("SELECT action FROM review_access ORDER BY id")],
                             ["assigned", "case", "evidence"])
        self.assert_domain(403, lambda: independent.decide(self.svc, "alice", k,
            independent.Decision(result="approve", reason=NOTE.body)))
        self.review(k)
        self.assert_domain(404, lambda: self.svc.case_detail("primary", case))
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "primary", k))
        self.assertFalse(self.svc.list_cases("primary")["items"])
        self.assertFalse(self.svc.notifications("primary"))
        self.assertEqual(self.svc.case_detail("bob", case)["authorization"]["result"], "approve")

    def test_repeated_beneficiary_and_revision_have_private_links(self):
        first = self.ready(target=149999)
        self.assertFalse(self.svc.list_cases("primary")["items"])
        support.step(self.svc, "bob", first, "cancel")
        second = self.apply(target=100000)
        plan = self.svc.case_detail("primary", self.case_id())["review_plan"]
        self.assertEqual(plan["need"], second)
        self.assertIn("30 days", str(plan["triggers"]))
        self.assertIn(first, str(plan["links"]))
        self.assertIn("Revision", str(plan["links"]))
        self.assertNotIn(first, str(self.svc.notifications("eve")))

    def test_stricter_review_thresholds_are_frozen_with_consent(self):
        self.start(monthly=0, schedule={"review_pct":5, "repeat_days":45})
        self.fund()
        first = self.apply(75000,minimum=10000)
        plan = self.svc.case_detail("primary", self.case_id())["review_plan"]
        self.assertIn("5%", str(plan["triggers"]))
        support.step(self.svc,"bob",first,"cancel")
        self.clock.advance(31*DAY)
        latest = self.apply(60000,minimum=10000,period="2027-05")
        plan = self.svc.case_detail("primary",self.case_id())["review_plan"]
        self.assertEqual(plan["need"],latest)
        self.assertIn("45 days", str(plan["triggers"]))
        self.usage(0)

    def test_assignment_expiry_and_unavailability_take_effect_before_evidence_access(self):
        k = self.ready()
        case = self.case_id()
        self.clock.advance(7*DAY)
        self.assert_domain(404, lambda: self.svc.case_detail("primary", case))
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "primary", k))
        self.tick()
        self.assertEqual(self.case_id("backup"), case)
        independent.availability(self.svc, "backup", False)
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "backup", k))
        self.assertEqual(self.case_id(), case)
        independent.availability(self.svc, "primary", False)
        self.assertEqual(self.svc.case_detail("bob", case)["stage"], "escalated")
        self.assert_domain(409, lambda: self.verify(k))
        self.usage(0)
        self.leave_term()
        self.assertEqual(self.svc.case_detail("bob", case)["role"], "filer")

    def test_emergency_denial_and_appeal_require_separate_human_review(self):
        k = self.ready(months=1, urgent=True)
        case = self.case_id()
        self.assert_domain(409, lambda: self.verify(k))
        self.usage(0)
        self.assert_domain(400, lambda: independent.decide(self.svc, "primary", k,
            independent.Decision(result="approve", reason=NOTE.body)))
        independent.decide(self.svc, "primary", k, independent.Decision(result="deny", reason=NOTE.body))
        self.assert_domain(409, lambda: self.verify(k))
        self.act(case, "appeal", NOTE, "bob")
        self.assertEqual(self.case_id("appeal"), case)
        self.assert_domain(403, lambda: self.review(k))
        independent.decide(self.svc, "appeal", k, independent.Decision(
            result="approve", reason=NOTE.body, maximum=80000, expires=self.clock() + 2*DAY))
        self.verify(k)
        self.usage(80000)
        self.clock.advance(2*DAY)
        with self.db.transaction() as c:
            self.assertEqual(independent.emergency(c, support.get(c, k), self.clock()), 0)
            self.assertEqual([tuple(r) for r in c.execute(
                "SELECT round,result,reviewer FROM review_decisions ORDER BY round")],
                [(1,"deny","primary"), (2,"approve","appeal")])
            self.assertEqual([tuple(r) for r in c.execute(
                "SELECT owner,amount FROM allocations WHERE need=? ORDER BY owner", (k,))],
                [(who,20000) for who in sorted(set(self.users)-{"bob"})])

    def test_all_voters_involved_conflict_challenge_backup_and_appeal(self):
        k = self.ready(target=100000)
        self.approve(k)
        case = self.report(k)
        self.assertEqual(self.svc.case_detail("primary", case)["due_at"], self.clock()+4*3600)
        self.act(case, "challenge", NOTE, "eve")
        self.assertEqual(self.svc.case_detail("backup", case)["role"], "conflict_check")
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "backup", k))
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "primary", k))
        self.act(case, "rule-conflict", ConflictRuling(body=NOTE.body, uphold=True), "backup")
        self.assertEqual(self.svc.case_detail("backup", case)["role"], "review")
        self.assert_domain(404, lambda: self.svc.case_detail("primary", case))
        self.act(case, "acknowledge", actor="backup")
        self.act(case, "decide", Decision(body=NOTE.body, remedy="explanation"), "backup")
        self.act(case, "appeal", NOTE, "eve")
        self.assertEqual(self.svc.case_detail("appeal", case)["role"], "review")
        self.assert_domain(404, lambda: self.svc.case_detail("backup", case))
        self.usage(100000)

    def test_report_triage_and_new_evidence_require_independent_action(self):
        k = self.ready()
        self.review(k)
        self.approve(k)
        case = self.report(k)
        self.assert_domain(404, lambda: self.svc.case_detail("primary", case))
        self.assertEqual(self.svc.case_detail("backup", case)["role"], "review")
        self.assertFalse(self.item(k)["held"])
        self.assertFalse(self.item(k).get("offer"))
        self.assert_domain(403, lambda: self.act(case, "hold", NOTE, "eve"))
        self.act(case, "acknowledge", actor="backup")
        self.assertFalse(self.item(k).get("offer"))
        self.act(case, "triage", NOTE, "backup")
        self.assertTrue(self.item(k)["offer"])
        self.act(case, "statement", Statement(shared=False, body=NOTE.body), "eve")
        with self.db.transaction() as c:
            self.assertIn("triage", independent.blocker(c, support.get_term(c, self.key), support.get(c,k), self.clock()))
        self.act(case, "triage", NOTE, "backup")
        support.step(self.svc, "bob", k, "evidence", support.Evidence(body=NOTE.body))
        with self.db.transaction() as c:
            self.assertIn("pending", independent.blocker(c, support.get_term(c, self.key), support.get(c,k), self.clock()))
        self.review(k)
        self.usage(100000)

    def test_scoped_hold_repeat_report_and_worker_cancellation_preserve_deadline(self):
        k = self.ready(deadline=self.clock() + (90+27)*DAY)
        self.review(k)
        self.approve(k)
        self.confirm(k)
        order = money.finalize(self.svc, self.pay, "bob", k)
        case = self.report(k)
        self.act(case, "acknowledge", actor="backup")
        self.act(case, "hold", NOTE, "backup")
        self.usage(100000)
        deadline = self.clock()+14*DAY
        scope = self.svc.case_detail("backup", case)["hold_scope"]
        self.assertEqual((scope["transfer"],scope["amount"],scope["expires"]), (order["id"],100000,deadline))
        self.clock.advance(6*DAY)
        self.report(k)
        self.clock.advance(8*DAY-1)
        self.tick()
        self.usage(100000)
        self.clock.advance(1)
        self.tick()
        self.tick()
        self.usage(0)
        with self.db.transaction() as c:
            self.assertEqual(support.get(c,k)["status"], "cancelled")
            self.assertEqual(money._order(c,order["id"])["state"], "cancelled")
            self.assertEqual([tuple(r) for r in c.execute(
                "SELECT owner,amount,state FROM allocations WHERE need=? ORDER BY owner", (k,))],
                [(who,25000,"released") for who in sorted(set(self.users)-{"bob"})])
            self.assertEqual(c.execute("SELECT MIN(deadline) FROM fair_blocks WHERE need=?", (k,)).fetchone()[0], deadline)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM need_events WHERE event='unsubmitted funding closed'").fetchone()[0],1)

    def test_new_conflict_revokes_payment_approval_and_vote_only_for_that_need(self):
        k = self.ready()
        self.review(k)
        self.approve(k)
        self.confirm(k)
        order = money.finalize(self.svc, self.pay, "bob", k)
        sign = lambda actor: money.sign(self.svc, self.pay, actor, order["id"], order["digest"])
        self.assert_domain(403, lambda: sign("alice"))
        sign("cara")
        independent.declare(self.svc,"cara",k,NOTE.body)
        self.assert_domain(403, lambda: sign("cara"))
        self.assert_domain(409, lambda: sign("dan"))
        self.usage(100000)
        with self.db.transaction() as c:
            self.assertEqual(support.tally(c,k)["yes"],3)
            self.assertEqual(support.tally(c,k)["electorate"],4)
            self.assertEqual(support.tally(c,k)["invalidated"],1)
            self.assertTrue(c.execute("SELECT 1 FROM revoked_signatures WHERE transfer=? AND signer='cara'",
                                      (order["id"],)).fetchone())

    def test_independent_material_conflict_disqualifies_only_named_actor(self):
        k = self.ready(target=100000)
        self.verify(k)
        support.step(self.svc,"dan",k,"vote",Vote(choice="yes"))
        case = self.report(k, respondent="dan")
        self.act(case, "acknowledge")
        self.act(case, "decide", Decision(body=NOTE.body,remedy="material_conflict"))
        self.assert_domain(409, lambda: support.step(self.svc,"dan",k,"vote",Vote(choice="yes")))
        with self.db.transaction() as c:
            self.assertEqual(support.tally(c,k)["invalidated"],1)
            self.assertEqual(support.tally(c,k)["electorate"],4)
            self.assertTrue(independent.conflicted(c, support.get(c, k), "dan"))

    def test_simultaneous_reviewer_decisions_close_the_case_once(self):
        k = self.ready()
        self.assertEqual(sum(race(lambda: self.review(k), lambda: self.review(k))), 1)
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM review_decisions").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM need_events WHERE event='independent approve'").fetchone()[0],1)

    def test_former_steward_cannot_use_evidence_export_case_or_escalation_shortcuts(self):
        from fastapi.testclient import TestClient
        from commonspring.app import create_app, COOKIE
        k = self.ready()
        case = self.case_id()
        own = self.apply(who="alice", period="2027-04")
        self.assertIn(STATEMENT, str(support.read_evidence(self.svc, "alice", k)))
        self.leave_term("alice")
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "primary", own))
        self.assertIn(STATEMENT, str(support.read_evidence(self.svc, "alice", own)))
        self.clock.advance(14*DAY)
        self.tick()
        token, _ = self.svc.create_session("alice")
        with TestClient(create_app(self.path, clock=self.clock)) as client:
            client.cookies.set(COOKIE, token)
            for path in (f"cases/{case}?download=true", f"cases/{case}/external",
                         f"needs/{k}/evidence?download=true", f"terms/{self.key}/needs"):
                response = client.get("/api/"+path)
                self.assertEqual(response.status_code, 404, path)
                self.assertNotIn(STATEMENT, response.text)
            self.assertEqual(client.get(f"/api/needs/{own}/evidence").status_code, 200)
            self.assertEqual(client.get(f"/api/terms/{self.key}").status_code, 200)
        self.assertFalse(self.svc.channels("alice")[0]["active"])

    def test_escalation_logged_membership_and_unavailability_revoke_review(self):
        k = self.ready()
        case = self.case_id()
        self.assertEqual(self.svc.escalation("primary", case)["records"], [])
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM review_access WHERE action='escalation'").fetchone()[0],1)
        invitation = self.svc.create_invite("alice", self.circle)
        self.svc.join("primary", invitation["token"], 2)
        self.assert_domain(404, lambda: self.svc.escalation("primary", case))
        self.assert_domain(404, lambda: support.read_evidence(self.svc, "primary", k))
        self.tick()
        self.assertIn(STATEMENT, str(support.read_evidence(self.svc, "backup", k)))
        independent.availability(self.svc,"backup",False)
        self.assert_domain(404, lambda: self.svc.escalation("backup", case))

    def test_approved_reviewer_becomes_involved_requires_fresh_independent_authority(self):
        k = self.ready()
        self.review(k)
        self.svc.join("primary", self.svc.create_invite("alice", self.circle)["token"], 2)
        self.tick()
        with self.db.transaction() as c:
            self.assertIn("pending", independent.blocker(c, support.get_term(c, self.key), support.get(c,k), self.clock()))
        self.assertEqual(self.svc.case_detail("backup", self.case_id("backup"))["review_plan"]["need"], k)
        independent.decide(self.svc, "backup", k, independent.Decision(result="approve", reason=NOTE.body))
        self.approve(k)
        self.payout(k)
        self.usage(0,100000)

    def test_lost_dispatch_coverage_cancels_even_when_returning_at_exact_boundary(self):
        k = self.ready(deadline=self.clock() + 117*DAY)
        self.review(k)
        self.approve(k)
        self.confirm(k)
        o = money.finalize(self.svc,self.pay,"bob",k)
        independent.availability(self.svc,"appeal",False)
        self.assert_domain(409, lambda: money.sign(self.svc,self.pay,"dan",o["id"],o["digest"]))
        self.clock.advance(14*DAY-1)
        self.tick()
        self.usage(100000)
        self.clock.advance(1)
        independent.availability(self.svc,"appeal",True)
        self.usage(0)
        with self.db.transaction() as c:
            self.assertEqual(money._order(c,o["id"])["state"], "cancelled")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM order_signatures WHERE transfer=?", (o["id"],)).fetchone()[0],0)
