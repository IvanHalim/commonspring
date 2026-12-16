"""Full term, ownership, case and ballot paths on disposable disk databases."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

from cryptography.fernet import Fernet
from commonspring import money, support as aid, terms, recovery, review
from commonspring.app import create_app
from commonspring.db import Database
from commonspring.domain import DomainError
from commonspring.payments import Payments
from commonspring.schemas import Empty, Vote, Body, CaseFile, Decision
from commonspring.services import Service
from .support import BaseCase, PASSWORD_HASH
from .api_support import ApiCase
from .test_terms import activate

DAY = 86400
STATEMENT = "Synthetic evidence for temporary transport."
REASON = aid.Reason(reason="Synthetic procedural explanation.")
APPROVE = aid.Verification(result="verify", reason="Verified expense and alternative supporting evidence.")
NOTE = Body(body="Checked the synthetic records and linked evidence.")


def application(base, **kw):
    return aid.Application(**(dict(category="Housing", period="2027-03", summary="Temporary housing support.",
        target=300, minimum=300, grant_amount=300, evidence=STATEMENT, deadline=base.clock()+10*DAY) | kw))


def race(*actions):
    barrier = Barrier(len(actions))
    def run(fn):
        barrier.wait()
        try:
            fn()
            return True
        except DomainError:
            return False
    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(run, actions))


class Requests(BaseCase):
    def setUp(self):
        super().setUp()
        self.pay = Payments(self.svc, None, self.svc.protection, None)

    def start(self, **options):
        self.term = activate(self, **options)
        for user in self.users:
            money.deposit(self.svc,self.pay,user,self.term,10000,"first-funds")

    def apply(self, user="bob", verify=True, **options):
        key = aid.open_need(self.svc, user, self.term, application(self, **options))["id"]
        if verify:
            aid.step(self.svc, "alice", key, "verify", APPROVE)
        return key

    def read(self, key):
        with self.db.transaction() as c:
            return aid.get(c, key)

    def ballot(self, key, against=("cara",), close=True):
        for voter in self.users:
            if voter != self.read(key)["applicant"]:
                aid.step(self.svc, voter, key, "vote", Vote(choice="no" if voter in against else "yes"))
        if close:
            self.clock.value = self.read(key)["closes_at"]
            return aid.step(self.svc, "alice", key, "close")

    def exempt(self, key, voter="cara"):
        return aid.step(self.svc,voter,key,"opt-out",Empty())

    def case(self, key, who="bob", category="assistance"):
        return self.svc.file_case(who, self.circle, CaseFile(category=category, allegation="Check the decision process.",
            requested="Review the evidence.", evidence=STATEMENT, link_kind="need", link_id=key))["id"]

    def test_concurrent_exemptions_and_expiry(self):
        self.start()
        keys = [self.apply(period=f"2027-0{i}",minimum=100) for i in (4,5)]
        self.assertEqual(sum(race(*(lambda key=k:self.exempt(key) for k in keys))),1)
        first = terms.page(self.svc,"cara",term=self.term)["term"]["reserved_for"]
        self.assertIn(first,keys)
        self.assertEqual(self.exempt(first),self.exempt(first))
        self.assertEqual(sum(race(lambda:self.exempt(first,"dan"),lambda:self.exempt(first,"alice"))),2)
        self.assert_domain(403,lambda:self.exempt(first,"bob"))
        self.assert_domain(409,lambda:self.apply(period=self.read(first)["period"],summary="Cloning an existing expense."))
        self.ballot(first)
        self.assert_domain(409,lambda:money.finalize(self.svc,self.pay,"bob",first))
        self.clock.value=self.read(first)["opt_out_until"]
        self.assert_domain(403,lambda:self.exempt(first,"eve"))
        self.assertEqual(money.finalize(self.svc,self.pay,"bob",first)["amount"],120)
        self.clock.advance(DAY)
        self.assertEqual(terms.page(self.svc,"cara",term=self.term)["term"]["allowance"],"available")

    def test_hybrid_preserves_exact_gift_after_exemption_and_releases_if_minimum_lost(self):
        self.appoint("dan","cara")
        self.start(arrangement="hybrid", personal_pct=80)
        money.deposit(self.svc,self.pay,"bob",self.term,125,"own-first")
        key = self.apply(own=100, grant_amount=100, minimum=200)
        self.ballot(key)
        money.pledge(self.svc,"alice",key,100,"pledge-01")
        self.exempt(key)
        self.clock.advance(48*3600)
        order = money.finalize(self.svc,self.pay,"bob",key)
        self.assertEqual(order["amount"],280)
        with self.db.transaction(True) as c:
            for who in ("alice","dan"):
                c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,X'00',1,?)",(who,self.clock()))
        for who in ("alice","dan"):
            money.sign(self.svc,self.pay,who,order["id"],order["digest"])
        self.assertEqual(self.read(key)["status"],"paid")
        self.assertEqual(money.view(self.svc,self.pay,"alice",self.term)["shared_available"],9945)
        second = self.apply(period="2027-04", grant_amount=200)
        money.pledge(self.svc,"alice",second,100,"pledge-02")
        self.ballot(second, self.users)
        self.assertEqual((self.read(second)["status"],money.view(self.svc,self.pay,"alice",self.term)["reserved"]),
                         ("insufficient",0))

    def test_time_limits_duplicate_frequency_exceptions_and_private_withdrawal(self):
        self.start(arrangement="personal", cap=True)
        money.deposit(self.svc,self.pay,"bob",self.term,500,"first-bob")
        first = self.apply(grant_amount=0)
        self.assert_domain(409,lambda:self.apply(grant_amount=0,summary="Reworded support request."))
        aid.step(self.svc,"bob",first,"cancel")
        second = self.apply(grant_amount=0)
        self.assertEqual(self.read(second)["prior"], first)
        self.assert_domain(429,lambda:self.apply(grant_amount=0,period="2027-04"))
        urgent = self.apply(grant_amount=0,period="2027-04",urgent=True,verify=False)
        self.assert_domain(409,lambda:money.pledge(self.svc,"alice",urgent,100,"urgent-retry"))
        aid.step(self.svc,"alice",urgent,"verify",APPROVE)
        self.assertEqual(self.read(urgent)["ordinary"],0)
        aid.step(self.svc,"bob",urgent,"evidence",aid.Evidence(body=STATEMENT))
        private = self.apply(grant_amount=0,own=300)
        self.assertNotIn(private,str(aid.page(self.svc,"dan",self.term)))
        self.assert_domain(404,lambda:aid.read_evidence(self.svc,"dan",private))
        self.assert_domain(404,lambda:self.case(private,"dan"))
        self.clock.advance(30*DAY-1)
        self.assert_domain(429,lambda:self.apply(grant_amount=0,period="2027-05"))
        self.clock.advance(1)
        self.apply(grant_amount=0,period="2027-05")

    def test_cooldown_no_quorum_and_new_expense(self):
        self.start()
        key = self.apply()
        self.ballot(key, self.users)
        limit = self.clock()+14*DAY
        self.assertEqual(self.read(key)["cooldown_until"],limit)
        aid.step(self.svc,"bob",key,"evidence",aid.Evidence(body=STATEMENT))
        self.assert_domain(409,lambda:self.apply(urgent=True))
        next_month = self.apply(period="2027-04")
        self.clock.advance(7*DAY)
        aid.page(self.svc,"bob",self.term)
        self.assertEqual(self.read(next_month)["decision"],"expired_no_quorum")
        self.assertIsNone(self.read(next_month)["cooldown_until"])
        self.clock.value = limit-1
        self.assertIn(aid.utc(limit), self.assert_domain(409,lambda:self.apply()))
        self.clock.advance(1)
        self.assertEqual(self.read(self.apply())["prior"],key)
        self.assert_domain(409,lambda:self.apply(period="2027-06",deadline=self.clock()+300))

    def test_competing_grants_freeze_actual_available_and_leave_shortfall(self):
        self.start()
        ids=[self.apply(period=f"2027-0{i}",target=30000,minimum=30000,grant_amount=30000,verify=False) for i in (4,5)]
        self.assertTrue(all(race(*(lambda k=k:aid.step(self.svc,"alice",k,"verify",APPROVE) for k in ids))))
        items=aid.page(self.svc,"bob",self.term)["items"]
        self.assertEqual({x["breakdown"]["grant"] for x in items},{30000,20000})
        self.assertEqual(money.view(self.svc,self.pay,"alice",self.term)["shared_reserved"],50000)
        for key in ids:
            self.ballot(key,close=False)
        self.clock.advance(9*DAY)
        self.assertTrue(all(race(*(lambda k=k:aid.step(self.svc,"alice",k,"close") for k in ids))))
        self.assertEqual({self.read(k)["decision"] for k in ids},{"approved"})

    def test_hold_recusal_appeal_and_corrected_denial(self):
        self.start(arrangement="personal")
        key = self.apply(grant_amount=0,verify=False)
        case = self.case(key)
        self.assertEqual(self.svc.case_detail("bob",case)["stage"],"escalated")
        self.clock.advance(5*DAY)
        self.assertTrue(self.svc.case_detail("bob",case)["overdue"])
        for who in ("dan","eve","cara"):
            self.svc.volunteer(who,self.circle,True)
        self.svc.case_step("bob",case,"retry",Empty())
        reviewer = self.svc.case_detail("bob",case)["reviewer_name"].lower()
        self.svc.case_step(reviewer,case,"challenge",NOTE)
        replacement = self.svc.case_detail("bob",case)["reviewer_name"].lower()
        self.assertNotEqual(reviewer,replacement)
        self.svc.case_step(replacement,case,"acknowledge",Empty())
        self.svc.case_step(replacement,case,"hold",NOTE)
        self.assertTrue(self.read(key)["held"])
        self.assert_domain(403,lambda:self.svc.case_step("bob",case,"release",NOTE))
        self.svc.case_step(replacement,case,"release",NOTE)
        aid.step(self.svc,"alice",key,"verify",aid.Verification(result="deny",reason="Missing a material date."))
        self.svc.case_step(replacement,case,"decide",Decision(body=NOTE.body,remedy="review_again"))
        self.svc.case_step(replacement,case,"complete",NOTE)
        self.assertEqual(self.read(key)["decision"],"invalid")
        self.svc.case_step("bob",case,"appeal",NOTE)
        self.assertNotEqual(self.svc.case_detail("bob",case)["reviewer_name"].lower(), replacement)
        friday = int(datetime(2026,12,11,tzinfo=timezone.utc).timestamp())
        self.assertEqual(review.due(friday,"standard"),friday+4*DAY)
        self.assertEqual(review.due(friday,"urgent"),friday+14400)

    def test_urgent_deadline_snapshots_and_last_no_ballot(self):
        self.start(urgent=True)
        key = self.apply(urgent=True)
        with self.db.transaction(True) as c:
            c.execute("INSERT INTO users VALUES ('f','New','f@test.local',?,?)",(PASSWORD_HASH,self.clock()))
        self.svc.join("f", self.svc.create_invite("alice",self.circle)["token"], 2)
        with self.db.transaction(True) as c:
            terms.act(c,"f",self.term,"join",aid.get_term(c,self.term)["version"],self.clock())
        self.assert_domain(403,lambda:aid.step(self.svc,"f",key,"vote",Vote(choice="no")))
        aid.step(self.svc,"cara",key,"vote",Vote(choice="no"))
        self.ballot(key, ("dan",))
        self.assertEqual(self.read(key)["opt_out_until"],self.clock()+12*3600)
        self.exempt(key,"cara")
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=0 WHERE user_id='dan'")
        self.assert_domain(403,lambda:self.exempt(key,"dan"))
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=1 WHERE user_id='dan'")
        self.assertEqual(self.exempt(key,"dan")["decision"],"provisional")

    def test_dispute_hold_cannot_extend_opt_out_or_pay_while_blocked(self):
        self.start(approval_pct=60)
        key = self.apply()
        for who in ("alice","cara","dan"):
            aid.step(self.svc,who,key,"vote",Vote(choice="no" if who=="cara" else "yes"))
        self.clock.advance(7*DAY)
        aid.page(self.svc,"bob",self.term)
        self.svc.volunteer("eve",self.circle,True)
        case = self.case(key)
        self.svc.case_step("eve",case,"acknowledge",Empty())
        self.svc.case_step("eve",case,"hold",NOTE)
        self.clock.advance(2*DAY)
        aid.page(self.svc,"bob",self.term)
        self.assert_domain(403,lambda:self.exempt(key))
        self.assert_domain(409,lambda:money.finalize(self.svc,self.pay,"bob",key))
        self.svc.case_step("eve",case,"release",NOTE)
        self.assertEqual(money.finalize(self.svc,self.pay,"bob",key)["amount"],300)

    def test_conflicting_verifier_recuses_and_correction_lifts_only_invalid_cooldown(self):
        self.appoint("dan","cara")
        self.start()
        key = self.apply(verify=False)
        aid.step(self.svc,"dan",key,"verify",aid.Verification(result="recuse",reason=NOTE.body))
        self.assert_domain(404,lambda:aid.read_evidence(self.svc,"dan",key))
        aid.step(self.svc,"alice",key,"verify",APPROVE)
        self.assert_domain(403,lambda:aid.step(self.svc,"dan",key,"vote",Vote(choice="no")))
        for voter in ("alice","cara"):
            aid.step(self.svc,voter,key,"vote",Vote(choice="no"))
        self.clock.advance(7*DAY)
        aid.page(self.svc,"bob",self.term)
        self.assert_domain(409,lambda:self.apply())
        self.svc.volunteer("eve",self.circle,True)
        case = self.case(key)
        self.svc.case_step("eve",case,"acknowledge",Empty())
        self.svc.case_step("eve",case,"decide",Decision(body=NOTE.body,remedy="review_again"))
        self.svc.case_step("eve",case,"complete",NOTE)
        self.assertIsNone(self.read(key)["cooldown_until"])
        other = self.apply()
        self.assertEqual(self.read(other)["prior"],key)
        self.assertEqual(self.read(other)["decision"],"voting")
        with self.db.transaction() as c:
            self.assertEqual(aid.tally(c,other)["no"],0)
            self.assertEqual(aid.tally(c,key)["no"],2)

    def test_older_backup_after_exemption_is_quarantined(self):
        self.start()
        key = self.apply()
        self.ballot(key)
        secret = Fernet.generate_key()
        archive = self.path.with_name("prior.sealed")
        recovery.backup(self.path,archive,secret)
        self.exempt(key)
        dst = self.path.with_name("restored.sqlite3")
        recovery.restore(archive,dst,secret,self.clock())
        db = Database(dst)
        db.initialize()
        restored = Service(db,self.clock)
        self.assert_domain(409,lambda:aid.step(restored,"cara",key,"opt-out",Empty()))
        self.assert_domain(409,lambda:money.deposit(restored,self.pay,"bob",self.term,100,"restore-ref"))
        with db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM allocations WHERE state='reserved'").fetchone()[0],5)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM allowances WHERE state='available'").fetchone()[0],5)
        self.assertEqual(self.read(key)["decision"],"provisional")


class TermHTTP(ApiCase):
    def test_evidence_download_and_authentication_before_writes(self):
        term = activate(self, arrangement="personal")
        route = "/terms/"+term
        self.assertEqual(self.post(route+"/deposit",dict(amount=1000,reference="first-test")).status_code,200)
        body = application(self,grant_amount=0,own=300).model_dump()
        self.assertEqual(self.post(route+"/needs",body).status_code,403)
        self.assertEqual(self.client.get("/api"+route+"/needs").json()["items"],[])
        self.enroll_current()
        key = self.post(route+"/needs",body).json()["id"]
        path = "/api/needs/"+key+"/evidence?download=true"
        self.assertIn(STATEMENT,self.client.get(path).text)
        self.assertEqual(self.post("/needs/"+key+"/verify",APPROVE.model_dump()).status_code,403)
        self.sign_in("bob")
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertNotIn(STATEMENT,self.client.get("/api/circles/"+self.circle).text)
        self.assertEqual(self.post("/needs/"+key+"/pledge",dict(amount=100,reference="fake-attempt")).status_code,403)

    def test_reference_prevents_retry_and_revoked_step_proof_prevents_write(self):
        from unittest.mock import patch
        term = activate(self, arrangement="personal")
        route = "/terms/"+term
        self.post(route+"/deposit",dict(amount=1000,reference="first-test"))
        body = application(self,grant_amount=0,own=300,reference="private-01").model_dump()
        self.enroll_current()
        result = self.post(route+"/needs",body).json()
        self.assertEqual(result,self.post(route+"/needs",body).json())
        self.assertEqual(self.post(route+"/needs",body|{"period":"2027-08"}).status_code,409)
        # Revoke after HTTP authentication and before the command obtains the writer lock.
        original = aid.open_need
        def stale(*args):
            with self.db.transaction(True) as c:
                c.execute("DELETE FROM sessions")
            return original(*args)
        with patch.object(aid,"open_need",side_effect=stale):
            self.assertEqual(self.post(route+"/needs",body|{"reference":"private-02"}).status_code,401)
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT SUM(amount) FROM allocations").fetchone()[0],300)
