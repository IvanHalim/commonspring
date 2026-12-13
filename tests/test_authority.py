from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sqlite3

from .support import BaseCase


class AuthorityTests(BaseCase):
    def test_founder_nominee_or_one_steward_cannot_grant_other_signer(self):
        self.contribute()
        req=self.approve()
        self.assert_domain(409,lambda:self.svc.pay("alice",req))
        nom=self.svc._v2_seed_nomination("alice",self.circle,"cara")["id"]
        for user in ("alice","cara"):
            self.assert_domain(403,lambda:self.svc._v2_seed_endorse(user,self.circle,nom))
        self.assert_domain(403,lambda:self.svc.pay("cara",req))
        self.svc._v2_seed_endorse("dan",self.circle,nom)
        # Setup state and live signer count are independent execution conditions.
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE governance SET established=0 WHERE circle_id=?", (self.circle,))
        self.assert_domain(409,lambda:self.svc.pay("alice",req))
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE governance SET established=1 WHERE circle_id=?", (self.circle,))
        proposal=self.svc.pay("alice",req)
        self.assertEqual(self.funds()["committed"],300)
        self.svc.authorize("alice",proposal["id"],proposal["digest"])
        self.assert_domain(403,lambda:self.svc.authorize("alice",proposal["id"],proposal["digest"],True))
        second=self.svc._v2_seed_nomination("alice",self.circle,"dan")["id"]
        self.assert_domain(403,lambda:self.svc._v2_seed_endorse("eve",self.circle,second))
        self.svc._v2_seed_endorse("cara",self.circle,second)
        self.assert_domain(409,lambda:self.svc.authorize("dan",proposal["id"],proposal["digest"]))
        self.assertEqual(self.funds()["balance"],1000)

    def test_changed_reason_supersedes_signatures_and_wrong_digest_fails(self):
        self.appoint("cara","dan")
        original=self.contribute()
        a=self.svc.reverse("alice",self.circle,original["id"],"Synthetic correction one.")
        self.svc.authorize("cara",a["id"],a["digest"])
        b=self.svc.reverse("alice",self.circle,original["id"],"Synthetic correction two.")
        self.assertNotEqual(a["digest"],b["digest"])
        self.assert_domain(409,lambda:self.svc.authorize("alice",a["id"],a["digest"],True))
        self.assert_domain(409,lambda:self.svc.authorize("cara",b["id"],a["digest"]))
        self.assert_domain(403,lambda:self.svc.authorize("alice",b["id"],b["digest"],True))
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.transaction(write=True) as conn:
                conn.execute("UPDATE actions SET payload='other' WHERE id=?",(b["id"],))
        self.svc.authorize("cara",b["id"],b["digest"])
        entry=self.svc.authorize("cara",b["id"],b["digest"],True)["id"]
        self.assertEqual(self.svc.reverse("alice",self.circle,original["id"],"Synthetic correction two.")["result"],entry)
        self.assert_domain(409,lambda:self.svc.reverse("alice",self.circle,original["id"],"Different old reason."))

    def test_applicant_cannot_cosign_or_execute(self):
        self.appoint("cara","dan")
        self.contribute()
        req=self.approve("alice")
        self.assert_domain(409,lambda:self.svc.pay("cara",req))
        self.appoint("dan","cara")
        p=self.svc.pay("cara",req)
        self.assert_domain(403,lambda:self.svc.authorize("alice",p["id"],p["digest"]))
        self.svc.authorize("dan",p["id"],p["digest"])
        self.assert_domain(403,lambda:self.svc.authorize("alice",p["id"],p["digest"],True))
        self.svc.authorize("dan",p["id"],p["digest"],True)
        self.assertEqual(self.funds()["balance"],700)

    def test_departure_invalidates_signed_action_and_setup_never_reopens(self):
        self.appoint("cara","dan")
        self.contribute()
        req=self.approve()
        p=self.svc.pay("alice",req)
        self.svc.authorize("cara",p["id"],p["digest"])
        self.svc.leave("cara",self.circle)
        self.assert_domain(409,lambda:self.svc.authorize("alice",p["id"],p["digest"],True))
        self.assert_domain(409,lambda:self.svc.pay("alice",req))
        n=self.svc._v2_seed_nomination("alice",self.circle,"dan")
        self.assert_domain(403,lambda:self.svc._v2_seed_endorse("eve",self.circle,n["id"]))
        self.assertEqual(self.funds()["committed"],300)

    def test_execution_rechecks_live_authority_state_and_sufficiency(self):
        self.appoint("cara","dan")
        contribution=self.contribute()
        reversal=self.svc.reverse("alice",self.circle,contribution["id"],"Needs an accounting correction.")
        self.svc.authorize("cara",reversal["id"],reversal["digest"])
        req=self.approve()
        self.assert_domain(409,lambda:self.svc.authorize("alice",reversal["id"],reversal["digest"],True))
        p=self.svc.pay("alice",req)
        self.svc.authorize("cara",p["id"],p["digest"])
        # Exercise execution's independent check even without a roster-change event.
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE memberships SET role='member' WHERE user_id='cara'")
        self.assert_domain(409,lambda:self.svc.authorize("alice",p["id"],p["digest"],True))
        self.svc.withdraw("bob",req)
        self.assert_domain(409,lambda:self.svc.authorize("alice",p["id"],p["digest"],True))
        self.assertEqual(self.funds()["balance"],1000)

    def test_concurrent_signers_and_reversal_execution_are_retry_safe(self):
        self.appoint("cara","dan")
        self.appoint("dan","cara")
        original=self.contribute()
        p=self.svc.reverse("alice",self.circle,original["id"],"Synthetic duplicate contribution.")
        barrier=Barrier(2)
        def sign(_):
            barrier.wait()
            return self.svc.authorize("cara",p["id"],p["digest"])["approvals"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(sign,range(2))),[2,2])
        def execute(user):
            barrier.wait()
            return self.svc.authorize(user,p["id"],p["digest"],True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(execute,["alice","cara"]))
        self.assertEqual(len({r["id"] for r in results}),1)
        self.assertEqual(sorted(r["replayed"] for r in results),[False,True])
        self.assertEqual(self.funds()["balance"],0)
        self.assertEqual(len(self.svc.ledger("eve",self.circle)),2)

    def test_legacy_contribution_reference_cannot_collide_with_payout(self):
        self.appoint("cara","dan")
        self.contribute()
        req=self.approve()
        self.contribute(10,reference="payout-"+req)
        p=self.svc.pay("alice",req)
        self.svc.authorize("cara",p["id"],p["digest"])
        self.svc.authorize("alice",p["id"],p["digest"],True)
        self.assertEqual(self.funds()["balance"],710)
