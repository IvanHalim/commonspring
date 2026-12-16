"""Deterministic, disconnected provider. It cannot open a network connection."""
from copy import deepcopy
from threading import RLock
from .domain import DomainError
from .provider import MEMBER_CAPABILITIES, Xendit, Uncertain, iso, instant, whole


class Fixture(Xendit):
    mode="fixture"
    capabilities=MEMBER_CAPABILITIES
    payout_fee_cap=0

    def __init__(self,clock):
        self.clock=clock
        self.account="offline-fixture"
        self._token="synthetic-fixture-callback"
        self.objects={}
        self.rows={}
        self.calls=0
        self.sends=0
        self.lose_response=False
        self.cash_delta=0
        self.member_collections={}
        self.claims={}
        self.fail_owner=None
        self.lose_source_reply=None
        self.lose_release_reply=None
        self.source_attempts=0
        self.member_delta={}
        self.lock=RLock()
        self._wire=self.exchange

    def register_title(self, ref, owner):
        with self.lock:
            if self.member_collections.setdefault(ref, owner) != owner:
                raise DomainError("Member attribution changed.", 409)

    def secure_source(self, expected):
        with self.lock:
            self.source_attempts += 1
            if expected["id"] in self.claims:
                raise DomainError("This source instruction was already attempted.", 409)
            owner = expected["owner"]
            held = sum(r["amount"] for r in self.claims.values() if r["owner"] == owner
                       and r["state"] in ("secured","captured") and not self._settled(r["parent"]))
            free = self.member_totals(self.clock()).get(owner,0) - held
            state = "failed" if owner == self.fail_owner or expected["amount"] > free else "secured"
            self.claims[expected["id"]] = dict(expected,state=state)
            if owner == self.lose_source_reply:
                self.lose_source_reply = None
                raise Uncertain("Synthetic lost source acknowledgement")

    def _settled(self, ref):
        return any(r["reference_id"] == ref and r["type"] == "DISBURSEMENT"
                   and r["status"] == "SUCCESS" and r["settlement_status"] == "SETTLED"
                   for r in self.rows.values())

    def lookup_source(self, key):
        with self.lock:
            row = self.claims.get(key)
            if row:
                obj = self.objects.get(row["parent"],{})
                if obj.get("status") in ("FAILED","CANCELLED","CANCELED") and row["state"] == "secured":
                    if self._settled(row["parent"]):
                        raise DomainError("Statement contradicts failure.",409)
                    row["state"] = "released"
            return deepcopy(row)

    def release_source(self, expected):
        with self.lock:
            row = self.claims[expected["id"]]
            if row["parent"] in self.objects or row["state"] != "secured":
                raise DomainError("A submitted payout cannot release a source.",409)
            row["state"] = "released"
            if row["owner"] == self.lose_release_reply:
                self.lose_release_reply = None
                raise Uncertain("Synthetic lost release acknowledgement")

    def fund_sponsor(self, amount, ref="fixture-sponsor"):
        """Inject explicit synthetic cash. Reconciliation must verify this posting."""
        if not whole(amount):
            raise DomainError("Sponsor funding must be positive.")
        with self.lock:
            if ref in self.rows:
                raise DomainError("Duplicate sponsor credit.",409)
            self.rows[ref]=dict(id=ref,reference_id=ref,business_id=self.account,currency="IDR",
                type="SPONSOR_CREDIT",amount=amount,cashflow="MONEY_IN",status="SUCCESS",
                settlement_status="SETTLED",fee={"xendit_fee":0,"value_added_tax":0},
                created=iso(self.clock()),updated=iso(self.clock()))

    def member_totals(self, end):
        """Replay the synthetic custodian's own statements, independent of app projections."""
        with self.lock:
            balances = dict(self.member_delta)
            collected, sources = {}, {}
            for r in self.rows.values():
                if r["status"] != "SUCCESS" or r["settlement_status"] != "SETTLED" or instant(r["updated"]) > end:
                    continue
                ref = r["reference_id"]
                owner = self.member_collections.get(ref)
                amount = whole(r["amount"])
                if owner:
                    if r["type"] == "PAYMENT":
                        net = max(0, amount - whole(r["fee"]["xendit_fee"]) - whole(r["fee"]["value_added_tax"]))
                        collected[ref] = net
                        balances[owner] = balances.get(owner,0)+net
                    elif r["type"] == "REFUND":
                        debit = min(collected[ref], amount)
                        collected[ref] -= debit
                        balances[owner] -= debit
                elif r["type"] == "DISBURSEMENT":
                    sources[ref] = {(a["owner"], a["kind"]): a["amount"] for a in self.claims.values()
                                    if a["parent"] == ref and a["state"] == "captured"}
                    for (who,kind), debit in sources[ref].items():
                        balances[who] = balances.get(who,0)-debit
                elif r["type"] == "REFUND" and sources.get(ref):
                    outstanding = sources[ref]
                    total = sum(outstanding.values())
                    if amount > total:
                        raise DomainError("Synthetic return exceeds the original payout.",409)
                    shares = {k:divmod(amount*v,total) for k,v in outstanding.items()}
                    extra = amount - sum(q for q,_ in shares.values())
                    for index, k in enumerate(sorted(shares, key=lambda k:(-shares[k][1],k))):
                        delta = shares[k][0] + (index < extra)
                        balances[k[0]] += delta
                        outstanding[k] -= delta
            return {who:total for who,total in balances.items() if total}

    def exchange(self,method,path,params,body,headers):
        with self.lock:
            self.calls+=1
            if path=="/balance":
                cash=sum((r["amount"] if r["cashflow"]=="MONEY_IN" else -r["amount"])-r["fee"]["xendit_fee"]-r["fee"].get("value_added_tax",0)
                    for r in self.rows.values() if r["status"]=="SUCCESS" and r["settlement_status"]=="SETTLED"
                    and instant(r["updated"])<=instant(params["at_timestamp"]))
                return {"balance":cash+self.cash_delta}
            if path.startswith("/transactions/"):
                return deepcopy(self.rows[path.split("/")[-1]])
            if path=="/transactions":
                rows=sorted((r for r in self.rows.values() if params["updated[gte]"]<=r["updated"]<=params["updated[lte]"]
                      and (not params.get("reference_id") or r["reference_id"]==params["reference_id"])),key=lambda r:r["id"])
                rows=[r for r in rows if r["id"]>params.get("after_id","")]
                return deepcopy({"data":rows[:100],"has_more":len(rows)>100})
            collection=path.startswith("/v2/invoices")
            field="external_id" if collection else "reference_id"
            if method=="POST":
                ref=body[field]
                if ref not in self.objects:
                    self.sends+=1
                    obj=dict(body,id="fx-"+ref,updated=iso(self.clock()),status="PENDING" if collection else "ACCEPTED")
                    obj["user_id" if collection else "business_id"]=self.account
                    self.objects[ref]=obj
                if self.lose_response:
                    self.lose_response=False
                    raise Uncertain("Synthetic lost acknowledgement")
                return deepcopy(self.objects[ref])
            if path.count("/")==3:
                return deepcopy(next(obj for obj in self.objects.values() if obj["id"]==path.split("/")[-1]))
            rows=[deepcopy(o) for o in self.objects.values() if o.get(field)==params.get(field)]
            return rows if collection else {"data":rows,"has_more":False}

    def settle(self,ref,fee=0,*,settled=True):
        o=self.objects[ref]
        for row in self.claims.values():
            if row["parent"] == ref:
                if row["state"] not in ("secured","captured"):
                    raise DomainError("Partial source manifest.",409)
                if settled:
                    row["state"] = "captured"
        collection="external_id" in o
        o.update(status="PAID" if collection else "SUCCEEDED",updated=iso(self.clock()))
        if collection:
            o.update(paid_at=iso(self.clock()),paid_amount=o["amount"])
        return self.posting(ref,"PAYMENT" if collection else "DISBURSEMENT",o["amount"],fee,settled=settled)

    def posting(self,ref,kind,amount,fee=0,*,settled=True,suffix="primary"):
        o=self.objects[ref]
        key="txn-"+ref+"-"+suffix
        self.rows[key]=dict(id=key,reference_id=ref,product_id=o["id"],business_id=self.account,currency="IDR",
            type=kind,amount=amount,cashflow="MONEY_IN" if kind in ("PAYMENT","RETURN") else "MONEY_OUT",
            fee={"xendit_fee":fee,"value_added_tax":0},account_identifier=o.get("channel_properties",{}).get("account_number"),
            status="SUCCESS",settlement_status="SETTLED" if settled else "PENDING",created=iso(self.clock()),updated=iso(self.clock()))
        return key
