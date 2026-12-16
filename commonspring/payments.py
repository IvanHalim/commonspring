"""Durable test payment commands. Each network call is outside its SQLite transaction."""
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from . import batches, limits, money
from .recovery import lookup_allowed
from .db import require_current
from .domain import DomainError, uid
from .provider import MEMBER_CAPABILITIES, ID, Uncertain, canonical, digest, instant, reference, whole


def totals(c,cid):
    row=c.execute("SELECT cash,collected,paid,fees,corrected FROM fund_summary WHERE circle_id=?",(cid,)).fetchone()
    return tuple(row) if row else (0,0,0,0,0)


def provider_funds(c,circle,summary=False):
    cid=circle["id"]
    row=totals(c,cid) if summary else c.execute("""SELECT COALESCE(SUM(m.gross-m.fee),0),COALESCE(SUM(CASE WHEN m.kind='collection' THEN gross END),0),
        COALESCE(SUM(CASE WHEN m.kind='payout' THEN -gross END),0),COALESCE(SUM(fee),0),
        COALESCE(SUM(CASE WHEN m.kind IN ('return','refund') THEN gross END),0)
        FROM intents i JOIN movements m ON m.intent=i.id WHERE i.circle_id=?
        AND NOT EXISTS (SELECT 1 FROM term_intents x WHERE x.intent=i.id)""",(cid,)).fetchone()
    balance,inflow,payouts,fees,corrections=row
    reserved=c.execute("SELECT COALESCE(SUM(amount),0) FROM requests WHERE circle_id=? AND status='approved'",(cid,)).fetchone()[0]
    fee_hold=c.execute("""SELECT COALESCE(SUM(fee_cap),0) FROM intents WHERE circle_id=? AND kind='payout'
        AND state IN ('draft','queued','uncertain','pending','settling','return_pending')
        AND NOT EXISTS (SELECT 1 FROM term_intents x WHERE x.intent=intents.id)""",(cid,)).fetchone()[0]
    unbilled=c.execute("""SELECT COALESCE(SUM(u.remaining),0) FROM intents i JOIN unbilled_fees u ON u.intent=i.id WHERE i.circle_id=?
        AND NOT EXISTS (SELECT 1 FROM term_intents x WHERE x.intent=i.id)""",(cid,)).fetchone()[0]
    fee_hold+=unbilled
    pending=c.execute("""SELECT COALESCE(SUM(amount),0) FROM intents WHERE circle_id=? AND kind='collection'
        AND state IN ('pending','uncertain','settling')
        AND NOT EXISTS (SELECT 1 FROM term_intents x WHERE x.intent=intents.id)""",(cid,)).fetchone()[0]
    floor=circle["reserve_floor"]
    return dict(balance=balance,committed=reserved,fee_hold=fee_hold,unbilled_fee_hold=unbilled,fees=fees,pending=pending,reserve_target=floor,
        protected_reserve=min(floor,max(0,balance-reserved-fee_hold)),available=max(0,balance-reserved-fee_hold-floor),
        contributions=inflow,payouts=payouts,corrections=corrections,reconciled=False)


