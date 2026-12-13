"""Allocate a separately evidenced aggregate provider charge across originating circles."""
from .domain import DomainError
from .provider import digest, instant, whole


class Billing:
    def fee_matches(self,batch,obj):
        return (obj.get("id")==batch["external_id"] and obj.get("business_id")==self.p.account and obj.get("currency")=="IDR"
            and obj.get("type") in ("PLATFORM_FEE","OTHER") and obj.get("status")=="SUCCESS" and obj.get("settlement_status")=="SETTLED"
            and obj.get("cashflow")=="MONEY_OUT" and whole(obj.get("amount"))==batch["amount"] and instant(obj["created"])==batch["occurred"]
            and not any((obj.get("fee") or {}).get(k) for k in ("xendit_fee","value_added_tax","third_party_withholding_tax","xendit_withholding_tax")))

    def import_fee(self,user,data):
        self.operator(user)
        self.pay.available()
        obj=self.p.transaction(data.external_id)
        rows=sorted((l.intent,l.amount) for l in data.lines)
        if len({k for k,a in rows})!=len(rows):
            raise DomainError("Include each originating payment once.")
        total=sum(a for k,a in rows)
        batch=dict(external_id=data.external_id,amount=total,occurred=instant(obj["created"]))
        binding=digest([self.s.db.mode,self.s.db.account,"IDR",data.report,batch,rows])
        if not self.fee_matches(batch,obj):
            raise DomainError("Allocation must match the complete settled provider debit.",409)
        with self.s.db.transaction(True) as c:
            prior=c.execute("SELECT binding FROM fee_batches WHERE external_id=?",(data.external_id,)).fetchone()
            if prior:
                if prior[0]!=binding:
                    raise DomainError("This debit already has a different allocation.",409)
                return {"digest":binding}
            for key,a in rows:
                if c.execute("SELECT 1 FROM term_intents WHERE intent=?", (key,)).fetchone():
                    raise DomainError("This agreement has no authorization for an aggregate fee. Investigate the debit.",409)
                if not c.execute("SELECT 1 FROM movements WHERE intent=? AND parent IS NULL",(key,)).fetchone():
                    raise DomainError("Every billing line must identify a settled originating payment.",409)
            c.execute("INSERT INTO fee_batches VALUES(?,?,?,?,?,'pending',?)",(data.external_id,data.report,binding,total,batch["occurred"],user))
            c.executemany("INSERT INTO fee_lines VALUES(?,?,?)",[(data.external_id,k,a) for k,a in rows])
        return {"digest":binding}

    def sign_fee(self,user,circle,key,signature):
        self.pay.available()
        with self.s.db.transaction() as c:
            self.s._access(c,user,circle,True)
            if not c.execute("SELECT 1 FROM fee_lines l JOIN intents i ON i.id=l.intent WHERE batch=? AND circle_id=?",(key,circle)).fetchone():
                raise DomainError("Fee allocation unavailable.",404)
        obj=self.p.transaction(key)
        with self.s.db.transaction(True) as c:
            batch=c.execute("SELECT * FROM fee_batches WHERE external_id=?",(key,)).fetchone()
            if not batch or batch["binding"]!=signature or not self.fee_matches(batch,obj):
                raise DomainError("Review a current, matching billing allocation.",409)
            rows=c.execute("SELECT l.*,i.circle_id,i.owner,i.kind FROM fee_lines l JOIN intents i ON i.id=l.intent WHERE batch=?",(key,)).fetchall()
            scopes={r["circle_id"] for r in rows}
            eligible={cid:self.s._stewards(c,cid)-{r["owner"] for r in rows if r["circle_id"]==cid and r["kind"]=="payout"} for cid in scopes}
            if user not in eligible.get(circle,set()):
                raise DomainError("An independent circle steward must approve the fee.",403)
            if batch["state"]=="posted":
                return {"state":"posted"}
            c.execute("INSERT OR IGNORE INTO fee_approvals VALUES(?,?,?,?)",(key,circle,user,signature))
            for cid in scopes:
                signed={r[0] for r in c.execute("""SELECT signer FROM fee_approvals JOIN factors ON user_id=signer
                       WHERE batch=? AND circle_id=? AND binding=? AND active""",(key,cid,signature))}
                if len(signed & eligible[cid])<2:
                    return {"state":"awaiting approvals"}
            for r in rows:
                parent=c.execute("SELECT id FROM movements WHERE intent=? AND parent IS NULL",(r["intent"],)).fetchone()[0]
                c.execute("INSERT INTO movements VALUES(?,?,'fee',0,?,?,?,?,?)",(digest([key,r["intent"]]),r["intent"],r["amount"],batch["occurred"],self.s.now(),parent,signature))
                to_cover=r["amount"]
                for hold in c.execute("SELECT movement,remaining FROM unbilled_fees WHERE intent=? AND remaining>0 ORDER BY rowid",(r["intent"],)).fetchall():
                    covered=min(to_cover,hold["remaining"])
                    c.execute("UPDATE unbilled_fees SET remaining=remaining-? WHERE movement=?",(covered,hold["movement"]))
                    to_cover-=covered
                    if not to_cover:
                        break
            c.execute("UPDATE fee_batches SET state='posted' WHERE external_id=?",(key,))
        return {"state":"posted"}
