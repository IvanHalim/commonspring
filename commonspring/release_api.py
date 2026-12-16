"""v0.3 private account, member governance and test-money entry points."""
from typing import Literal
from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field
from .schemas import Model, Money, NonnegativeMoney, Empty, Signed
from .domain import DomainError
from .provider import Uncertain


class Password(Model):
    password: str=Field(min_length=1,max_length=128)
    model_config={"str_strip_whitespace":False,"extra":"forbid"}

class Challenge(Password):
    code:str=Field(min_length=1,max_length=64)

class NewPassword(Password):
    new_password:str=Field(min_length=12,max_length=128)
    code:str=Field(default="",max_length=64)

class Proposal(Model):
    kind:Literal["appoint","remove","replace","amend"]
    target:str|None=Field(default=None,max_length=80)
    replacement:str|None=Field(default=None,max_length=80)
    request_cap:Money|None=None
    monthly:NonnegativeMoney|None=None
    reason:str=Field(min_length=10,max_length=500)

class Choice(Model):
    choice:Literal["yes","no","abstain"]

class Consent(Model):
    accept_monthly:bool=Field(default=False,strict=True)
    version:int=Field(strict=True,gt=0)
    accept:Literal[True]

class Adjustment(Model):
    period:str=Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    amount:NonnegativeMoney
    reason:str=Field(min_length=5,max_length=500)

class Escalation(Model):
    issue:str=Field(min_length=2,max_length=100)
    recipient:str=Field(min_length=2,max_length=120)
    scope:str=Field(min_length=3,max_length=400)
    instructions:str=Field(min_length=3,max_length=400)
    consent:bool=Field(strict=True)
    acknowledgement:str=Field(default="",max_length=200)

class EscalationStep(Model):
    action:Literal["acknowledge","withdraw"]
    note:str=Field(min_length=5,max_length=400)

class Destination(Model):
    account_number:str=Field(pattern=r"^[0-9]{6,24}$")
    account_holder_name:str=Field(min_length=2,max_length=80)

class Review(Model):
    action:Literal["assign","resolve"]
    note:str=Field(min_length=10,max_length=500)

class FeeLine(Model):
    intent:str=Field(pattern=r"^[A-Za-z0-9_-]{1,160}$")
    amount:Money

class FeeImport(Model):
    external_id:str=Field(pattern=r"^[A-Za-z0-9_-]{1,160}$")
    report:str=Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    lines:list[FeeLine]=Field(min_length=1,max_length=200)

class Control(Model):
    action:Literal["pause","resume"]
    scope:str=Field(min_length=1,max_length=80)
    note:str=Field(min_length=10,max_length=500)


