"""Isolated, deterministic source of test accounts, approvals and provider statements."""
from pathlib import Path
from cryptography.fernet import Fernet
from commonspring.db import Database
from commonspring.fixture_provider import Fixture
from commonspring.payments import Payments
from commonspring.protection import Protection
from commonspring.reconciliation import Reconciliation
from commonspring.release_api import Proposal
from commonspring.schemas import AidRequest,CircleCreate
from commonspring.services import Service
from .support import Clock,PASSWORD_HASH,PASSWORD


class World:
    def __init__(self,directory,*,users=5,mode="fixture"):
        self.clock=Clock()
        self.remote=Fixture(self.clock)
        self.db=Database(Path(directory)/"isolated.sqlite3",mode,self.remote.account if mode=="fixture" else "local")
        self.db.initialize()
        self.s=Service(self.db,self.clock)
        self.key=Fernet.generate_key()
        self.s.protection=Protection(self.s,self.key)
        self.pay=Payments(self.s,self.remote if mode=="fixture" else None,self.s.protection,fee_cap=50)
        self.recon=Reconciliation(self.pay,["alice","cara"])
        self.members=["alice","bob","cara","dan","eve"]
        with self.db.transaction(True) as c:
            c.executemany("INSERT INTO users VALUES(?,?,?,?,?)",[(u,u.title(),u+"@example.test",PASSWORD_HASH,self.clock()) for u in self.members])
        self.cid=self.circle()
        self.ballot("appoint",target="cara")
        self.secrets={}
        for u in ("alice","cara","bob"):
            secret=self.s.protection.start(u,PASSWORD)["secret"]
            self.s.protection.verify(u,Protection.code(secret,self.clock()//30),enroll=True)
            self.secrets[u]=secret

    def circle(self):
        cid=self.s.create_circle("alice",CircleCreate(name="Synthetic circle",description="Isolated synthetic neighbors.",accept_rules=True,version=3,
                reserve_floor=100,monthly_contribution=1000,request_cap=5000000))["id"]
        for member in self.members[1:]:
            self.s.join(member,self.s.create_invite("alice",cid)["token"],3)
        return cid

    def ballot(self,kind,target=None,replacement=None,**kw):
        p=self.s.propose("alice",self.cid,Proposal(kind=kind,target=target,replacement=replacement,reason="Synthetic ballot evidence",**kw))
        self.clock.advance(86400)
        for m in self.members:
            if m not in (target,replacement):
                self.s.governance_vote(m,self.cid,p["id"],"yes")
        self.clock.advance(3*86400)
        return self.s.governance_vote("dan",self.cid,p["id"])

    def cycle(self,count=12):
        for _ in range(count):
            if not self.pay.work():
                break

    def collect(self,amount=2000,*,fee=0,member="bob",circle=None,ref="test-contribution"):
        i=self.pay.collection(member,circle or self.cid,amount,ref)
        self.cycle()
        self.remote.settle(i["id"],fee)
        self.pay.ingest(self.remote._token,self.remote.objects[i["id"]])
        self.cycle()
        return i["id"]

    def reserved(self,amount=300):
        r=self.s.create_request("bob",self.cid,AidRequest(title="Essential transport",category="Livelihood",
             summary="Temporary essential transport assistance.",amount=amount))["id"]
        for m in self.members:
            if m!="bob":
                self.s.vote(m,r,"yes")
        self.s.finalize("alice",r)
        dest=self.pay.destination("bob",self.cid,"1234567890","Synthetic Member")
        self.pay.review_destination("cara",self.cid,dest["id"])
        return r

    def payout(self,amount=300):
        r=self.reserved(amount)
        i=self.pay.payout("alice",r)
        self.pay.sign("cara",i["id"],i["digest"])
        return r,i

    def funds(self,circle=None):
        return self.s.circle_detail("alice",circle or self.cid)["funds"]
