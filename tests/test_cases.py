from commonspring.schemas import Body, CaseFile, ConflictRuling, Decision, Empty, Statement, Urgency
from .support import BaseCase


class CaseTests(BaseCase):
    def volunteer(self,*people):
        for user in people:
            self.svc.volunteer(user,self.circle,True)

    def file(self, user="bob", **changes):
        data=dict(category="steward",respondent="alice",allegation="Explain what happened at the meeting.",
                  concern="FILER-PRIVATE",requested="Explain the procedure.",evidence="FILER-EVIDENCE")
        return self.svc.file_case(user,self.circle,CaseFile(**(data|changes)))["id"]

    def step(self, user, case, step, data=None):
        return self.svc.case_step(user,case,step,data or Empty())

    def reviewer(self, case):
        with self.db.transaction() as conn:
            return conn.execute("SELECT reviewer FROM cases WHERE id=?",(case,)).fetchone()[0]

    def decide(self, case, remedy="explanation", complete=True):
        reviewer=self.reviewer(case)
        self.step(reviewer,case,"acknowledge")
        self.step(reviewer,case,"decide",Decision(body="The submitted evidence supports a documented remedy.",remedy=remedy))
        if complete:
            self.step(reviewer,case,"complete",Body(body="Recorded the reason and completed the remedy."))
        return reviewer

    def test_implicated_steward_cannot_decide_assign_or_gain_access_to_evidence(self):
        self.volunteer("cara","dan")
        case=self.file()
        reviewer=self.reviewer(case)
        for party in ("bob","alice"):
            self.assert_domain(403,lambda:self.step(party,case,"decide",Decision(body="My own decision.",remedy="explanation")))
        view=self.svc.case_detail("alice",case)
        self.assertNotIn("FILER",str(view))
        self.assertNotIn("filer_name",view)
        self.assertNotIn("link_id",view)
        self.assert_domain(403,lambda:self.svc.volunteer("alice",self.circle,True))
        self.step("alice",case,"statement",Statement(body="RESPONDENT-ONLY",shared=False))
        self.assertNotIn("RESPONDENT-ONLY",str(self.svc.case_detail("bob",case)))
        self.assertIn("RESPONDENT-ONLY",str(self.svc.case_detail(reviewer,case)))
        self.step("alice",case,"statement",Statement(body="Shared response",shared=True))
        self.assertIn("Shared response",str(self.svc.case_detail("bob",case)))
        n=self.svc._v2_seed_nomination("alice",self.circle,reviewer)
        self.assert_domain(409,lambda:self.svc._v2_seed_endorse("eve",self.circle,n["id"]))
        self.assertEqual(self.reviewer(case),reviewer)

    def test_conflict_challenge_recusal_and_independent_fallback(self):
        self.volunteer("cara","dan")
        case=self.file()
        first=self.reviewer(case)
        self.step("bob",case,"challenge",Body(body="This reviewer took part in the meeting."))
        self.assertEqual(self.reviewer(case),first)
        self.assert_domain(409,lambda:self.step(first,case,"acknowledge"))
        checker=next(u for u in ("cara","dan") if u!=first)
        limited=self.svc.case_detail(checker,case)
        self.assertEqual(limited["role"],"conflict_check")
        self.assertNotIn("FILER-PRIVATE",str(limited))
        self.step(checker,case,"rule-conflict",ConflictRuling(uphold=True,body="Participation creates a conflict."))
        second=self.reviewer(case)
        self.assertNotEqual(first,second)
        self.assert_domain(404,lambda:self.svc.case_detail(first,case))
        self.step(second,case,"challenge",Body(body="I have a conflict as well."))
        detail=self.svc.case_detail("bob",case)
        self.assertEqual(detail["stage"],"escalated")
        self.assertIn("decline",detail["fallback"])
        self.assertEqual(self.step("alice",case,"retry")["stage"],"escalated")
        self.volunteer("eve")
        self.assertEqual(self.step("bob",case,"retry")["stage"],"assigned")
        self.assertEqual(self.reviewer(case),"eve")

    def test_appeal_distinct_eligibility_and_stage_guards(self):
        self.volunteer("cara","dan")
        case=self.file()
        self.assert_domain(409,lambda:self.step("bob",case,"appeal",Body(body="Too early.")))
        self.assert_domain(409,lambda:self.step(self.reviewer(case),case,"complete",Body(body="Too early.")))
        first=self.decide(case,complete=False)
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"decided")
        self.step("alice",case,"appeal",Body(body="NEW PRIVATE APPEAL"))
        second=self.reviewer(case)
        self.assertNotEqual(second,first)
        self.assert_domain(404,lambda:self.step(first,case,"acknowledge"))
        self.assertNotIn("NEW PRIVATE APPEAL",str(self.svc.case_detail("bob",case)))
        self.decide(case)
        self.assert_domain(409,lambda:self.step("bob",case,"appeal",Body(body="Second appeal.")))
        self.assertEqual(self.svc.case_detail("bob",case)["round"],2)

    def test_urgent_escalation_target_and_activity_do_not_change_eligibility(self):
        self.volunteer("cara")
        self.contribute()
        req=self.request()
        before=self.funds()
        tally=self.svc.request_detail("dan",req)["tally"]
        case=self.file(category="misuse")
        post=self.svc.publish("bob",self.circle,"I can offer a ride.","offer")["id"]
        self.svc.change_content("dan",self.circle,post,"thank")
        self.assertEqual(self.funds(),before)
        self.assertEqual(self.svc.request_detail("dan",req)["tally"],tally)
        self.assertEqual(self.svc.case_detail("bob",case)["urgency"],"urgent")
        self.assert_domain(409,lambda:self.step("cara",case,"urgency",Urgency(urgency="standard")))
        self.clock.advance(86401)
        detail=self.svc.case_detail("bob",case)
        self.assertTrue(detail["overdue"])
        self.assertIn("urgent_escalation",str(detail["timeline"]))
        self.assertTrue(self.svc.request_detail("bob",req)["is_applicant"])

    def test_departed_complainant_keeps_case_and_can_raise_another(self):
        self.volunteer("cara")
        case=self.file()
        contact=self.svc.profile("bob",self.circle,"alice")["case_contact"]
        self.svc.leave("bob",self.circle)
        self.assertEqual(self.svc.circles("bob"),[])
        self.assert_domain(404,lambda:self.svc.ledger("bob",self.circle))
        self.assert_domain(404,lambda:self.svc.feed("bob",self.circle))
        self.assert_domain(404,lambda:self.svc.profile("bob",self.circle,"alice"))
        self.decide(case)
        self.step("bob",case,"appeal",Body(body="Please review the explanation."))
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"escalated")
        self.assertTrue(self.svc.notifications("bob"))
        self.assertTrue(all(n["case_id"]==case for n in self.svc.notifications("bob")))
        other=self.file(respondent="",contact_reference=contact)
        self.assertEqual(self.svc.case_detail("alice",other)["role"],"respondent")
        self.assertIn(other,str(self.svc.list_cases("bob")))
        self.assert_domain(403,lambda:self.file(respondent="eve"))
        self.assert_domain(404,lambda:self.svc.case_detail("eve",case))

    def test_correction_requires_real_linked_domain_operation(self):
        self.appoint("dan","eve")
        self.volunteer("cara")
        entry=self.contribute()["id"]
        case=self.file(category="transaction",link_kind="transaction",link_id=entry)
        reviewer=self.decide(case,"correction",False)
        self.assert_domain(409,lambda:self.step(reviewer,case,"complete",Body(body="Claimed done.")))
        self.assertEqual(self.funds()["balance"],1000)
        p=self.svc.reverse("alice",self.circle,entry,"A separate ledger correction.")
        self.svc.authorize("dan",p["id"],p["digest"])
        self.svc.authorize("alice",p["id"],p["digest"],True)
        self.step(reviewer,case,"complete",Body(body="The linked correction is visible."))
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"closed")
        self.assertEqual(self.funds()["balance"],0)

    def test_reconsideration_requires_applicant_and_fresh_ballot(self):
        self.volunteer("cara")
        req=self.request()
        self.svc.vote("dan",req,"no")
        self.svc.vote("alice",req,"no")
        self.clock.advance(3601)
        self.svc.finalize("eve",req)
        case=self.file(category="assistance",link_kind="request",link_id=req)
        reviewer=self.decide(case,"reconsideration",False)
        self.assert_domain(409,lambda:self.step(reviewer,case,"complete",Body(body="Claimed done.")))
        fresh=self.request(reconsideration_of=req)
        self.step(reviewer,case,"complete",Body(body="Applicant submitted a fresh request."))
        self.assertEqual(self.svc.request_detail("eve",fresh)["tally"]["cast"],0)
        self.assertEqual(self.svc.request_detail("eve",req)["tally"]["no"],2)
        self.assertEqual(self.svc.request_detail("eve",req)["status"],"rejected")

    def test_suspension_preserves_reservation_ballots_and_scoped_appeal(self):
        self.volunteer("cara","dan")
        self.contribute()
        req=self.approve()
        case=self.file("eve",category="conduct",respondent="bob")
        self.decide(case,"suspend")
        self.assert_domain(404,lambda:self.svc.circle_detail("bob",self.circle))
        self.assert_domain(403,lambda:self.svc.join("bob",self.svc.create_invite("alice",self.circle)["token"],2))
        self.assertEqual(self.funds()["committed"],300)
        self.assertEqual(self.svc.request_detail("alice",req)["tally"]["yes"],4)
        self.assertEqual(self.svc.channels("bob")[0]["active"],0)
        self.step("bob",case,"appeal",Body(body="Request restoration of access."))
        self.decide(case,"reinstate")
        self.assertEqual(len(self.svc.circles("bob")),1)
        self.assertEqual(self.svc.request_detail("bob",req)["status"],"approved")

    def test_hidden_posts_and_comments_edits_evidence_and_appeal(self):
        self.volunteer("cara","dan")
        post=self.svc.publish("eve",self.circle,"A garden event","event")["id"]
        comment=self.svc.publish("bob",self.circle,"Reported original text","comment",post)["id"]
        case=self.file("eve",category="conduct",respondent="",link_kind="comment",link_id=comment)
        self.svc.change_content("bob",self.circle,comment,"edit","Edited public text")
        self.decide(case,"hide")
        self.assertEqual(self.svc.feed("alice",self.circle,parent=post)["items"],[])
        self.assertIn("Reported original text",str(self.svc.case_detail("bob",case)))
        self.assert_domain(404,lambda:self.svc.change_content("bob",self.circle,comment,"edit","Unhide me"))
        self.step("bob",case,"appeal",Body(body="Please review the later edit."))
        self.decide(case,"restore")
        self.assertEqual(self.svc.feed("dan",self.circle,parent=post)["items"][0]["body"],"Edited public text")
        other=self.file("alice",category="conduct",respondent="",link_kind="post",link_id=post)
        self.decide(other,"hide")
        self.assertEqual(self.svc.feed("bob",self.circle)["items"],[])
        self.assert_domain(404,lambda:self.svc.feed("bob",self.circle,parent=post))
        self.assert_domain(404,lambda:self.svc.change_content("alice",self.circle,comment,"thank"))
        with self.db.transaction() as conn:
            history=conn.execute("SELECT event FROM content_history WHERE content_id=? ORDER BY id",(comment,)).fetchall()
            self.assertEqual([r[0] for r in history],["edit","hide","restore"])

    def test_no_self_review_of_report_against_moderator_and_author_deletion_is_final(self):
        self.volunteer("cara","dan")
        post=self.svc.publish("bob",self.circle,"Original body","offer")["id"]
        case=self.file("eve",category="conduct",respondent="",link_kind="post",link_id=post)
        moderator=self.decide(case,"hide")
        complaint=self.file("bob",category="conduct",respondent=moderator)
        self.assertNotEqual(self.reviewer(complaint),moderator)
        self.assert_domain(403,lambda:self.step(moderator,complaint,"acknowledge"))
        post2=self.svc.publish("bob",self.circle,"Original resource","resource")["id"]
        case2=self.file("eve",category="conduct",respondent="",link_kind="post",link_id=post2)
        self.svc.change_content("bob",self.circle,post2,"delete")
        self.step(self.reviewer(case2),case2,"acknowledge")
        self.assert_domain(409,lambda:self.step(self.reviewer(case2),case2,"decide",Decision(body="Restore this resource.",remedy="restore")))
        self.assert_domain(404,lambda:self.svc.feed("alice",self.circle,parent=post2))

    def test_filing_rate_limit_and_feed_pagination(self):
        for n in range(8):
            self.file()
        self.assert_domain(429,lambda:self.file())
        for n in range(30):
            self.svc.publish("bob",self.circle,str(n),"resource")
        self.assert_domain(429,lambda:self.svc.publish("bob",self.circle,"Too soon","resource"))
        first=self.svc.feed("bob",self.circle)
        self.assertTrue(first["more"])
        self.assertEqual([r['body'] for r in first["items"]],[str(n) for n in range(29,19,-1)])
        self.assertEqual(self.svc.feed("bob",self.circle,3)["items"][0]["body"],"9")
        self.clock.advance(3601)
        self.file()
        self.svc.publish("bob",self.circle,"After limit","resource")

    def test_implicated_steward_cannot_replace_reviewer_by_challenging_or_escalating(self):
        self.volunteer("cara")
        case=self.file()
        self.step("alice",case,"escalate",Body(body="Request outside assistance."))
        self.assertEqual(self.reviewer(case),"cara")
        self.step("alice",case,"challenge",Body(body="Please check a possible connection."))
        self.assertEqual(self.reviewer(case),"cara")
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"escalated")
        self.assert_domain(403,lambda:self.step("alice",case,"rule-conflict",ConflictRuling(uphold=True,body="Replace this reviewer.")))
        self.volunteer("dan")
        self.step("bob",case,"retry")
        self.step("dan",case,"rule-conflict",ConflictRuling(uphold=False,body="The disclosed connection is unrelated."))
        self.assertEqual(self.reviewer(case),"cara")
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"assigned")
        self.assert_domain(409,lambda:self.step("alice",case,"challenge",Body(body="Repeat this challenge.")))
