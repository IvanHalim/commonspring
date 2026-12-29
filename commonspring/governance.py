"""Member ballots, prospective contribution agreements and confidential adjustments."""
import json
from datetime import datetime, timezone
from .domain import DomainError, uid
from .provider import canonical
from . import independent


def month(at):
    return datetime.fromtimestamp(at,timezone.utc).strftime("%Y-%m")


def following(at):
    d=datetime.fromtimestamp(at,timezone.utc)
    return f"{d.year+(d.month==12):04d}-{d.month%12+1:02d}"


class Governance:
    def policy(self,c,circle):
        current=c.execute("SELECT version,request_cap,monthly,effective FROM circle_policies WHERE circle_id=? ORDER BY version DESC LIMIT 1",(circle,)).fetchone()
        if current:
            return dict(current)
        row=c.execute("SELECT request_cap,created_at FROM circles WHERE id=?",(circle,)).fetchone()
        return dict(version=0,request_cap=row[0],monthly=0,effective=row[1])

    def propose(self,user,circle,data):
        with self.db.transaction(True) as c:
            self._access(c,user,circle)
            self._consent(c,circle,user)
            old=self.policy(c,circle)
            new=dict(request_cap=old["request_cap"],monthly=old["monthly"])
            proposed=dict(new)
            target,replacement=data.target,data.replacement
            if data.kind=="amend":
                if target or replacement or (data.request_cap is None and data.monthly is None):
                    raise DomainError("Specify the prospective rule change.")
                for k in proposed:
                    if getattr(data,k) is not None:
                        proposed[k]=getattr(data,k)
                if proposed==new:
                    raise DomainError("The proposed rules are already in effect.",409)
            else:
                if not target or target==user or data.monthly is not None or data.request_cap is not None:
                    raise DomainError("Nominate another active member and specify a role action.")
                role=self._access(c,target,circle)["role"]
                if (role=="member")!=(data.kind=="appoint"):
                    raise DomainError("The target role has changed.",409)
                if data.kind=="replace":
                    if replacement in (None,user,target) or self._access(c,replacement,circle)["role"]!="member":
                        raise DomainError("Select a different active successor.")
                elif replacement:
                    raise DomainError("A successor is used only for replacement.")
            cid=uid()
            voters=[(cid,r[0],r[1]) for r in c.execute("SELECT user_id,joined_at FROM memberships WHERE circle_id=? AND active",(circle,)) if r[0] not in (target,replacement)]
            if len(voters)<2:
                raise DomainError("At least two non-conflicted voters are needed.",409)
            now=self.now()
            c.execute("""INSERT INTO proposals(id,circle_id,author,kind,target,replacement,before_rules,after_rules,base,reason,created,opens,closes)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(cid,circle,user,data.kind,target,replacement,canonical(new),canonical(proposed),old["version"],data.reason,now,now+86400,now+4*86400))
            c.executemany("INSERT INTO proposal_voters(proposal,voter,joined) VALUES(?,?,?)",voters)
            self._notify(c,circle,"A governance proposal is open for notice. Review the changes before voting.")
            self._audit(c,circle,user,"governance.proposed",cid)
            return {"id":cid,"opens":now+86400,"closes":now+4*86400}

    def governance_vote(self,user,circle,key,choice=None):
        with self.db.transaction(True) as c:
            self._access(c,user,circle)
            p=c.execute("SELECT * FROM proposals WHERE id=? AND circle_id=?",(key,circle)).fetchone()
            if not p:
                raise DomainError("Proposal not found.",404)
            if p["state"]!="open":
                if choice:
                    raise DomainError("Voting has closed.",409)
                return {"state":p["state"]}
            if choice is not None:
                if not p["opens"]<=self.now()<p["closes"]:
                    raise DomainError("Voting is outside the published voting period.",409)
                if not c.execute("""UPDATE proposal_voters SET choice=? WHERE proposal=? AND voter=? AND revoked=0 AND joined=
                     (SELECT joined_at FROM memberships WHERE circle_id=? AND user_id=? AND active)""",(choice,key,user,circle,user)).rowcount:
                    raise DomainError("Your current membership is outside this frozen roster.",403)
                return {"recorded":True}
            if self.now()<p["closes"]:
                raise DomainError("The full notice and voting periods must finish.",409)
            n,yes,cast=c.execute("SELECT COUNT(*),COALESCE(SUM(choice='yes'),0),COUNT(choice) FROM proposal_voters WHERE proposal=?",(key,)).fetchone()
            state="expired" if cast*2<n or cast<2 else ("passed" if yes*3>=2*n and yes>=2 else "rejected")
            if state=="passed":
                if self.policy(c,circle)["version"]!=p["base"]:
                    state="stale"
                elif p["kind"]=="amend":
                    new=json.loads(p["after_rules"])
                    c.execute("INSERT INTO circle_policies VALUES(?,?,?,?,?,?)",(circle,p["base"]+1,new["request_cap"],new["monthly"],self.now(),key))
                    c.execute("UPDATE actions SET state='stale' WHERE circle_id=? AND state='pending'",(circle,))
                    c.execute("UPDATE intents SET state='stale' WHERE kind='payout' AND circle_id=? AND sent IS NULL AND state IN ('draft','queued')",(circle,))
                else:
                    state=self._enact_role(c,circle,p)
            c.execute("UPDATE proposals SET state=?,enacted=? WHERE id=?",(state,self.now(),key))
            self._audit(c,circle,user,"governance."+state,key)
            return {"state":state}

    def _enact_role(self,c,circle,p):
        changes=[]
        if p["kind"] in ("remove","replace"):
            changes.append((p["target"],"steward","member"))
        if p["kind"] in ("appoint","replace"):
            changes.append((p["replacement"] or p["target"],"member","steward"))
        for user,old,new in changes:
            member=c.execute("SELECT role,active,joined_at FROM memberships WHERE circle_id=? AND user_id=?",(circle,user)).fetchone()
            if not member or not member["active"] or member["role"]!=old or member["joined_at"]>p["created"]:
                return "stale"
            if new=="steward":
                from .agreements import accepted
                if not accepted(c,circle,user) or c.execute("""SELECT 1 FROM cases WHERE circle_id=? AND stage!='closed' AND
                         (reviewer=? OR id IN (SELECT case_id FROM review_challenges WHERE state='pending' AND checker=?))""",(circle,user,user)).fetchone():
                    return "stale"
        for user,old,new in changes:
            c.execute("UPDATE memberships SET role=? WHERE circle_id=? AND user_id=?",(new,circle,user))
            self._membership_changed(c,circle,user,True)
        c.execute("UPDATE governance SET established=1 WHERE circle_id=?",(circle,))
        return "passed"

    def policy_accept(self,user,circle,version,accept_monthly=False):
        with self.db.transaction(True) as c:
            self._access(c,user,circle)
            if version==0 or self.policy(c,circle)["version"]!=version:
                raise DomainError("Review the current version before accepting.",409)
            c.execute("INSERT OR IGNORE INTO policy_consents VALUES(?,?,?,?,?)",(circle,version,user,self.now(),following(self.now())))
            if accept_monthly:
                c.execute("INSERT OR IGNORE INTO contribution_consents VALUES(?,?,?,?,?)",(circle,version,user,self.now(),following(self.now())))
            self._audit(c,circle,user,"rules.accepted",str(version),{"monthly_opt_in":accept_monthly})
        return {"applies_from":following(self.now())}

    def obligation(self,c,user,circle,period):
        policy=c.execute("""SELECT p.* FROM contribution_consents a JOIN circle_policies p USING(circle_id,version)
                  WHERE a.circle_id=? AND member=? AND starts<=? ORDER BY version DESC LIMIT 1""",(circle,user,period)).fetchone()
        original=policy["monthly"] if policy else 0
        h=c.execute("SELECT id,original,adjusted,reviewer FROM hardship WHERE circle_id=? AND member=? AND period=?",(circle,user,period)).fetchone()
        target=h["adjusted"] if h and h["reviewer"] and h["original"]==original else original
        paid=c.execute("SELECT COALESCE(SUM(remaining),0) FROM source_contributions WHERE NOT EXISTS (SELECT 1 FROM term_receipts r WHERE r.id=source_contributions.id) AND circle_id=? AND member=? AND period=?",(circle,user,period)).fetchone()[0]
        return dict(period=period,agreed=bool(policy),original=original,adjusted=target,paid=paid,outstanding=max(0,target-paid),participated=paid>0,hardship=dict(h) if h else None)

    def hardship_request(self,user,circle,period,amount,reason):
        with self.db.transaction(True) as c:
            self._access(c,user,circle)
            if period not in (month(self.now()),following(self.now())):
                raise DomainError("Select the current or next UTC month.")
            value=self.obligation(c,user,circle,period)
            if not value["agreed"] or amount>=value["original"] or value["hardship"]:
                raise DomainError("An existing agreed amount and a new lower adjustment are required.",409)
            key=uid()
            c.execute("INSERT INTO hardship VALUES(?,?,?,?,?,?,?,NULL,?)",(key,circle,user,period,value["original"],amount,self.protection.encrypt(reason),self.now()))
            return {"id":key}

    def hardship_review(self,user,circle,key):
        with self.db.transaction(True) as c:
            self._access(c,user,circle,True)
            if not c.execute("UPDATE hardship SET reviewer=? WHERE id=? AND circle_id=? AND member!=? AND reviewer IS NULL",(user,key,circle,user)).rowcount:
                raise DomainError("An independent steward must review this request.",409)
            self._audit(c,circle,user,"private.adjustment.approved",key)
        return {"approved":True}

    def participation(self,user,page=1):
        with self.db.transaction() as c:
            return dict(mode=self.db.mode,count=c.execute("SELECT COUNT(*) FROM credit_months WHERE member=?",(user,)).fetchone()[0],
                periods=[r[0] for r in c.execute("SELECT period FROM credit_months WHERE member=? ORDER BY period DESC LIMIT 24 OFFSET ?",(user,(page-1)*24))],
                sources=[dict(r) for r in c.execute("""SELECT period,origin,original,remaining,circle_id FROM source_contributions
                    WHERE member=? ORDER BY period DESC,id LIMIT 24 OFFSET ?""",(user,(page-1)*24))],
                changes=[dict(r) for r in c.execute("SELECT period,change,explanation FROM credit_events WHERE member=? ORDER BY id DESC LIMIT 24 OFFSET ?",(user,(page-1)*24))])

    def governance_page(self,user,circle,page=1):
        with self.db.transaction() as c:
            role=self._access(c,user,circle)["role"]
            policy=self.policy(c,circle)
            rows=[]
            for r in c.execute("SELECT * FROM proposals WHERE circle_id=? ORDER BY created DESC,rowid DESC LIMIT 12 OFFSET ?",(circle,(page-1)*12)):
                n,yes,cast=c.execute("SELECT COUNT(*),COALESCE(SUM(choice='yes'),0),COUNT(choice) FROM proposal_voters WHERE proposal=?",(r["id"],)).fetchone()
                rows.append(dict(r,yes=yes,cast=cast,eligible=n))
            start=self.now()-90*86400
            history=[dict(r) for r in c.execute("""SELECT status,count(*) AS count,ROUND(AVG(CASE WHEN decided_at IS NOT NULL THEN decided_at-created_at END)) AS mean_decision_seconds,
                MAX(CASE WHEN status IN ('voting','approved','unfunded') THEN ?-COALESCE(decided_at,created_at) END) AS oldest_pending_seconds
                FROM requests WHERE circle_id=? AND created_at BETWEEN ? AND ? GROUP BY status""",(self.now(),circle,start,self.now()))]
            hardship=[dict(id=r["id"],member=r["member"],period=r["period"],original=r["original"],adjusted=r["adjusted"],reason=self.protection.decrypt(r["reason"])) for r in c.execute(
                "SELECT * FROM hardship WHERE circle_id=? AND reviewer IS NULL AND (member=? OR ?='steward') ORDER BY created LIMIT 20",(circle,user,role))]
            approved=c.execute("""SELECT count(*) FROM requests r WHERE circle_id=? AND created_at BETWEEN ? AND ? AND
                 (status IN ('approved','unfunded','paid','reversed') OR EXISTS (SELECT 1 FROM audit_events a WHERE
                  a.circle_id=r.circle_id AND a.target_id=r.id AND a.event='request.decided' AND
                  json_extract(a.details,'$.status') IN ('approved','unfunded')))""",(circle,start,self.now())).fetchone()[0]
            monthly=bool(c.execute("SELECT 1 FROM contribution_consents WHERE circle_id=? AND member=? AND version=?",(circle,user,policy["version"])).fetchone())
            return dict(policy=policy,monthly_accepted=monthly,accepted=bool(c.execute("SELECT 1 FROM policy_consents WHERE circle_id=? AND member=? AND version=?",(circle,user,policy["version"])).fetchone()),proposals=rows,
                obligation=self.obligation(c,user,circle,month(self.now())),next_obligation=self.obligation(c,user,circle,following(self.now())),hardship=hardship,history=history,
                from_utc=start,to_utc=self.now(),denominator=sum(r["count"] for r in history),
                approved_total=approved)

    def escalation_step(self,user,key,record,action,note):
        with self.db.transaction(True) as c:
            case=self._case(c,key)
            role=self._case_role(c,case,user)
            r=c.execute("SELECT * FROM escalations WHERE case_id=? AND id=?",(key,record)).fetchone()
            if not r or role not in ("filer","review"):
                raise DomainError("Private escalation unavailable.",404)
            if action=="acknowledge" and role=="review":
                if r["state"]!="route not established":
                    raise DomainError("This record has already been handled.",409)
                c.execute("UPDATE escalations SET handler=?,acknowledgement=?,state='internally acknowledged; external route unestablished' WHERE id=?",(user,self.protection.encrypt(note),record))
            elif action=="withdraw" and role=="filer":
                c.execute("UPDATE escalations SET consent=0,state='sharing consent withdrawn' WHERE id=?",(record,))
            else:
                raise DomainError("This action requires the assigned reviewer or the filing party.",403)
            c.execute("INSERT INTO escalation_steps(record,actor,action,note,at) VALUES(?,?,?,?,?)",(record,user,action,self.protection.encrypt(note),self.now()))
        return {"recorded":True}

    def escalation(self,user,key,data=None):
        with self.db.transaction(write=True) as c:
            case=self._case(c,key)
            role=self._case_role(c,case,user)
            if role not in ("filer","review"):
                raise DomainError("Private escalation unavailable.",404)
            independent.log_escalation(c,case,user,role,self.now())
            if data:
                if role=="review" and data.consent:
                    raise DomainError("Only the filing party can record their own sharing consent.",403)
                if data.acknowledgement:
                    raise DomainError("No external recipient has an established arrangement to acknowledge cases.",409)
                c.execute("INSERT INTO escalations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(uid(),key,user,*(self.protection.encrypt(v) for v in (data.issue,data.recipient,data.scope,data.instructions)),int(data.consent),case["reviewer"],"route not established","",self.now()))
                self._event(c,case,user,"external_route_recorded","Private routing preferences recorded. No external contact.","filer")
            return dict(established=False,role=role,records=[{k:self.protection.private_text(r[k]) for k in r.keys()} for r in c.execute("SELECT id,issue,recipient,scope,instructions,consent,handler,state,acknowledgement,created FROM escalations WHERE case_id=? ORDER BY rowid DESC LIMIT 25",(key,))])
