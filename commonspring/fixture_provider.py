"""Deterministic, disconnected provider. It cannot open a network connection."""
from copy import deepcopy
from threading import RLock
from .provider import Xendit, Uncertain, iso, instant


class Fixture(Xendit):
    mode="fixture"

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
        self.lock=RLock()
        self._wire=self.exchange

    def exchange(self,method,path,params,body,headers):
        with self.lock:
            self.calls+=1
            if path=="/balance":
                cash=sum((r["amount"] if r["cashflow"]=="MONEY_IN" else -r["amount"])-r["fee"]["xendit_fee"]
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
