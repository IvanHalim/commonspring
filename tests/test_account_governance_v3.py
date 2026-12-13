import sqlite3
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from commonspring import agreements
from commonspring.db import Database
from commonspring.domain import DomainError
from commonspring.protection import Protection
from commonspring.release_api import Proposal
from .api_support import ApiCase
from .support import BaseCase,PASSWORD
from .provider_fixture import World


class AccountTests(ApiCase):
    def test_factor_required_replay_throttling_recovery_and_sessions(self):
        self.assertEqual(self.post("/requests/unknown/pay").status_code,403)
        secret,codes=self.enroll_current()
        now=self.clock()
        self.assertEqual(self.post("/security/step",{"password":PASSWORD,"code":Protection.code(secret,now//30)}).status_code,401)
        original=self.client.cookies.get("commonspring_session")
        self.clock.advance(330)
        self.assertEqual(self.post("/requests/unknown/pay").status_code,403)
        code=Protection.code(secret,self.clock()//30)
        self.assertEqual(self.post("/security/step",{"password":PASSWORD,"code":code}).status_code,200)
        self.assertEqual(self.post("/requests/unknown/pay").status_code,404)
        from fastapi.testclient import TestClient
        with TestClient(self.app) as other:
            login={"email":"alice@example.test","password":PASSWORD}
            self.assertEqual(other.post("/api/login",json=login).status_code,401)
            self.clock.advance(30)
            self.assertEqual(other.post("/api/login",json=login|{"code":Protection.code(secret,self.clock()//30)}).status_code,200)
            sessions=self.client.get("/api/security").json()["sessions"]
            remote=next(s["id"] for s in sessions if not s["current"])
            self.assertEqual(self.post("/security/sessions/"+remote+"/revoke",{"password":PASSWORD}).status_code,200)
            self.assertEqual(other.get("/api/me").status_code,401)
            with self.db.transaction() as c:
                self.assertNotIn(secret.encode(),c.execute("SELECT secret FROM factors").fetchone()[0])
                self.assertNotIn(codes[0],[r[0] for r in c.execute("SELECT digest FROM recovery_codes")])
            for _ in range(6):
                self.assertEqual(other.post("/api/login",json=login|{"code":"invalid"}).status_code,401)
            self.assertEqual(other.post("/api/login",json=login|{"code":codes[0],"recovery":True}).status_code,429)
            self.clock.advance(901)
            self.assertEqual(other.post("/api/login",json=login|{"code":codes[0],"recovery":True}).status_code,200)
            self.assertEqual(self.client.get("/api/me").status_code,401)
            self.assertFalse(other.get("/api/security").json()["enrolled"])
            with self.db.transaction() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM recovery_codes").fetchone()[0],0)
            self.assertEqual(other.post("/api/login",json=login|{"code":codes[0],"recovery":True}).status_code,401)

    def test_password_rotation_requires_factor_and_revokes_session(self):
        secret,_=self.enroll_current()
        self.clock.advance(31)
        payload={"password":PASSWORD,"new_password":"AnotherSyntheticPassword9!","code":"invalid"}
        self.assertEqual(self.post("/security/password",payload).status_code,401)
        payload["code"]=Protection.code(secret,self.clock()//30)
        self.assertEqual(self.post("/security/password",payload).status_code,200)
        self.assertEqual(self.client.get("/api/me").status_code,401)
        self.assertEqual(self.client.post("/api/login",json={"email":"alice@example.test","password":PASSWORD}).status_code,401)
        self.clock.advance(31)
        self.assertEqual(self.client.post("/api/login",json={"email":"alice@example.test","password":payload["new_password"],"code":Protection.code(secret,self.clock()//30)}).status_code,200)

    def test_external_record_privacy_and_former_member(self):
        self.sign_in("bob")
        data={"category":"conduct","concern":"Private concern for a reviewer.","allegation":"A procedure needs review.","requested":"Please explain the rules.","evidence":"Private evidence."}
        result=self.post(f"/circles/{self.circle}/cases",data)
        self.assertEqual(result.status_code,201,result.text)
        key=result.json()["id"]
        item={"issue":"process","recipient":"Unassigned mediator","scope":"eligibility unresolved","instructions":"No external referral arranged","consent":False}
        self.assertEqual(self.post("/cases/"+key+"/external",item).json()["established"],False)
        self.svc.leave("bob",self.circle)
        self.assertIn("Unassigned mediator",self.client.get("/api/cases/"+key+"/external").text)
        self.sign_in("alice")
        self.assertEqual(self.client.get("/api/cases/"+key+"/external").status_code,404)


class GovernanceTests(BaseCase):
    def test_frozen_removal_replacement_and_historical_rule(self):
        self.appoint("cara","dan")
        earlier=self.request("bob")
        p=self.svc.propose("bob",self.circle,Proposal(kind="replace",target="alice",replacement="dan",reason="Time-limited officer rotation."))
        self.assert_domain(409,lambda:self.svc.governance_vote("bob",self.circle,p["id"],"yes"))
        self.clock.advance(86400)
        self.assert_domain(403,lambda:self.svc.governance_vote("alice",self.circle,p["id"],"yes"))
        for m in ("bob","cara","eve"):
            self.svc.governance_vote(m,self.circle,p["id"],"yes")
        self.clock.advance(259200)
        self.assertEqual(self.svc.governance_vote("eve",self.circle,p["id"])["state"],"passed")
        self.assertEqual(self.svc.circle_detail("alice",self.circle)["role"],"member")
        self.assertEqual(self.svc.circle_detail("dan",self.circle)["role"],"steward")
        with self.assertRaises(DomainError):
            self.svc.propose("alice",self.circle,Proposal(kind="appoint",target="alice",reason="A self appointment bypass."))
        self.assertEqual(self.svc.request_detail("bob",earlier)["agreement_version"],2)

    def test_month_cap_boundaries_private_pause_and_obligation(self):
        self.clock.value=int(datetime(2027,1,24,tzinfo=timezone.utc).timestamp())
        p=self.svc.propose("alice",self.circle,Proposal(kind="amend",monthly=1000000,request_cap=3000,reason="Future opt-in monthly agreement."))
        self.clock.advance(86400)
        for u in self.users:
            self.svc.governance_vote(u,self.circle,p["id"],"yes" if u!="eve" else "no")
        self.clock.advance(259200)
        self.assertEqual(self.svc.governance_vote("eve",self.circle,p["id"])["state"],"passed")
        self.svc.policy_accept("bob",self.circle,1,accept_monthly=True)
        self.svc.policy_accept("eve",self.circle,1)
        self.assertTrue(self.request("eve",amount=100))
        self.assertFalse(self.svc.governance_page("bob",self.circle)["obligation"]["agreed"])
        self.clock.value=int(datetime(2027,1,31,23,59,59,tzinfo=timezone.utc).timestamp())
        self.contribute(1,"bob","tiny-january")
        self.clock.advance(1)
        self.contribute(50000,"bob","february")
        self.contribute(1000000,"dan","larger")
        other=self.svc.create_circle("bob",__import__("commonspring.schemas",fromlist=["CircleCreate"]).CircleCreate(name="Other circle",description="Private unrelated circle.",accept_rules=True,version=2))["id"]
        self.svc.contribute("bob",other,1,"split-example")
        self.assertEqual(self.svc.participation("bob")["count"],2)
        self.assertEqual(self.svc.participation("dan")["count"],1)
        o=self.svc.governance_page("bob",self.circle)["obligation"]
        self.assertTrue(o["participated"])
        self.assertEqual(o["outstanding"],950000)
        h=self.svc.hardship_request("bob",self.circle,"2027-02",0,"Restricted adjustment reason")
        self.assertNotIn("Restricted adjustment",str(self.svc.governance_page("dan",self.circle)))
        self.svc.hardship_review("alice",self.circle,h["id"])
        o=self.svc.governance_page("bob",self.circle)["obligation"]
        self.assertEqual((o["original"],o["adjusted"],o["outstanding"]),(1000000,0,0))
        self.clock.advance(60*86400)
        self.assertEqual(self.svc.participation("bob")["count"],2)
        self.assertNotIn(other,str(self.svc.profile("dan",self.circle,"bob")))
        self.assertFalse(self.svc.governance_page("eve",self.circle)["obligation"]["agreed"])


class PopulatedV2(unittest.TestCase):
    def test_actual_v2_with_private_cases_and_holds(self):
        from zipfile import ZipFile
        import json
        # Build from the preserved immutable v1/v2 DDL and historical data backfill.
        from .support import Clock
        from commonspring.services import Service
        with tempfile.TemporaryDirectory() as tmp:
            db=Database(Path(tmp)/"old")
            root=Path(__file__).resolve().parents[1]
            with db.transaction(True) as c:
                db._script(c,root/"commonspring/schema.sql")
                db._script(c,root/"tests/fixtures/v1_records.sql")
                db._script(c,root/"commonspring/migrations/002.sql")
                agreements.migrate_records(c)
                c.execute("PRAGMA user_version=2")
                c.execute("INSERT INTO cases(id,circle_id,filer,category,concern,allegation,requested,evidence,link_kind,link_id,urgency,stage,round,created_at,phase_at,due_at) VALUES('old-case','v1','a','conduct','Private record','Procedure','Review','Original evidence','','','standard','escalated',1,50,50,100)")
            def rows():
                with db.transaction() as c:
                    return {t:[tuple(r) for r in c.execute("SELECT * FROM "+t+" ORDER BY rowid")] for t in ("memberships","acceptances","requests","ledger","votes","cases","audit_events")}
            old=rows()
            db.initialize()
            db.initialize()
            self.assertEqual(old,rows())
            s=Service(db,Clock())
            self.assertEqual(s.case_detail("a","old-case")["evidence"],"Original evidence")
            self.assertEqual(s.circle_detail("b","v1")["funds"]["committed"],300)