class Payments:
    def __init__(self,service,provider,protection,fee_cap=None):
        self.s,self.p,self.security=service,provider,protection
        self.fee_cap=whole(fee_cap) if fee_cap is not None else None
        self.daily_fee_hold=5000 if service.db.mode=="xendit-test" else 0
        self.backlog_limit=max(1,int(os.environ.get("COMMONSPRING_WORK_LIMIT","2000")))
        if provider and (service.db.mode,service.db.account)!=(provider.mode,provider.account):
            raise ValueError("Provider and database binding differ.")

    def member_fee_cap(self):
        return whole(getattr(self.p, "payout_fee_cap", 0)) + whole(self.daily_fee_hold)

    def supports_member_accounts(self):
        return bool(self.p and self.p.mode == "fixture" and
                    MEMBER_CAPABILITIES <= getattr(self.p, "capabilities", frozenset()))

    def require_member_accounts(self):
        if not self.supports_member_accounts():
            missing = ", ".join(sorted(MEMBER_CAPABILITIES - getattr(self.p, "capabilities", frozenset())))
            raise DomainError("Unsupported member account integration. Missing " + (missing or "approved rail") + ".", 409)

    def available(self):
        if not self.p:
            raise DomainError("Provider operations require their own test database.",409)

    def destination(self,user,circle,number,name):
        self.available()
        if not re.fullmatch(r"[0-9]{6,24}",number) or not 2<=len(name.strip())<=80:
            raise DomainError("Enter the test destination account and holder.")
        with self.s.db.transaction(True) as c:
            if c.execute("""SELECT 1 FROM ownership_totals b JOIN terms t ON t.id=b.term
                    WHERE t.circle_id=? AND b.owner=? AND b.balance>0""",(circle,user)).fetchone():
                require_current(c)  # former participants may still need to settle
            else:
                self.s._access(c,user,circle)
            version=c.execute("SELECT COALESCE(MAX(version),0)+1 FROM destinations WHERE circle_id=? AND owner=?",(circle,user)).fetchone()[0]
            key=uid()
            c.execute("INSERT INTO destinations VALUES(?,?,?,?,?,?,NULL,?)",(key,circle,user,version,
                self.security.encrypt(canonical(dict(account_number=number,account_holder_name=name))),number[-4:],self.s.now()))
            c.execute("UPDATE intents SET state='stale' WHERE owner=? AND circle_id=? AND kind='payout' AND sent IS NULL AND state IN ('draft','queued')",(user,circle))
            self.s._audit(c,circle,user,"destination.versioned",key,{"version":version})
        return {"id":key,"version":version}

    def review_destination(self,user,circle,key):
        with self.s.db.transaction(True) as c:
            self.s._access(c,user,circle,True)
            self.s._consent(c,circle,user)
            dest=c.execute("SELECT * FROM destinations WHERE id=? AND circle_id=?",(key,circle)).fetchone()
            if not dest or user==dest["owner"] or self._latest(c,circle,dest["owner"])["id"]!=key:
                raise DomainError("An independent steward must review the current destination.",403)
            c.execute("UPDATE destinations SET reviewer=? WHERE id=?",(user,key))
            self.s._audit(c,circle,user,"destination.reviewed",key)
        return {"reviewed":True}

    @staticmethod
    def _latest(c,circle,user):
        return c.execute("SELECT * FROM destinations WHERE circle_id=? AND owner=? ORDER BY version DESC LIMIT 1",(circle,user)).fetchone()

    def destination_details(self,user,circle,key):
        with self.s.db.transaction() as c:
            dest=c.execute("SELECT * FROM destinations WHERE id=? AND circle_id=?",(key,circle)).fetchone()
            if not dest or (dest["owner"]!=user and self.s._access(c,user,circle)["role"]!="steward"):
                raise DomainError("Destination unavailable.",404)
            return dict(json.loads(self.security.decrypt(dest["account"])),version=dest["version"])

    def collection(self,user,circle,amount,client_key):
        self.available()
        if not 0<whole(amount)<=10**12 or not ID.fullmatch(client_key):
            raise DomainError("Invalid contribution details.")
        with self.s.db.transaction(True) as c:
            limits.exclude_founding(c)
            self.s._access(c,user,circle)
            prior=c.execute("SELECT id,amount,state FROM intents WHERE kind='collection' AND circle_id=? AND owner=? AND client_key=?",(circle,user,client_key)).fetchone()
            if prior:
                if prior["amount"]!=amount:
                    raise DomainError("Reference already used for different details.",409)
                return dict(prior)
            if c.execute("SELECT COUNT(*) FROM intents WHERE owner=? AND kind='collection' AND created>?",(user,self.s.now()-3600)).fetchone()[0]>=60:
                raise DomainError("New test payment request limit reached. Existing confirmations continue.",429)
            return self._create(c,"collection",circle,user,amount,client_key,None,None,0,0)

    def _create(self,c,kind,circle,owner,amount,client_key,request,dest,policy,cap):
        wire="cs-"+uid()
        if kind=="payout" and request is not None:
            failed=c.execute("SELECT COUNT(*) FROM intents WHERE request_id=? AND sent IS NOT NULL AND state='failed'",(request,)).fetchone()[0]
            wire="cs-pay-"+digest([self.s.db.account,request,failed])[:32]
        key=wire
        if c.execute("SELECT 1 FROM intents WHERE id=?",(key,)).fetchone():
            key="cs-draft-"+uid()
        sig=digest([self.s.db.mode,self.s.db.account,key,wire,kind,circle,owner,request,amount,"IDR",dest,policy,cap])
        state="queued" if kind=="collection" else "draft"
        c.execute("""INSERT INTO intents(id,kind,circle_id,owner,amount,client_key,request_id,dest,policy,fee_cap,digest,state,created,due,external_reference)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(key,kind,circle,owner,amount,client_key,request,dest,policy,cap,sig,state,self.s.now(),self.s.now(),wire))
        return dict(id=key,state=state,digest=sig,reference=wire)

    def payout(self,user,request):
        self.available()
        with self.s.db.transaction(True) as c:
            limits.exclude_founding(c)
            req,rules=self.s._request(c,user,request,True)
            circle=req["circle_id"]
            payload=self.s._payload(c,circle,"payout",request,"")
            self.s._eligible_action(c,user,payload)
            dest=self._latest(c,circle,req["applicant_id"])
            if not dest or dest["reviewer"] not in self.s._stewards(c,circle):
                raise DomainError("The member needs a separately reviewed test destination.",409)
            prior=c.execute("SELECT * FROM intents WHERE request_id=? AND state NOT IN ('failed','stale')",(request,)).fetchone()
            if prior:
                return {k:prior[k] for k in ("id","state","digest")}
            # Test planning allowance: published 1% payout fee (Rp2,500 floor),
            # Rp4,000 processing and 20% headroom. Exact settled charges stay separate.
            cap=self.fee_cap if self.fee_cap is not None else max(10000,((max(2500,(req["amount"]+99)//100)+4000)*120+99)//100)
            if provider_funds(c,rules)["available"]<cap:
                raise DomainError("This circle needs enough unreserved cash to cover the payout fee allowance.",409)
            version=self.s.policy(c,circle)["version"]
            item=self._create(c,"payout",circle,req["applicant_id"],req["amount"],uid(),request,dest["id"],version,cap)
            self._sign(c,user,item["id"],item["digest"])
            return item

    def _sign(self,c,user,key,sig):
        i=c.execute("SELECT * FROM intents WHERE id=?",(key,)).fetchone()
        if not i or i["kind"]!="payout" or money.binding(c,key):
            raise DomainError("Payout not found.",404)
        self.s._access(c,user,i["circle_id"],True)
        if i["state"] not in ("draft","queued") or sig!=i["digest"]:
            raise DomainError("Review a current payout proposal.",409)
        self.s._eligible_action(c,user,self.s._payload(c,i["circle_id"],"payout",i["request_id"],""))
        factor=c.execute("SELECT generation FROM factors WHERE user_id=? AND active=1",(user,)).fetchone()
        if not factor:
            raise DomainError("Enroll an authenticator before approving payments.",403)
        c.execute("INSERT OR IGNORE INTO approvals VALUES(?,?,?,?,?)",(key,user,sig,factor[0],self.s.now()))
        count=c.execute("SELECT COUNT(*) FROM approvals WHERE intent=?",(key,)).fetchone()[0]
        if count==2:
            self._validate_signers(c,i)
            c.execute("UPDATE intents SET state='queued',due=? WHERE id=?",(self.s.now(),key))
        return {"approvals":count,"digest":sig}

    def sign(self,user,key,sig):
        with self.s.db.transaction(True) as c:
            return self._sign(c,user,key,sig)

    def _validate_signers(self,c,i):
        circle=i["circle_id"]
        req=c.execute("SELECT * FROM requests WHERE id=?",(i["request_id"],)).fetchone()
        d=self._latest(c,circle,i["owner"])
        eligible=self.s._stewards(c,circle)
        signed={r[0] for r in c.execute("""SELECT a.signer FROM approvals a JOIN factors f ON f.user_id=a.signer
            WHERE a.intent=? AND a.digest=? AND f.active AND f.generation=a.generation""",(i["id"],i["digest"]))}
        if not d or d["id"]!=i["dest"] or d["reviewer"] not in eligible or not req or req["status"]!="approved" or req["amount"]!=i["amount"] or self.s.policy(c,circle)["version"]!=i["policy"] or len(signed)!=2 or not signed <= eligible-{i["owner"]}:
            raise DomainError("Payout approvals, destination, or rules changed.",409)
        self.s._access(c,i["owner"],circle)

    def _open(self,c,circle):
        env=c.execute("SELECT * FROM environment").fetchone()
        if env["restored"] is not None and env["cleared"] is None:
            return False
        run=c.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
        if not run or not run["complete"] or run["end"]<self.s.now()-86400:
            return False
        if c.execute("SELECT 1 FROM pauses WHERE scope IN ('account',?)",(circle,)).fetchone():
            return False
        if (money.sponsor(c)["available"] < 0 or
                c.execute("SELECT 1 FROM ownership_totals WHERE balance<0 LIMIT 1").fetchone() or
                c.execute("SELECT 1 FROM fund_summary WHERE cash<0 LIMIT 1").fetchone()):
            # All periods use the same provider account. A negative source
            # cannot be financed by spending a different period's cash.
            return False
        if c.execute("SELECT 1 FROM findings WHERE (circle_id IS NULL OR circle_id=?) AND severity='material' AND state!='resolved'",(circle,)).fetchone():
            return False
        return self.s.essential_backlog(c)<self.backlog_limit

    @staticmethod
    def from_reference(c,ref):
        return c.execute("""SELECT * FROM intents WHERE (external_reference=? OR (external_reference IS NULL AND id=?))
                  AND sent IS NOT NULL ORDER BY sent DESC,rowid DESC LIMIT 1""",(ref,ref)).fetchone()

    def ingest(self,token,event):
        self.available()
        self.p.callback_auth(token)
        if not isinstance(event,dict):
            raise DomainError("Invalid callback.")
        obj=event.get("data",event)
        if not isinstance(obj,dict):
            raise DomainError("Invalid callback.")
        if obj is not event and "business_id" in event:
            obj={"business_id":event["business_id"],**obj}
        key=obj.get("external_id") or obj.get("reference_id")
        if not isinstance(key,str) or not ID.fullmatch(key):
            raise DomainError("Invalid callback reference.")
        eid=digest(event)
        with self.s.db.transaction(True) as c:
            if c.execute("SELECT 1 FROM inbox WHERE id=?",(eid,)).fetchone():
                return {"received":True}
            i=self.from_reference(c,key)
            issue=None
            if i:
                try:
                    if event.get("business_id",self.p.account)!=self.p.account:
                        raise DomainError("Business mismatch.")
                    self.p.validate(i,obj,self._destination_data(c,i))
                except (DomainError,KeyError,TypeError):
                    issue="callback mismatch"
            else:
                issue="unmatched callback"
            c.execute("INSERT INTO inbox VALUES(?,?,?,?,?,?)",(eid,i["id"] if i else None,self.s.now(),
                "quarantine" if issue else "queued",self.s.now(),issue or "authenticated status notification"))
            if issue:
                self.finding(c,i,issue,eid)
        return {"received":True}

    def _destination_data(self,c,i):
        if not i["dest"]:
            return None
        return json.loads(self.security.decrypt(c.execute("SELECT account FROM destinations WHERE id=?",(i["dest"],)).fetchone()[0]))

    def finding(self,c,i,kind,evidence,run=None,material=True):
        circle=i["circle_id"] if i else None
        key=i["id"] if i else None
        signature=digest([circle,key,kind,evidence])
        c.execute("""INSERT INTO findings(id,signature,circle_id,intent,kind,severity,evidence,first_run,last_run,state)
            VALUES(?,?,?,?,?,?,?,?,?,'open') ON CONFLICT(signature) DO UPDATE SET last_run=COALESCE(excluded.last_run,last_run),
            state=CASE WHEN state='resolved' THEN 'reopened' ELSE state END""",
            (uid(),signature,circle,key,kind,"material" if material else "timing",evidence,run,run))

    def work(self):
        self.available()
        now=self.s.now()
        with self.s.db.transaction(True) as c:
            notice=c.execute("SELECT * FROM inbox WHERE state='queued' AND due<=? ORDER BY received LIMIT 1",(now,)).fetchone()
            if notice:
                c.execute("UPDATE intents SET due=? WHERE id=? AND sent IS NOT NULL AND state NOT IN ('stale','failed')",(now,notice["intent"]))
                c.execute("UPDATE inbox SET state='processed' WHERE id=?",(notice["id"],))
            i=c.execute("""SELECT * FROM intents WHERE state IN ('queued','pending','uncertain','settling','return_pending')
                AND due<=? AND ((SELECT restored FROM environment) IS NULL OR
                (sent IS NOT NULL AND EXISTS(SELECT 1 FROM reconstructions WHERE completed IS NULL)) OR
                (NOT EXISTS(SELECT 1 FROM reconstructions WHERE completed IS NULL) AND NOT EXISTS
                (SELECT 1 FROM term_intents x WHERE x.intent=intents.id))) ORDER BY due,created,rowid LIMIT 1""",(now,)).fetchone()
            if not i:
                return bool(notice)
            link=money.binding(c,i["id"])
            recovering=lookup_allowed(c,i)
            dispatch=False
            if link:
                if not recovering:
                    require_current(c)
                if not self.supports_member_accounts():
                    self.finding(c,i,"unsupported member account integration",digest(i["id"]))
                    c.execute("UPDATE intents SET due=? WHERE id=?", (now+3600,i["id"]))
                    return True
                dispatch=bool(link["transfer"] and c.execute(
                    "SELECT 1 FROM batch_dispatch WHERE transfer=?", (link["transfer"],)).fetchone())
            lookup_only=i["kind"]=="payout" and c.execute("SELECT 1 FROM restore_requests WHERE request_id=?",(i["request_id"],)).fetchone()
            send=i["sent"] is None and not lookup_only
            if send and link and i["kind"]=="collection" and not money.collection_open(c,link,i["owner"],self.s.now()):
                c.execute("UPDATE intents SET state='stale' WHERE id=?",(i["id"],))
                return True
            if send and link and i["kind"]=="payout":
                if not self._open(c,i["circle_id"]):
                    c.execute("UPDATE intents SET due=? WHERE id=?", (now+60,i["id"]))
                    return True
                try:
                    ready=money.authorize_claim(self,c,link,self.s.now())
                except DomainError:
                    c.execute("UPDATE intents SET state='stale' WHERE id=?",(i["id"],))
                    return True
                if not ready or not self._open(c,i["circle_id"]):
                    c.execute("UPDATE intents SET due=? WHERE id=?",(now+60,i["id"]))
                    return True
            elif send and i["kind"]=="payout":
                try:
                    self._validate_signers(c,i)
                except DomainError:
                    c.execute("UPDATE intents SET state='stale' WHERE id=?",(i["id"],))
                    return True
                rules=c.execute("SELECT * FROM circles WHERE id=?",(i["circle_id"],)).fetchone()
                f=provider_funds(c,rules)
                if not self._open(c,i["circle_id"]) or f["balance"]<f["committed"]+f["fee_hold"]+f["reserve_target"]:
                    c.execute("UPDATE intents SET due=? WHERE id=?",(now+60,i["id"]))
                    return True
            dest=self._destination_data(c,i)
            # Commit claim before calling the provider. A crash here only permits a GET.
            c.execute("""UPDATE intents SET sent=COALESCE(sent,?),state='uncertain',due=?,attempts=attempts+1
                         WHERE id=?""",(now,now+max(60,min(3600,2**min(i["attempts"]+1,12))),i["id"]))
            money.provider_state(c,link,"uncertain",now)
        try:
            obj=None
            if link and link["transfer"] and not dispatch:
                if recovering:
                    return True
                send=batches.secure(self,i,link["transfer"])
                if not send:
                    return True
            elif send and link and i["kind"]=="collection":
                self.p.register_title(reference(i),i["owner"])
            if not send or i["kind"]=="payout":
                obj=self.p.lookup(i)
            if obj is None and send:
                obj=self.p.send(i,dest)
            if not obj:
                return True
            state,at=self.p.validate(i,obj,dest)
            with self.s.db.transaction(True) as c:
                live=c.execute("SELECT * FROM intents WHERE id=?",(i["id"],)).fetchone()
                if live["state"] in ("confirmed","refunded","returned","failed","stale"):
                    return True
                if live["paid_at"] is not None and state in ("pending","failed"):
                    self.finding(c,live,"out-of-order status",digest([obj["id"],obj["status"]]))
                    return True
                url=obj.get("invoice_url","")
                parsed=urlsplit(url)
                checkout=url if parsed.scheme=="https" and parsed.netloc in ("checkout.xendit.co","checkout-staging.xendit.co") else None
                c.execute("""UPDATE intents SET remote_id=?,checkout=COALESCE(?,checkout),provider_status=?,state=?,
                    paid_at=COALESCE(paid_at,?),due=? WHERE id=?""",(obj["id"],checkout,obj["status"],state,at,now+min(3600,60*2**min(6,i["attempts"])),i["id"]))
                if link and link["transfer"] and state=="failed":
                    batches.verify(self,c,i,link["transfer"],"released")
                money.provider_state(c,link,state,now)
                if state=="failed" and i["kind"]=="payout":
                    c.execute("DELETE FROM restore_requests WHERE request_id=?",(i["request_id"],))
            if state in ("settling","return_pending"):
                page=self.p.statement(min(i["created"],at or i["created"])-86400,now,reference=reference(i))
                if page.get("has_more") is not False:
                    raise DomainError("Incomplete reference search.")
                with self.s.db.transaction(True) as c:
                    live=c.execute("SELECT * FROM intents WHERE id=?",(i["id"],)).fetchone()
                    for entry in page["data"]:
                        self.observe(c,live,entry)
        except Uncertain:
            pass
        except (DomainError,ValueError,KeyError,TypeError,IndexError) as exc:
            with self.s.db.transaction(True) as c:
                self.finding(c,i,"provider evidence requires review",digest([i["id"],str(exc) if isinstance(exc,DomainError) else type(exc).__name__]))
        return True

    def evidence(self,c,i,r):
        if not isinstance(r,dict) or not isinstance(r.get("id"),str) or not ID.fullmatch(r["id"]) or r.get("business_id")!=self.p.account or r.get("currency")!="IDR" or r.get("reference_id")!=reference(i):
            raise DomainError("Statement account, reference or currency mismatch.")
        kind=r.get("type")
        collection=i["kind"]=="collection"
        original="PAYMENT" if collection else "DISBURSEMENT"
        correcting=kind=="REFUND"
        if kind!=original and not correcting:
            raise DomainError("Unsupported provider transaction.")
        if r.get("product_id")!=i["remote_id"]:
            raise DomainError("Statement product identifier mismatch.")
        incoming=collection!=correcting
        if r.get("cashflow")!=("MONEY_IN" if incoming else "MONEY_OUT"):
            raise DomainError("Statement direction mismatch.")
        if not collection and not correcting and r.get("account_identifier") not in (None,"",self._destination_data(c,i)["account_number"]):
            raise DomainError("Statement destination mismatch.")
        amount=whole(r.get("amount"))
        if not amount or (amount!=i["amount"] and not correcting):
            raise DomainError("Statement principal mismatch.")
        fees=r.get("fee")
        if not isinstance(fees,dict) or any(value for key,value in fees.items()
                                             if key not in ("xendit_fee","value_added_tax")):
            raise DomainError("The provider fee breakdown requires review.")
        fee=whole(fees.get("xendit_fee"))+whole(fees.get("value_added_tax"))
        tag=("refund" if collection else "return") if correcting else i["kind"]
        return dict(id=r["id"],kind=tag,gross=amount if incoming else -amount,fee=fee,occurred=instant(r["created"]),
                    settled=r.get("status")=="SUCCESS" and r.get("settlement_status")=="SETTLED")

    def observe(self,c,i,row,*,correction=False):
        link=money.binding(c,i["id"])
        if link and not lookup_allowed(c,i):
            require_current(c)
        e=self.evidence(c,i,row)
        if not e["settled"]:
            if row.get("status") not in ("SUCCESS","PENDING"):
                raise DomainError("Nonsettling or reversed statement requires review.")
            return "pending"
        signature=digest(e)
        old=c.execute("SELECT * FROM movements WHERE id=?",(e["id"],)).fetchone()
        if old:
            if old["intent"]!=i["id"] or old["proof"]!=signature:
                raise DomainError("Previously recorded statement changed.")
            return "recorded"
        primary=c.execute("SELECT * FROM movements WHERE intent=? AND parent IS NULL",(i["id"],)).fetchone()
        change=e["kind"] in ("refund","return")
        if change and not correction:
            return "review"
        if change:
            if not primary:
                raise DomainError("Linked original has not settled.")
            total=c.execute("SELECT COALESCE(SUM(ABS(gross)),0) FROM movements WHERE parent=?",(primary["id"],)).fetchone()[0]
            if total+abs(e["gross"])>abs(primary["gross"]):
                raise DomainError("Correction exceeds original principal.")
        elif primary or i["paid_at"] is None:
            raise DomainError("Missing confirmed product status or duplicate payment.")
        c.execute("INSERT INTO movements VALUES(?,?,?,?,?,?,?,?,?)",(e["id"],i["id"],e["kind"],e["gross"],e["fee"],e["occurred"],self.s.now(),primary["id"] if change else None,signature))
        if self.daily_fee_hold and (not link or link["transfer"] and not change):
            allowance = self.daily_fee_hold if not link else min(self.daily_fee_hold, max(0,i["fee_cap"]-e["fee"]))
            if allowance:
                c.execute("INSERT INTO unbilled_fees VALUES(?,?,?,?)",(e["id"],i["id"],allowance,allowance))
        if not change:
            state="confirmed"
            if i["kind"]=="collection":
                month=datetime.fromtimestamp(i["paid_at"],timezone.utc).strftime("%Y-%m")
                c.execute("INSERT INTO source_contributions VALUES(?,?,?,?,?,?,?)",(i["id"],i["circle_id"],i["owner"],month,i["amount"],i["amount"],self.s.db.mode))
            else:
                c.execute("UPDATE requests SET status='paid',decision_reason='Provider test payout settled.' WHERE id=?",(i["request_id"],))
                if e["fee"]>i["fee_cap"]:
                    self.finding(c,i,"payout fee above approved allowance",signature)
        else:
            full=total+abs(e["gross"])==abs(primary["gross"])
            state=("refunded" if i["kind"]=="collection" else "returned") if full else "confirmed"
            if i["kind"]=="collection":
                c.execute("UPDATE source_contributions SET remaining=remaining+? WHERE id=?",(e["gross"],i["id"]))
            elif full:
                c.execute("UPDATE requests SET status='reversed',decision_reason='Linked test provider return settled.' WHERE id=?",(i["request_id"],))
        if link:
            money.post_provider(self,c,link,i,e)
        c.execute("UPDATE intents SET state=? WHERE id=?",(state,i["id"]))
        return "posted"