def add_release_routes(app,s,pay,recon,auth,sensitive,cookie):
    r=APIRouter(prefix="/api")
    page_arg=Query(1,ge=1,le=100000)
    sec=s.protection

    @r.get("/security")
    def security(req:Request,user=Depends(auth)):
        return dict(enrolled=sec.enabled(user["id"]),sessions=sec.sessions(user["id"],req.cookies[cookie]),
                    operator=user["id"] in recon.operators,mode=s.db.mode,
                    custodian=user["id"] in app.state.custodians)

    @r.post("/security/enroll")
    def enroll(data:Password,user=Depends(auth)):
        return sec.start(user["id"],data.password)

    @r.post("/security/password")
    def change_password(data:NewPassword,user=Depends(auth)):
        return sec.change_password(user["id"],data.password,data.new_password,data.code)

    @r.post("/security/{operation}")
    def challenge(operation:str,data:Challenge,req:Request,user=Depends(auth)):
        if operation not in ("confirm","step","replace"):
            raise DomainError("Unknown security operation.",404)
        sec.password(user["id"],data.password)
        return sec.verify(user["id"],data.code,enroll=operation=="confirm",reset=operation=="replace",token=req.cookies[cookie])

    @r.post("/security/sessions/{session}/revoke")
    def revoke(session:str,data:Password,user=Depends(auth)):
        sec.password(user["id"],data.password)
        return sec.revoke(user["id"],session)

    @r.get("/participation")
    def participation(page:int=page_arg,user=Depends(auth)):
        return s.participation(user["id"],page)

    @r.get("/circles/{circle}/governance")
    def governance(circle:str,page:int=page_arg,user=Depends(auth)):
        return s.governance_page(user["id"],circle,page)

    @r.post("/circles/{circle}/proposals")
    def propose(circle:str,data:Proposal,user=Depends(auth)):
        return s.propose(user["id"],circle,data)

    @r.post("/circles/{circle}/proposals/{key}/vote")
    def vote(circle:str,key:str,data:Choice,user=Depends(auth)):
        return s.governance_vote(user["id"],circle,key,data.choice)

    @r.post("/circles/{circle}/proposals/{key}/finalize")
    def finalize(circle:str,key:str,data:Empty,user=Depends(auth)):
        return s.governance_vote(user["id"],circle,key)

    @r.post("/circles/{circle}/policy")
    def accept(circle:str,data:Consent,user=Depends(auth)):
        return s.policy_accept(user["id"],circle,data.version,data.accept_monthly)

    @r.post("/circles/{circle}/hardship")
    def adjust(circle:str,data:Adjustment,user=Depends(auth)):
        return s.hardship_request(user["id"],circle,data.period,data.amount,data.reason)

    @r.post("/circles/{circle}/hardship/{key}/review")
    def adjust_review(circle:str,key:str,data:Empty,user=Depends(sensitive)):
        return s.hardship_review(user["id"],circle,key)

    @r.get("/cases/{case}/external")
    def escalation(case:str,user=Depends(auth)):
        return s.escalation(user["id"],case)

    @r.post("/cases/{case}/external")
    def route(case:str,data:Escalation,user=Depends(auth)):
        return s.escalation(user["id"],case,data)

    @r.post("/cases/{case}/external/{record}")
    def escalation_step(case:str,record:str,data:EscalationStep,user=Depends(auth)):
        return s.escalation_step(user["id"],case,record,data.action,data.note)

    @r.get("/circles/{circle}/requests-page")
    def requests_page(circle:str,page:int=page_arg,user=Depends(auth)):
        with s.db.transaction() as c:
            rules=s._access(c,user["id"],circle)
            rows=c.execute("SELECT * FROM requests WHERE circle_id=? ORDER BY created_at DESC,rowid DESC LIMIT 30 OFFSET ?",(circle,(page-1)*30))
            return [s._request_view(c,user["id"],row,rules) for row in rows]

    @r.get("/circles/{circle}/ledger-page")
    def ledger(circle:str,page:int=page_arg,user=Depends(auth)):
        return s.ledger(user["id"],circle,50,(page-1)*50)

    @r.get("/circles/{circle}/payments")
    def payments(circle:str,page:int=page_arg,user=Depends(auth)):
        who=user["id"]
        with s.db.transaction() as c:
            steward=s._access(c,who,circle)["role"]=="steward"
            items=[dict(x) for x in c.execute("""SELECT id,kind,amount,state,created,request_id,digest,checkout,fee_cap,policy,
                (SELECT version FROM destinations WHERE id=i.dest) AS destination_version,(SELECT suffix FROM destinations WHERE id=i.dest) AS suffix,
                (SELECT count(*) FROM approvals WHERE intent=i.id) AS signatures FROM intents i WHERE circle_id=?
                AND NOT EXISTS(SELECT 1 FROM term_intents ti WHERE ti.intent=i.id) AND (owner=? OR (? AND kind='payout')) ORDER BY created DESC,rowid DESC LIMIT 25 OFFSET ?""",(circle,who,steward,(page-1)*25))]
            destinations=[dict(x) for x in c.execute("""SELECT d.id,d.owner,d.version,d.suffix,d.reviewer FROM destinations d WHERE d.circle_id=? AND
              (d.owner=? OR ?) AND d.version=(SELECT MAX(version) FROM destinations v WHERE v.circle_id=d.circle_id AND v.owner=d.owner) LIMIT 50""",(circle,who,steward))]
            corrections=[]
            if steward:
                import json
                for x in c.execute("""SELECT id,evidence,intent FROM findings WHERE circle_id=?
                       AND state!='resolved' AND kind='linked provider correction'
                       AND (NOT EXISTS(SELECT 1 FROM term_intents ti WHERE ti.intent=findings.intent)
                         OR EXISTS(SELECT 1 FROM term_intents ti JOIN participants p ON p.term=ti.term
                            WHERE ti.intent=findings.intent AND p.user_id=? AND p.departed IS NULL))
                       LIMIT 30""",(circle,who)):
                    ref,sig=json.loads(x["evidence"])
                    movement=c.execute("SELECT gross,fee FROM correction_details WHERE finding=?",(x["id"],)).fetchone()
                    if movement:
                        intent=c.execute("SELECT * FROM intents WHERE id=?",(x["intent"],)).fetchone()
                        corrections.append(dict(id=x["id"],intent=x["intent"],statement=ref,gross=movement[0],fee=movement[1],**recon.correction_terms(c,intent,sig)))
            fees=[dict(row) for row in c.execute("""SELECT b.external_id,b.report,b.binding,b.state,l.intent,l.amount
               FROM fee_lines l JOIN fee_batches b ON b.external_id=l.batch JOIN intents i ON i.id=l.intent
               WHERE i.circle_id=? AND b.state='pending' ORDER BY b.rowid LIMIT 200""",(circle,))] if steward else []
            return dict(fees=fees,mode=s.db.mode,items=items,destinations=destinations,corrections=corrections,outgoing=pay._open(c,circle) if pay.p else False)

    @r.post("/circles/{circle}/destinations")
    def destination(circle:str,data:Destination,user=Depends(sensitive)):
        return pay.destination(user["id"],circle,data.account_number,data.account_holder_name)

    @r.post("/circles/{circle}/destinations/{key}/details")
    def dest_detail(circle:str,key:str,data:Empty,user=Depends(sensitive)):
        return pay.destination_details(user["id"],circle,key)

    @r.post("/circles/{circle}/destinations/{key}/review")
    def dest_review(circle:str,key:str,data:Empty,user=Depends(sensitive)):
        return pay.review_destination(user["id"],circle,key)

    @r.post("/payments/{key}/sign")
    def sign(key:str,data:Signed,user=Depends(sensitive)):
        return pay.sign(user["id"],key,data.digest)

    @r.post("/provider/callback")
    async def callback(req:Request):
        try:
            pay.available()
            token=req.headers.get("x-callback-token","")
            pay.p.callback_auth(token)
            event=await req.json()
        except ValueError:
            raise DomainError("Invalid callback JSON.") from None
        return pay.ingest(token,event)

    @r.get("/operations")
    def operations(page:int=page_arg,user=Depends(sensitive)):
        return recon.dashboard(user["id"],page)

    @r.post("/operations/reconcile")
    def run(data:Empty,user=Depends(sensitive)):
        recon.operator(user["id"])
        return recon.run(full=True)

    @r.post("/operations/findings/{key}")
    def review(key:str,data:Review,user=Depends(sensitive)):
        return recon.review(user["id"],key,data.note,data.action)

    @r.post("/payments/corrections/{key}")
    def correct(key:str,data:Signed,user=Depends(sensitive)):
        try:
            return recon.correction(user["id"],key,data.digest)
        except Uncertain:
            raise DomainError("Provider evidence unavailable. No correction recorded.",503) from None

    @r.post("/operations/billing")
    def billing(data:FeeImport,user=Depends(sensitive)):
        return recon.import_fee(user["id"],data)

    @r.post("/circles/{circle}/billing/{key}")
    def fee(circle:str,key:str,data:Signed,user=Depends(sensitive)):
        return recon.sign_fee(user["id"],circle,key,data.digest)

    @r.post("/operations/control")
    def control(data:Control,user=Depends(sensitive)):
        return recon.control(user["id"],data.scope,data.action,data.note)

    app.include_router(r)
