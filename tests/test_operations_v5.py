"""Local security and operator controls on synthetic records only."""
import base64
import json
import os
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from commonspring import operations
from commonspring.app import create_app
from commonspring.db import write_checks
from commonspring.domain import DomainError
from commonspring.protection import Protection
from commonspring.release_api import Escalation
from commonspring.schemas import CaseFile, Statement
from commonspring.worker import tick
from .api_support import ApiCase
from .support import BaseCase, PASSWORD, PASSWORD_HASH


class SecurityTests(BaseCase):
    def enroll(self, who):
        sec = self.svc.protection
        secret = sec.start(who, PASSWORD)["secret"]
        sec.verify(who, Protection.code(secret,self.clock()//30), enroll=True)
        return secret

    def test_sensitive_case_content_encrypted_even_in_history_and_private_exports(self):
        s = self.svc
        s.volunteer("cara",self.circle,True)
        key = s.file_case("bob", self.circle, CaseFile(category="conduct",respondent="alice",
            allegation="Synthetic shared allegation.", concern="Synthetic private concern.",
            evidence="Synthetic private evidence.",requested="Independent assessment."))["id"]
        s.case_step("bob",key,"statement",Statement(shared=False,body="Synthetic enclosed statement."))
        escalation = Escalation(issue="Example issue",recipient="Example recipient",scope="Urgent only",
                                instructions="Synthetic sealed instructions.", consent=False)
        s.escalation("bob",key,escalation)
        with self.db.transaction() as c:
            for sql in ("SELECT allegation,concern,evidence,requested FROM cases",
                        "SELECT body FROM case_events", "SELECT instructions FROM escalations"):
                for row in c.execute(sql):
                    for data in row:
                        self.assertIsInstance(data,bytes)
                        self.assertNotIn(b"Synthetic",data)
        self.assertEqual(s.escalation("bob",key)["records"][0]["instructions"],escalation.instructions)
        reviewer = s.case_detail("cara",key)
        self.assertEqual(reviewer["evidence"],"Synthetic private evidence.")
        self.assertIn("Synthetic enclosed statement.",str(reviewer["timeline"]))
        self.assertNotIn("Synthetic private",str(s.case_detail("alice",key)))
        self.assert_domain(404,lambda:s.case_detail("eve",key))

    def test_approved_exit_removes_review_access_without_releasing_safety_hold(self):
        from commonspring import support,terms
        from commonspring.schemas import Body, Empty
        from .test_terms import activate
        term = activate(self, arrangement="personal")
        self.svc.volunteer("cara",self.circle,True)
        need = support.open_need(self.svc,"bob",term,support.Application(
            category="Housing",period="2027-03",summary="Synthetic support request",evidence="Synthetic support evidence",
            target=300,minimum=300,deadline=self.clock()+12*terms.DAY))["id"]
        case = self.svc.file_case("bob",self.circle,CaseFile(
            category="assistance",allegation="Synthetic process question.", evidence="Synthetic private record.",
            requested="Review the procedure.",link_kind="need",link_id=need))["id"]
        self.svc.case_step("cara",case,"acknowledge",Empty())
        self.svc.case_step("cara",case,"hold",Body(body="Synthetic documented risk."))
        self.assertTrue(support.read_evidence(self.svc,"cara",need)["items"])
        with self.db.transaction(True) as c:
            version = terms._term(c,term)["version"]
            request = terms.exit_action(c,"cara",term,terms.ExitRequest(version=version,basis="hardship"),self.clock())
            terms.exit_action(c,"alice",term,terms.ExitReview(version=version,exit_id=request,approve=True),self.clock())
            self.assertTrue(support.get(c,need)["held"])
        self.assert_domain(404,lambda:self.svc.case_detail("cara",case))
        self.assert_domain(404,lambda:support.read_evidence(self.svc,"cara",need))
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"escalated")
        self.svc.volunteer("eve",self.circle,True)
        self.svc.case_step("bob",case,"retry",Empty())
        self.assertEqual(self.svc.case_detail("eve",case)["role"],"review")

    def test_password_and_both_independent_fragments_needed_even_after_approval(self):
        first, second = "alice", "cara"
        old_secret = self.enroll("bob")
        for who in (first, second):
            self.enroll(who)
        token,_ = self.svc.create_session("bob",verified=True)
        roles = {"custodians":[first, second]}
        def check(who, ref, review=None):
            return operations.factor_review(self.svc,roles,who,operations.FactorReview(
                target="bob",identity_check=True,reference=ref,review=review))
        self.assert_domain(403,lambda:check("bob","check-bob-role"))
        one = check(first,"synthetic-check-01")
        self.assert_domain(409,lambda:check(first,"synthetic-check-02",one["review"]))
        self.assert_domain(409,lambda:check(second,"synthetic-check-01",one["review"]))
        two = check(second,"synthetic-check-02",one["review"])
        self.assertIsNone(self.svc.session(token))
        self.assertTrue(self.svc.protection.enabled("bob"))
        self.clock.advance(60)
        self.assert_domain(401,lambda:self.svc.protection.verify("bob",Protection.code(old_secret,self.clock()//30)))
        combined = one["first_fragment"] + two["second_fragment"]
        with TestClient(create_app(self.path,clock=self.clock)) as client:
            def login(code, password=PASSWORD):
                return client.post("/api/login",json=dict(email="bob@example.test",password=password,
                                                          recovery=True,code=code))
            self.assertEqual(login(one["first_fragment"]).status_code,401)
            self.assertEqual(login(combined,"IncorrectPassword1234").status_code,401)
            self.assertEqual(login(combined).status_code,200)
            self.assertEqual(login(combined).status_code,401)
            self.assertFalse(client.get("/api/security").json()["enrolled"])
        with self.db.transaction() as c:
            self.assertFalse(c.execute("SELECT 1 FROM factor_fragments").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM recovery_codes WHERE user_id='bob'").fetchone())

    def test_stale_enrollment_proof_and_revoked_ordinary_session_cannot_authorize(self):
        secret = self.enroll("bob")
        self.clock.advance(60)
        proof = self.svc.protection.verify("bob",Protection.code(secret,self.clock()//30),bind=True)
        _, credential = self.svc.login("bob@example.test", PASSWORD, evidence=True)
        self.clock.advance(60)
        self.svc.protection.verify("bob", Protection.code(secret,self.clock()//30), reset=True)
        self.enroll("bob")
        self.assert_domain(401, lambda:self.svc.create_session("bob",verified=True,check_factor=True,
                                                                credential=(credential,proof["factor"])))
        token,_ = self.svc.create_session("bob",verified=True)
        self.svc.logout(token)
        scope = write_checks.set([])
        try:
            self.svc.protection.guard("bob",token)
            self.assert_domain(401,lambda:self.contribute(user="bob"))
        finally:
            write_checks.reset(scope)

    def test_role_groups_cannot_overlap_or_silently_grant_membership(self):
        path = Path(self.temp.name)/"roles.json"
        configured = {group:[f"{group}-{i}" for i in range(size)] for group,size in operations.MINIMUM.items()}
        configured.update(circle=self.circle)
        path.write_text(json.dumps(configured))
        with patch.dict(os.environ,COMMONSPRING_ROLES=str(path)):
            app = create_app(self.path)
            self.assertEqual(app.state.recon.operators,set(configured["operators"]))
            self.assertFalse(operations.health(self.svc,configured)["appointments_ready"])
        configured["operators"][0] = configured["custodians"][1]
        path.write_text(json.dumps(configured))
        with self.assertRaises(ValueError):
            operations.roles_from_file(path)


class OperatorAPI(ApiCase):
    def test_role_mfa_worker_delays_and_controlled_resumption(self):
        state = self.app.state
        self.assertEqual(self.client.get("/api/operations/health").status_code,403)
        self.enroll_current()
        self.assertEqual(self.client.get("/api/operations/health").status_code,403)
        state.recon.operators = frozenset(("alice","cara"))
        health = self.client.get("/api/operations/health").json()
        self.assertTrue(health["worker_stale"])
        self.assertFalse(health["appointments_ready"] or health["backup_ok"])
        tick(state.service,state.payments,state.recon)
        health = self.client.get("/api/operations/health").json()
        self.assertFalse(health["worker_stale"])
        self.assertEqual(health["sponsor_available"],0)
        self.assertNotIn("bob",json.dumps(health))
        data = dict(action="pause",note="Synthetic reconciliation hold.")
        self.assertEqual(self.post("/operations/emergency",data).json(),{"paused":True})
        self.assertEqual(self.post("/operations/control",data|{"scope":"account"}).status_code,409)
        data["action"] = "resume"
        self.assertEqual(self.post("/operations/emergency",data).status_code,409)
        self.sign_in("cara")
        self.enroll_current()
        self.assertEqual(self.post("/operations/emergency",data).json(),{"paused":False})
        self.assertEqual(self.post("/operations/recover",{"note":data["note"]}).status_code,409)
        self.clock.advance(301)
        self.assertEqual(self.client.get("/api/operations/health").status_code,403)


class HTTPSRehearsal(BaseCase):
    def test_private_host_origin_closed_enrollment_and_secure_session(self):
        from cryptography.fernet import Fernet
        from commonspring import limits
        from scripts import pilot
        root = Path(self.temp.name)
        evidence = root/"checkpoints"
        evidence.mkdir()
        field = Fernet.generate_key()
        (root/"backup").write_bytes(Fernet.generate_key())
        (root/"field").write_bytes(field)
        self.appoint("cara","eve")
        self.appoint("dan","cara")
        self.svc.volunteer("bob",self.circle,True)
        self.svc.volunteer("eve",self.circle,True)
        roles = dict(circle=self.circle, stewards=["alice","cara","dan"], reviewers=["bob","eve"],
                     custodians=["f","g"], operators=["h","i"], substitutes=["j"])
        (root/"roles.json").write_text(json.dumps(roles))
        synthetic = base64.b32encode(os.urandom(20)).decode()
        with patch.dict(os.environ,CREDENTIALS_DIRECTORY=str(root), COMMONSPRING_ROLES=str(root/"roles.json"),
                         COMMONSPRING_RECOVERY_DIR=str(evidence),COMMONSPRING_DATABASE=str(self.path),
                         COMMONSPRING_FIELD_KEY=field.decode(),COMMONSPRING_BACKUP_KEY=(root/"backup").read_text()):
            with self.db.transaction(True) as c:
                c.executemany("INSERT INTO users VALUES(?,?,?,?,?)", [
                    (u,u.upper(),u+"@example.test",PASSWORD_HASH,self.clock()) for u in "fghij"])
                for who in self.users+list("fghij"):
                    c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,?,1,?)",
                              (who,Fernet(field).encrypt(synthetic.encode()),self.clock()))
                limits.configure_pilot(c,self.circle,self.clock()+86400,self.clock()+60*86400)
            app,_ = pilot.rehearsal()
            with TestClient(app,base_url="https://circle.test") as client:
                self.assertEqual(client.get("/api/health").status_code,200)
                self.assertEqual(client.get("/api/health",headers={"Host":"localhost"}).status_code,403)
                self.assertEqual(client.post("/api/login",json={}).status_code,403)
                origin = {"Origin":"https://circle.test"}
                self.assertEqual(client.post("/api/register",json={},headers=origin).status_code,403)
                auth = dict(email="h@example.test",password=PASSWORD,
                            code=Protection.code(synthetic,int(time.time())//30))
                login = client.post("/api/login",json=auth,headers=origin)
                self.assertEqual(login.status_code,200)
                self.assertIn("secure",login.headers["set-cookie"].lower())
                overview = client.get("/api/operations/health").json()
                self.assertTrue(overview["appointments_ready"] and overview["backup_ok"])
                self.assertEqual(client.get("/api/operations").status_code,200)
