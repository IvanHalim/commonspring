import json

from commonspring.schemas import CaseFile, CircleCreate, Profile, Body, Decision, Empty
from .api_support import ApiCase


class ReleaseAPITests(ApiCase):
    def other_circle(self):
        return self.svc.create_circle("alice",CircleCreate(name="Other circle",description="Another private group.",version=2,accept_rules=True))["id"]

    def test_explicit_version_preview_download_and_legacy_clients(self):
        draft={"name":"New circle","description":"A fictional community test."}
        preview=self.post("/agreement-preview",draft).json()
        self.assertIn("non-refundable",preview["summary"])
        self.assertEqual(preview["version"],2)
        self.assertGreater(len(preview["rules"]),8)
        self.assertEqual(self.post("/circles",draft|{"accept_rules":True}).status_code,422)
        result=self.post("/circles",draft|{"accept_rules":True,"version":2}).json()
        circle=result["id"]
        token=self.post(f"/circles/{circle}/invites").json()["token"]
        self.sign_in("bob")
        p=self.post("/invites/preview",{"token":token}).json()
        self.assertEqual(p["agreement"],preview)
        for data in [{"accept_rules":True},{"accept_rules":True,"version":1},{"accept_rules":False,"version":2},{"accept_rules":1,"version":2}]:
            self.assertEqual(self.post("/join",data|{"token":token}).status_code,422)
        self.assertEqual(self.post("/join",{"token":token,"accept_rules":True,"version":2}).status_code,200)
        doc=self.client.get(f"/api/circles/{circle}/agreements/2")
        self.assertEqual(doc.json()["accepted_at"],[self.clock()])
        self.post(f"/circles/{circle}/leave")
        download=self.client.get(f"/api/circles/{circle}/agreements/2?download=true")
        self.assertEqual(download.status_code,200)
        self.assertIn('attachment',download.headers['content-disposition'])
        self.assertIn('Your recorded acceptance',download.text)
        self.sign_in("dan")
        self.assertEqual(self.client.get(f"/api/circles/{circle}/agreements/2?download=true").status_code,404)

    def test_minimal_profile_and_field_level_case_projection_on_all_surfaces(self):
        self.svc.edit_profile("bob",Profile(name="Local Neighbor",shared=False,introduction="PRIVATE-INTRO",skills="PRIVATE-SKILL"))
        self.svc.volunteer("cara",self.circle,True)
        req=self.request()
        case=self.svc.file_case("bob",self.circle,CaseFile(category="assistance",respondent="dan",
            allegation="SHARED-ALLEGATION about our procedure.",concern="CASE-PRIVATE",evidence="EVIDENCE-PRIVATE",
            requested="PRIVATE-REMEDY",link_kind="request",link_id=req))["id"]
        for user in ("dan","eve","alice"):
            self.sign_in(user)
            base=f"/api/circles/{self.circle}"
            for path in [base,base+"/feed",base+"/ledger.csv",base+"/profiles/bob","/api/notifications",
                         "/api/cases","/api/case-channels","/api/profile",f"/api/requests/{req}"]:
                r=self.client.get(path)
                self.assertEqual(r.status_code,200,path)
                for marker in ("PRIVATE-INTRO","PRIVATE-SKILL","CASE-PRIVATE","EVIDENCE-PRIVATE","PRIVATE-REMEDY","SHARED-ALLEGATION"):
                    self.assertNotIn(marker,r.text,path)
            for suffix in ("","?download=true"):
                detail=self.client.get(f"/api/cases/{case}"+suffix)
                self.assertEqual(detail.status_code,200 if user=="dan" else 404)
                if user=="dan":
                    self.assertIn("SHARED-ALLEGATION",detail.text)
                    for secret in ("CASE-PRIVATE","EVIDENCE-PRIVATE",req,"Local Neighbor","PRIVATE-MEDICAL-NOTE","PRIVATE-REMEDY"):
                        self.assertNotIn(secret,detail.text)
        self.sign_in("cara")
        review=self.client.get(f"/api/cases/{case}?download=true").json()
        self.assertIn("EVIDENCE-PRIVATE",json.dumps(review))
        self.assertNotIn("PRIVATE-MEDICAL-NOTE",json.dumps(review))
        self.assertEqual(self.client.get(f"/api/requests/{req}").json().get("private_details"),None)
        self.sign_in("bob")
        self.assertIn("PRIVATE-INTRO",self.client.get("/api/profile").text)
        self.post("/profile",{"name":"Local Neighbor","introduction":"Shared by choice","shared":True})
        self.sign_in("dan")
        profile=self.client.get(base+"/profiles/bob").json()
        self.assertEqual(profile["introduction"],"Shared by choice")
        for field in ("email","cases","requests","contributions","history","score"):
            self.assertNotIn(field,profile)

    def test_moderation_visibility_cross_circle_and_protected_endpoints(self):
        other=self.other_circle()
        post=self.svc.publish("bob",self.circle,"Private garden group","event")["id"]
        comment=self.svc.publish("dan",self.circle,"Confidential to this circle","comment",post)["id"]
        self.svc.volunteer("cara",self.circle,True)
        case=self.svc.file_case("eve",self.circle,CaseFile(category="conduct",allegation="Review the conduct in this post.",
            requested="Hide the reported text.",link_kind="post",link_id=post))["id"]
        self.svc.case_step("cara",case,"acknowledge",Empty())
        self.svc.case_step("cara",case,"decide",Decision(body="The post violates the agreement.",remedy="hide"))
        self.svc.case_step("cara",case,"complete",Body(body="Hidden from circle views."))
        for circle in (other,self.circle):
            base=f"/circles/{circle}"
            self.assertEqual(self.client.get("/api"+base+"/posts/"+post).status_code,404)
            self.assertNotIn("Private garden group",self.client.get("/api"+base+"/feed").text)
            self.assertNotIn("Confidential to this circle",self.client.get("/api"+base).text)
            for path,data in [(f"/posts/{post}/comments",{"body":"reply"}),(f"/content/{comment}/thank",{}),
                              (f"/content/{post}/edit",{"body":"visible?"})]:
                self.assertEqual(self.post(base+path,data).status_code,404)
            self.assertEqual(self.post(base+"/cases",{"category":"conduct","allegation":"Try another reference.",
                "requested":"Examine this text.","link_kind":"comment","link_id":comment}).status_code,404)
        self.sign_in("bob")
        self.assertEqual(self.client.get(f"/api/circles/{other}/profiles/alice").status_code,404)
        foreign_contact=self.svc.profile("alice",other,"alice")["case_contact"]
        self.assertEqual(self.post(f"/circles/{self.circle}/cases",{"category":"conduct","allegation":"A report with a reference.",
            "requested":"Hear my account.","contact_reference":foreign_contact}).status_code,404)
        self.assertEqual(self.client.get(f"/api/circles/{other}/feed").status_code,404)
        self.assertEqual(self.client.get(f"/api/circles/{self.circle}/actions").status_code,403)

    def test_assistance_discussion_moderation_respects_pseudonyms_and_private_evidence(self):
        req=self.request()
        private=self.svc.comment("bob",req,"ORIGINAL-PRIVATE-COMMENT","private")["id"]
        public=self.svc.comment("bob",req,"Please check the timing.","circle")["id"]
        self.svc.volunteer("cara",self.circle,True)
        base=f"/circles/{self.circle}/cases"
        data={"category":"conduct","allegation":"Please review this discussion message.","requested":"Review the wording.",
              "link_kind":"discussion","link_id":private}
        self.sign_in("dan")
        self.assertEqual(self.post(base,data).status_code,404)
        public_case=self.post(base,data|{"link_id":public}).json()["id"]
        view=self.client.get("/api/cases/"+public_case).json()
        self.assertEqual(view["respondent_name"],"Comment author")
        self.assertNotIn("Bob",json.dumps(view))
        self.sign_in("alice")
        private_case=self.post(base,data).json()["id"]
        self.sign_in("cara")
        self.assertNotIn("ORIGINAL-PRIVATE-COMMENT",self.client.get("/api/cases/"+private_case+"?download=true").text)
        self.post(f"/cases/{public_case}/acknowledge")
        self.post(f"/cases/{public_case}/decide",{"body":"The reported text needs moderation.","remedy":"hide"})
        self.post(f"/cases/{public_case}/complete",{"body":"Removed from the request discussion."})
        self.assertNotIn("Please check the timing.",self.client.get(f"/api/requests/{req}").text)

    def test_posting_validation_csrf_nonmember_and_privilege_recheck(self):
        path=f"/circles/{self.circle}/feed"
        data={"kind":"resource","body":"A shared resource."}
        self.assertEqual(self.client.post("/api"+path,json=data).status_code,403)
        self.assertEqual(self.post(path,data|{"author":"eve"}).status_code,422)
        self.assertEqual(self.post(path,data|{"body":" "}).status_code,422)
        self.sign_in("dan")
        self.assertEqual(self.post(path,data|{"kind":"announcement"}).status_code,403)
        self.post(f"/circles/{self.circle}/leave")
        self.assertEqual(self.post(path,data).status_code,404)
        self.assertEqual(self.client.get("/api"+path).status_code,404)

    def test_private_notifications_rechecked_after_steward_leaves_and_rejoins(self):
        self.appoint("cara","dan")
        req=self.request()
        self.svc.comment("bob",req,"Synthetic private message","private")
        self.assertTrue(any("private clarification" in n["message"] for n in self.svc.notifications("cara")))
        self.svc.leave("cara",self.circle)
        self.svc.join("cara",self.svc.create_invite("alice",self.circle)["token"],2)
        self.sign_in("cara")
        self.assertNotIn("private clarification",self.client.get("/api/notifications").text)
        self.assertNotIn("Synthetic private message",self.client.get("/api/requests/"+req).text)

    def test_approval_payload_fields_and_legacy_pay_route(self):
        self.appoint("cara","dan")
        self.contribute()
        req=self.approve()
        self.enroll_current()
        path=f"/requests/{req}/pay"
        self.assertEqual(self.post(path,{"amount":123}).status_code,422)
        proposal=self.post(path).json()
        self.assertEqual(self.post(path).json()["id"],proposal["id"])
        action="/actions/"+proposal["id"]
        signed={"digest":proposal["digest"]}
        self.assertEqual(self.post(action+"/execute",signed).status_code,403)
        self.sign_in("cara")
        self.enroll_current()
        self.assertEqual(self.post(action+"/approve",signed|{"target":"other"}).status_code,422)
        self.assertEqual(self.post(action+"/approve",signed).status_code,200)
        self.assertEqual(self.post(action+"/execute",signed).json()["state"],"executed")
        self.assertTrue(self.post(path).json()["replayed"])
        self.assertEqual(self.funds()["available"],600)
