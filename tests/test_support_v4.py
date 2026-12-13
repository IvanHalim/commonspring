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

    def start(self, commits=(), **options):
        if commits:
            activate(self)
            self.clock.value = terms.anniversary(self.clock())
        self.term = activate(self, commits=commits, veto=bool(commits), **options)
        money.deposit(self.svc, self.pay, "alice", self.term, 10000, "first-funds")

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
            return aid.step(self.svc, "alice", key, "close")

    def veto(self, key, voter="cara"):
        return aid.step(self.svc, voter, key, "veto", REASON)

    def case(self, key, who="bob", category="assistance"):
        return self.svc.file_case(who, self.circle, CaseFile(category=category, allegation="Check the decision process.",
            requested="Review the evidence.", evidence=STATEMENT, link_kind="need", link_id=key))["id"]

    def test_nine_one_absolute_veto_idempotent_cannot_clone_or_override(self):
        for i in range(6):
            user = "new"+str(i)
            with self.db.transaction(True) as c:
                c.execute("INSERT INTO users VALUES (?,?,?,?,?)", (user, user, user+"@example.test", PASSWORD_HASH, self.clock()))
            self.svc.join(user, self.svc.create_invite("alice", self.circle)["token"], 2)
            self.users.append(user)
        self.start(("cara", "eve", "dan"), ends=terms.anniversary(self.clock())+100*DAY)
        key = self.apply()
        self.assert_domain(403, lambda: aid.step(self.svc, "bob", key, "vote", Vote(choice="no")))
        self.ballot(key)
        self.assertEqual(self.read(key)["decision"], "provisional")
        self.assert_domain(409, lambda: money.finalize(self.svc, self.pay, "bob", key))
        for who in ("bob", "dan", "new3"):
            self.assert_domain(403, lambda: self.veto(key, who))
        self.assertEqual(self.veto(key), self.veto(key))
        item = aid.page(self.svc,"bob",self.term)["items"][0]
        self.assertEqual((item["yes"], item["no"], item["decision"], item["cooldown_until"]), (9,1,"vetoed",None))
        self.assertEqual(item["breakdown"]["grant"], 0)
        self.assert_domain(409, lambda: self.apply(summary="Different wording for the same expense.", target=301,grant_amount=301))
        self.assert_domain(409, lambda: money.finalize(self.svc, self.pay, "bob", key))
        self.apply(period="2027-04")
        result = terms.page(self.svc, "bob", term=self.term)["term"]
        self.assertEqual((result["committed"], result["unspent"], result["used"]), (3,2,1))
        self.clock.value = result["ends"]
        terms.page(self.svc, "bob", term=self.term)
        with self.db.transaction() as c:
            self.assertEqual(dict(c.execute("SELECT user_id,state FROM tokens WHERE user_id IN ('cara','dan')")),
                             {"cara":"consumed","dan":"available"})

    def test_concurrent_exercise_spends_only_one_and_late_attempt_preserves_other(self):
        self.start(("cara", "dan"), approval_pct=60)
        # A sixth member joined the period after acceptance, before this voter snapshot.
        with self.db.transaction(True) as c:
            c.execute("INSERT INTO users VALUES ('f','Faye','f@test.local',?,?)", (PASSWORD_HASH, self.clock()))
        self.svc.join("f", self.svc.create_invite("alice", self.circle)["token"], 2)
        self.users.append("f")
        with self.db.transaction(True) as c:
            terms.act(c, "f", self.term, "join", aid.get_term(c, self.term)["version"], self.clock())
        key = self.apply()
        self.ballot(key, ("cara","dan"))
        self.assertEqual(sum(race(lambda:self.veto(key,"cara"),lambda:self.veto(key,"dan"))), 1)
        with self.db.transaction() as c:
            other = c.execute("SELECT user_id FROM commitments WHERE state='committed'").fetchone()[0]
        second = self.apply(period="2027-04")
        self.ballot(second, (other,))
        self.clock.value = self.read(second)["veto_until"]
        self.assertEqual(sum(race(lambda:self.veto(second,other),lambda:aid.page(self.svc,"bob",self.term))), 1)
        self.assertEqual(self.read(second)["decision"], "approved")
        money.finalize(self.svc,self.pay,"bob",second)
        with self.db.transaction() as c:
            self.assertTrue(terms.can_consume(c, self.term, other, self.clock()))

    def test_hybrid_preserves_exact_gift_after_veto_and_releases_if_minimum_lost(self):
        self.appoint("dan","cara")
        self.start(("cara",), arrangement="hybrid", personal_pct=80)
        money.deposit(self.svc,self.pay,"bob",self.term,125,"own-first")
        key = self.apply(own=100, grant_amount=100, minimum=200)
        self.ballot(key)
        money.pledge(self.svc,"alice",key,100,"pledge-01")
        self.veto(key)
        order = money.finalize(self.svc,self.pay,"bob",key)
        self.assertEqual(order["amount"],200)
        with self.db.transaction(True) as c:
            for who in ("alice","dan"):
                c.execute("INSERT INTO factors(user_id,secret,active,enrolled) VALUES(?,X'00',1,?)",(who,self.clock()))
        for who in ("alice","dan"):
            money.sign(self.svc,self.pay,who,order["id"],order["digest"])
        self.assertEqual(self.read(key)["status"],"paid")
        self.assertEqual(money.view(self.svc,self.pay,"alice",self.term)["shared_available"],2025)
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
        self.clock.advance(48*3600)
        aid.page(self.svc,"bob",self.term)
        self.assertEqual(self.read(next_month)["decision"],"no_quorum")
        self.assertIsNone(self.read(next_month)["cooldown_until"])
        self.clock.value = limit-1
        self.assertIn(aid.utc(limit), self.assert_domain(409,lambda:self.apply()))
        self.clock.advance(1)
        self.assertEqual(self.read(self.apply())["prior"],key)
        self.assert_domain(409,lambda:self.apply(period="2027-06",deadline=self.clock()+300))

    def test_competing_grants_reserve_only_available_and_skip_veto_after_failed_ballot(self):
        self.start()
        ids = [self.apply(period=f"2027-0{month}", target=6000, minimum=6000, grant_amount=6000) for month in (4,5)]
        for key in ids:
            self.ballot(key, close=False)
        self.assertTrue(all(race(*(lambda k=k: aid.step(self.svc,"alice",k,"close") for k in ids))))
        self.assertEqual({self.read(k)["decision"] for k in ids}, {"approved","unfunded"})
        self.assertEqual(money.view(self.svc,self.pay,"alice",self.term)["shared_reserved"],6000)

    def test_hold_without_token_recusal_appeal_and_corrected_denial(self):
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

    def test_veto_correction_rejects_merits_and_preserves_original_commitment(self):
        self.start(("cara",), approval_pct=60)
        key = self.apply()
        self.svc.volunteer("eve", self.circle, True)
        for who in ("alice","cara","dan"):
            aid.step(self.svc,who,key,"vote",Vote(choice="no" if who=="cara" else "yes"))
        self.clock.advance(48*3600)
        aid.page(self.svc,"bob",self.term)
        self.veto(key)
        outcome = Decision(body=NOTE.body,remedy="invalid_veto")
        first = self.case(key)
        self.svc.case_step("eve",first,"acknowledge",Empty())
        self.assert_domain(409,lambda:self.svc.case_step("eve",first,"decide",outcome))
        second = self.case(key,"cara","misuse")
        self.svc.case_step("eve",second,"acknowledge",Empty())
        self.svc.case_step("eve",second,"decide",outcome)
        self.svc.case_step("eve",second,"complete",NOTE)
        with self.db.transaction() as c:
            self.assertTrue(terms.can_consume(c,self.term,"cara",self.clock()))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM tokens WHERE user_id='cara'").fetchone()[0],1)
        self.assertEqual(self.read(key)["decision"],"invalid")

    def test_urgent_deadline_snapshots_and_last_no_ballot(self):
        self.start(("cara","dan"), urgent=True)
        key = self.apply(verify=False,urgent=True)
        with self.db.transaction(True) as c:
            c.execute("INSERT INTO users VALUES ('f','New','f@test.local',?,?)",(PASSWORD_HASH,self.clock()))
        self.svc.join("f", self.svc.create_invite("alice",self.circle)["token"], 2)
        with self.db.transaction(True) as c:
            terms.act(c,"f",self.term,"join",aid.get_term(c,self.term)["version"],self.clock())
        aid.step(self.svc,"alice",key,"verify",APPROVE)
        self.assert_domain(403,lambda:aid.step(self.svc,"f",key,"vote",Vote(choice="no")))
        aid.step(self.svc,"cara",key,"vote",Vote(choice="no"))
        self.ballot(key, ("dan",))
        self.assertEqual(self.read(key)["veto_until"],self.clock()+6*3600)
        self.assert_domain(403,lambda:self.veto(key,"cara"))
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=0 WHERE user_id='dan'")
        self.assert_domain(403,lambda:self.veto(key,"dan"))
        with self.db.transaction(True) as c:
            c.execute("UPDATE memberships SET active=1 WHERE user_id='dan'")
        self.assertEqual(self.veto(key,"dan")["decision"],"vetoed")

    def test_dispute_hold_cannot_extend_veto_or_pay_while_blocked(self):
        self.start(("cara",),approval_pct=60)
        key = self.apply()
        for who in ("alice","cara","dan"):
            aid.step(self.svc,who,key,"vote",Vote(choice="no" if who=="cara" else "yes"))
        self.clock.advance(48*3600)
        aid.page(self.svc,"bob",self.term)
        self.svc.volunteer("eve",self.circle,True)
        case = self.case(key)
        self.svc.case_step("eve",case,"acknowledge",Empty())
        self.svc.case_step("eve",case,"hold",NOTE)
        self.clock.advance(48*3600)
        aid.page(self.svc,"bob",self.term)
        self.assert_domain(403,lambda:self.veto(key))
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
        self.clock.advance(48*3600)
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

    def test_older_backup_after_veto_is_quarantined(self):
        self.start(("cara",))
        key = self.apply()
        self.ballot(key)
        secret = Fernet.generate_key()
        archive = self.path.with_name("prior.sealed")
        recovery.backup(self.path,archive,secret)
        self.veto(key)
        dst = self.path.with_name("restored.sqlite3")
        recovery.restore(archive,dst,secret,self.clock())
        db = Database(dst)
        db.initialize()
        restored = Service(db,self.clock)
        self.assert_domain(409,lambda:aid.step(restored,"cara",key,"veto",REASON))
        self.assert_domain(409,lambda:money.deposit(restored,self.pay,"bob",self.term,100,"restore-ref"))
        with db.transaction() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM allocations WHERE state='reserved'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM commitments WHERE state='committed'").fetchone()[0],1)
        self.assertEqual(self.read(key)["decision"],"vetoed")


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
            self.assertEqual(self.post(route+"/needs",body|{"reference":"private-02"}).status_code,403)
        with self.db.transaction() as c:
            self.assertEqual(c.execute("SELECT SUM(amount) FROM allocations").fetchone()[0],300)
