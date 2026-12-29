"""Independent, restartable transaction-window comparison and discrepancy review."""
import json
import os
from . import money
from .recovery import lookup_allowed
from .db import require_current
from .domain import DomainError, uid
from .provider import Uncertain, canonical, digest, instant, reference, whole
from .billing import Billing


class Reconciliation(Billing):
    def __init__(self,payments,operators=()):
        self.pay=payments
        self.s,self.p=payments.s,payments.p
        self.operators=frozenset(operators or filter(None,os.getenv("COMMONSPRING_OPERATORS","").split(",")))

    def operator(self,user):
        if user not in self.operators:
            raise DomainError("Operator access required.",403)

    def run(self,*,full=False,pages=10):
        self.pay.available()
        now=self.s.now()
        with self.s.db.transaction(True) as c:
            current=c.execute("SELECT * FROM runs WHERE state='scanning' ORDER BY rowid DESC LIMIT 1").fetchone()
            if not current:
                first=c.execute("SELECT opened FROM environment").fetchone()[0]
                first=min(first,c.execute("SELECT COALESCE(MIN(created),?) FROM intents",(now,)).fetchone()[0],now)
                prev=c.execute("SELECT end FROM runs WHERE complete=1 ORDER BY rowid DESC LIMIT 1").fetchone()
                start=first if full or not prev else max(first,prev[0]-7*86400)
                key=uid()
                c.execute("""INSERT INTO runs(id,account,mode,start,end,at,pages,complete,state) VALUES(?,?,?,?,?,?,0,0,'scanning')""",
                          (key,self.s.db.account,self.s.db.mode,start,now,now))
            else:
                key=current["id"]
        for _ in range(min(100,max(1,pages))):
            with self.s.db.transaction() as c:
                r=c.execute("SELECT * FROM runs WHERE id=?",(key,)).fetchone()
            if r["state"]!="scanning":
                break
            try:
                page=self.p.statement(r["start"],r["end"],r["cursor"])
                rows=page["data"]
                more=page["has_more"]
                if type(more) is not bool or not isinstance(rows,list) or len(rows)>100 or (more and not rows):
                    raise DomainError("Invalid statement page.")
                cash=None if more else self.p.cash(r["end"])
                with self.s.db.transaction(True) as c:
                    check=c.execute("SELECT cursor,state FROM runs WHERE id=?",(key,)).fetchone()
                    if check["cursor"]!=r["cursor"] or check["state"]!="scanning":
                        continue
                    for obj in rows:
                        rid=obj.get("id")
                        if not isinstance(rid,str) or not rid or not c.execute("INSERT OR IGNORE INTO run_items VALUES(?,?)",(key,rid)).rowcount:
                            raise DomainError("Repeated or missing provider pagination identifier.")
                        self.compare(c,key,obj)
                    cursor=rows[-1]["id"] if rows else r["cursor"]
                    c.execute("UPDATE runs SET cursor=?,pages=pages+1,seen=seen+? WHERE id=?",(cursor,len(rows),key))
                    if not more:
                        self.finish(c,r,cash)
                if not more:
                    break
            except (DomainError,Uncertain,KeyError,ValueError,TypeError) as exc:
                with self.s.db.transaction(True) as c:
                    c.execute("UPDATE runs SET state='incomplete' WHERE id=? AND state='scanning'",(key,))
                break
        with self.s.db.transaction() as c:
            return dict(c.execute("SELECT * FROM runs WHERE id=?",(key,)).fetchone())

    def compare(self,c,key,obj):
        ref=obj.get("reference_id")
        i=self.pay.from_reference(c,ref)
        evidence=digest([obj.get("id"),obj.get("business_id"),obj.get("currency"),obj.get("amount"),obj.get("status")])
        if obj.get("type") == "SPONSOR_CREDIT" and self.pay.supports_member_accounts():
            try:
                amount = whole(obj["amount"])
                settled = (obj["status"] == "SUCCESS" and obj["settlement_status"] == "SETTLED"
                           and obj["cashflow"] == "MONEY_IN" and obj["business_id"] == self.p.account
                           and obj["currency"] == "IDR" and not any(obj["fee"].values()) and amount
                           and obj["id"] == ref and obj == self.p.transaction(ref))
                prior = c.execute("SELECT amount,at FROM sponsor_entries WHERE event=?", (ref,)).fetchone()
                at = instant(obj["created"])
                if not settled or prior and tuple(prior) != (amount, at):
                    raise DomainError("Conflicting sponsor evidence.")
                if not prior:
                    c.execute("INSERT INTO sponsor_entries VALUES(?,NULL,?,?)", (ref,amount,at))
            except (DomainError,KeyError,TypeError,ValueError):
                self.pay.finding(c,None,"sponsor evidence mismatch",evidence,key)
            return
        batch=c.execute("SELECT * FROM fee_batches WHERE external_id=?",(obj.get("id"),)).fetchone()
        if batch:
            if batch["state"]=="posted" and self.fee_matches(batch,obj):
                return
            self.pay.finding(c,None,"account fee allocation pending or mismatched",evidence,key)
            return
        if not i:
            self.pay.finding(c,None,"unallocated provider transaction",evidence,key)
            return
        try:
            e=self.pay.evidence(c,i,obj)
            old=c.execute("SELECT * FROM movements WHERE id=?",(e["id"],)).fetchone()
            if old:
                if old["intent"]!=i["id"] or not e["settled"] or old["proof"]!=digest(e):
                    raise DomainError("Recorded transaction changed.")
                return
            if not e["settled"]:
                if obj.get("status") not in ("PENDING","SUCCESS"):
                    raise DomainError("Failed, reversed or unknown statement status.")
                self.pay.finding(c,i,"awaiting settlement",e["id"],key,False)
            elif e["kind"] in ("refund","return"):
                c.execute("INSERT INTO run_deltas VALUES(?,?,?)",(key,e["id"],e["gross"]-e["fee"]))
                # Persist a normalized reference. Approval fetches fresh independent evidence.
                self.pay.finding(c,i,"linked provider correction",canonical([e["id"],digest(e)]),key)
                c.execute("""INSERT OR IGNORE INTO correction_details SELECT id,?,? FROM findings WHERE intent=? AND kind='linked provider correction' AND evidence=?""",
                          (e["gross"],e["fee"],i["id"],canonical([e["id"],digest(e)])))
            else:
                c.execute("INSERT INTO run_deltas VALUES(?,?,?)",(key,e["id"],e["gross"]-e["fee"]))
                self.pay.finding(c,i,"settled provider entry missing locally",e["id"],key)
                c.execute("UPDATE intents SET due=? WHERE id=? AND sent IS NOT NULL",(self.s.now(),i["id"]))
        except (DomainError,KeyError,TypeError,ValueError):
            self.pay.finding(c,i,"statement details disagree",evidence,key)

    def finish(self,c,r,cash):
        key=r["id"]
        for m in c.execute("""SELECT i.*,m.id AS posting FROM movements m JOIN intents i ON i.id=m.intent
                WHERE m.kind!='fee' AND m.occurred BETWEEN ? AND ? AND NOT EXISTS(SELECT 1 FROM run_items s WHERE s.run=? AND s.external_id=m.id)""",
                (r["start"],r["end"],key)):
            self.pay.finding(c,m,"local entry absent from provider page",m["posting"],key)
        local=c.execute("SELECT COALESCE(SUM(gross-fee),0) FROM movements WHERE occurred<=?",(r["end"],)).fetchone()[0]
        local += c.execute("""SELECT COALESCE(SUM(amount),0) FROM sponsor_entries
                         WHERE transfer IS NULL AND at<=?""",(r["end"],)).fetchone()[0]
        for credit in c.execute("""SELECT event FROM sponsor_entries WHERE transfer IS NULL AND at BETWEEN ? AND ?
                AND NOT EXISTS(SELECT 1 FROM run_items WHERE run=? AND external_id=event)""",
                (r["start"],r["end"],key)):
            self.pay.finding(c,None,"sponsor receipt missing",digest(credit[0]),key)
        if money.sponsor(c)["available"] < 0:
            self.pay.finding(c,None,"sponsor shortfall",digest(money.sponsor(c)),key)
        for batch in c.execute("""SELECT external_id FROM fee_batches WHERE state='posted' AND occurred BETWEEN ? AND ?
                   AND NOT EXISTS(SELECT 1 FROM run_items WHERE run=? AND external_id=fee_batches.external_id)""",(r["start"],r["end"],key)):
            self.pay.finding(c,None,"allocated account fee absent from statement",batch[0],key)
        assigned=c.execute("SELECT COALESCE(SUM(delta),0) FROM run_deltas WHERE run=?",(key,)).fetchone()[0]
        if local+assigned!=cash:
            self.pay.finding(c,None,"account cash difference",canonical({"local":local,"provider":cash}),key)
        # Reconcile the ownership side as well as external cash. Encumbrances
        # remain inside ownership until confirmation, so never add them here.
        for period in c.execute("""SELECT DISTINCT x.term FROM movements m
               JOIN term_intents x ON m.intent=x.intent WHERE m.occurred BETWEEN ? AND ?""",
               (r["start"],r["end"])):
            term=period[0]
            owned=c.execute("SELECT COALESCE(SUM(balance),0) FROM ownership_totals WHERE term=?", (term,)).fetchone()[0]
            posted=c.execute("""SELECT COALESCE(SUM(gross-fee),0) FROM movements m JOIN term_intents x
               ON x.intent=m.intent WHERE x.term=?""",(term,)).fetchone()[0]
            posted += c.execute("""SELECT COALESCE(SUM(amount),0) FROM ownership_entries
                                  WHERE term=? AND kind='move'""",(term,)).fetchone()[0]
            posted -= c.execute("""SELECT COALESCE(SUM(e.amount),0) FROM sponsor_entries e JOIN payment_orders o
                                  ON o.id=e.transfer WHERE o.term=?""",(term,)).fetchone()[0]
            if owned!=posted or not money._solvent(c,term):
                self.pay.finding(c,None,"unreconciled agreement ownership",digest([term,posted,owned]),key)
        if self.pay.supports_member_accounts():
            # Independent synthetic balances aggregate a person's free and committed
            # titles across contracts. The sponsor and historic gifts are outside.
            local_members = dict(c.execute("""SELECT owner,SUM(balance) FROM ownership_totals b
                JOIN terms t ON t.id=b.term WHERE t.policy_version IN (5,6) AND b.owner!='#fee'
                GROUP BY owner HAVING SUM(balance)!=0"""))
            remote_members = self.p.member_totals(r["end"])
            if local_members != remote_members:
                self.pay.finding(c,None,"member account difference",digest([local_members,remote_members]),key)
            if c.execute("""SELECT 1 FROM ownership_totals b JOIN terms t ON t.id=b.term WHERE t.policy_version IN (5,6)
                AND (b.committed != COALESCE((SELECT SUM(e.locked) FROM ownership_entries e
                    WHERE e.term=b.term AND e.owner=b.owner),0) OR
                    b.balance != COALESCE((SELECT SUM(e.amount) FROM ownership_entries e
                    WHERE e.term=b.term AND e.owner=b.owner),0)) LIMIT 1""").fetchone():
                self.pay.finding(c,None,"title journal mismatch",digest("projection"),key)
        count=c.execute("SELECT count(*) FROM findings WHERE severity='material' AND state!='resolved'").fetchone()[0]
        c.execute("UPDATE runs SET state=?,complete=1,cash=?,local_cash=? WHERE id=?",("review" if count else "matched",cash,local,key))

    def review(self,user,key,note,action):
        self.operator(user)
        with self.s.db.transaction(True) as c:
            f=c.execute("SELECT * FROM findings WHERE id=?",(key,)).fetchone()
            if not f:
                raise DomainError("Finding not found.",404)
            if action=="assign":
                c.execute("UPDATE findings SET owner=?,note=?,state='investigating' WHERE id=?",(user,note,key))
            elif action=="resolve":
                if not f["owner"] or f["owner"]==user or not f["note"]:
                    raise DomainError("A second operator must review the investigation.",403)
                run=c.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
                if not run or not run["complete"] or run["end"]<self.s.now()-86400 or run["id"]==f["last_run"] or (f["first_run"] and run["start"]>c.execute("SELECT start FROM runs WHERE id=?",(f["first_run"],)).fetchone()[0]):
                    raise DomainError("Run a covering reconciliation and clear the underlying difference.",409)
                c.execute("UPDATE findings SET reviewed=?,resolution=?,state='resolved' WHERE id=?",(user,note,key))
            else:
                raise DomainError("Unknown review action.")
            c.execute("INSERT INTO review_log(finding,actor,action,note,at) VALUES(?,?,?,?,?)",(key,user,action,note,self.s.now()))
        return {"recorded":True}

    def correction_terms(self,c,i,signature):
        dest=self.pay._latest(c,i["circle_id"],i["owner"]) if i["kind"]=="payout" else None
        link=money.binding(c,i["id"])
        policy=i["policy"] if link else self.s.policy(c,i["circle_id"])["version"]
        target=[link["term"],link["transfer"]] if link else i["request_id"]
        binding=digest([self.s.db.mode,self.s.db.account,signature,i["id"],target,i["dest"],dest["id"] if dest else None,policy,"IDR"])
        return dict(digest=binding,policy=policy,destination=dest["version"] if dest else None,request=i["request_id"])

    def correction(self,user,key,expected):
        with self.s.db.transaction() as c:
            f=c.execute("SELECT * FROM findings WHERE id=? AND kind='linked provider correction' AND state!='resolved'",(key,)).fetchone()
            if not f:
                raise DomainError("Linked correction not found.",404)
            i=c.execute("SELECT * FROM intents WHERE id=?",(f["intent"],)).fetchone()
            self.s._access(c,user,i["circle_id"],True)
            link=money.binding(c,i["id"])
            if link:
                if not lookup_allowed(c,i):
                    require_current(c)
                if user not in money._stewards(self.s,c,money._term(c,link["term"]))-{i["owner"]}:
                    raise DomainError("An independent steward of this agreement must review.",403)
            original_id,signature=json.loads(f["evidence"])
            shown=self.correction_terms(c,i,signature)
        if expected!=shown["digest"]:
            raise DomainError("Review the exact correction again.",409)
        if i["kind"]=="payout":
            with self.s.db.transaction() as c:
                dest=self.pay._destination_data(c,i)
            product=self.p.lookup(i)
            if not product or self.p.validate(i,product,dest)[0]!="return_pending":
                raise DomainError("The payout product has no independently confirmed return.",409)
        page=self.p.statement(i["created"]-86400,self.s.now(),reference=reference(i))
        obj=next((r for r in page["data"] if r["id"]==original_id),None)
        if page.get("has_more") is not False or not obj:
            raise DomainError("Cannot verify the linked correction.",409)
        with self.s.db.transaction(True) as c:
            i=c.execute("SELECT * FROM intents WHERE id=?",(i["id"],)).fetchone()
            eligible=self.s._stewards(c,i["circle_id"])-{i["owner"]}
            link=money.binding(c,i["id"])
            if link:
                if not lookup_allowed(c,i):
                    require_current(c)
                eligible &= money._stewards(self.s,c,money._term(c,link["term"]))
            e=self.pay.evidence(c,i,obj)
            binding=self.correction_terms(c,i,signature)["digest"]
            if binding!=expected:
                raise DomainError("Correction terms changed. Review again.",409)
            if user not in eligible or len(eligible)<2 or digest(e)!=signature or not e["settled"]:
                raise DomainError("A current independent steward and matching settled evidence are required.",403)
            c.execute("INSERT OR IGNORE INTO correction_signatures VALUES(?,?,?,?,?)",(key,user,binding,signature,self.s.now()))
            signers={r[0] for r in c.execute("""SELECT signer FROM correction_signatures JOIN factors ON user_id=signer
                WHERE finding=? AND binding=? AND active""",(key,binding))}
            if len(signers & eligible)>=2:
                self.pay.observe(c,i,obj,correction=True)
                self.s._audit(c,i["circle_id"],user,"provider.correction",key)
                return {"state":"recorded"}
            return {"state":"awaiting second steward"}

    def control(self,user,scope,action,note):
        self.operator(user)
        with self.s.db.transaction(True) as c:
            if scope!="account" and not c.execute("SELECT 1 FROM circles WHERE id=?",(scope,)).fetchone():
                raise DomainError("Scope unavailable.",404)
            if c.execute("SELECT 1 FROM pauses WHERE scope=? AND actor IN ('reconstruction','emergency')",
                         (scope,)).fetchone():
                raise DomainError("Use the independent emergency or recovery review procedure.",409)
            if action=="pause":
                c.execute("INSERT OR REPLACE INTO pauses VALUES(?,?,?,?)",(scope,note,user,self.s.now()))
            else:
                pause=c.execute("SELECT * FROM pauses WHERE scope=?",(scope,)).fetchone()
                latest=c.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
                if not pause or pause["actor"]=="restore" or user==pause["actor"] or not latest or not latest["complete"] or latest["end"]<max(pause["at"],self.s.now()-86400):
                    raise DomainError("Another operator must review a complete recent run after the pause.",409)
                if c.execute("""SELECT 1 FROM findings WHERE state!='resolved' AND severity='material'
                           AND (circle_id IS NULL OR circle_id=? OR ?='account')""",(scope,scope)).fetchone():
                    raise DomainError("Material differences need resolution first.",409)
                env=c.execute("SELECT * FROM environment").fetchone()
                if scope=="account" and env["restored"] is not None and env["cleared"] is None:
                    if latest["start"]>env["opened"] or c.execute("""SELECT 1 FROM intents WHERE kind='payout' AND sent IS NOT NULL
                             AND state NOT IN ('failed','confirmed','returned','refunded')""").fetchone():
                        raise DomainError("Confirm all in-flight transfers and reconcile from account opening.",409)
                    c.execute("UPDATE environment SET cleared=?",(self.s.now(),))
                c.execute("DELETE FROM pauses WHERE scope=?",(scope,))
            c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES(?,?,?,?)",(user,action+' '+note,scope,self.s.now()))
        return {"recorded":True}

    def dashboard(self,user,page=1):
        self.operator(user)
        with self.s.db.transaction() as c:
            return dict(mode=self.s.db.mode,runs=[dict(r) for r in c.execute("SELECT id,start,end,at,pages,seen,complete,cash,local_cash,state FROM runs ORDER BY rowid DESC LIMIT 12")],
                findings=[dict(r) for r in c.execute("SELECT id,kind,severity,state,circle_id,owner,note,resolution,evidence FROM findings ORDER BY rowid DESC LIMIT 25 OFFSET ?",((page-1)*25,))],
                pauses=[dict(r) for r in c.execute("SELECT scope,reason,at FROM pauses LIMIT 50")],
                backlog=c.execute("SELECT count(*) FROM intents WHERE state IN ('queued','uncertain','pending','settling')").fetchone()[0],
                unread_callbacks=c.execute("SELECT count(*) FROM inbox WHERE state='queued'").fetchone()[0],limit=self.pay.backlog_limit)
