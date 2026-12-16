"""Xendit test-only, single-business Payment Links and domestic Payouts v2.

The offline transport implements the same wire requests against synthetic state.
No HTTP redirects, credential forwarding, user-supplied hosts or live keys.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import socket
from datetime import datetime, timezone
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .domain import DomainError

ID = re.compile(r"[A-Za-z0-9_-]{1,160}\Z")


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def reference(intent):
    return intent["external_reference"] if "external_reference" in intent.keys() and intent["external_reference"] else intent["id"]


def instant(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z","+00:00"))
        if dt.utcoffset() is None:
            raise ValueError()
        return int(dt.timestamp())
    except (AttributeError,ValueError,TypeError,OverflowError) as exc:
        raise DomainError("Invalid provider timestamp.",409) from exc


def iso(value):
    return datetime.fromtimestamp(value,timezone.utc).isoformat().replace("+00:00","Z")


def json_number(text):
    number=Decimal(text)
    if number.is_finite() and abs(number)<=10**15 and number==number.to_integral_value():
        return int(number)
    return number


def whole(value):
    if type(value) is not int or not 0 <= value <= 10**15:
        raise DomainError("The provider amount requires review.",409)
    return value


class Uncertain(Exception):
    """Remote outcome or availability is unknown. Never retry a transfer blindly."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


# Integration gates are capabilities of an approved rail and account binding,
# never inferred from the shape of an invoice or a successful HTTP response.
MEMBER_CAPABILITIES = frozenset({
    "identity_binding", "collection", "member_balances", "commitment_reservation",
    "authorized_debit", "payout", "release", "statement", "fees", "returns", "credential_scope"
})


class Xendit:
    capabilities = frozenset({"collection","payout","statement","fees","returns"})
    mode = "xendit-test"

    def __init__(self,key,account,token,*,transport=None):
        if not isinstance(key,str) or not re.fullmatch(r"xnd_development_[A-Za-z0-9_-]{12,}",key):
            raise ValueError("An identifiable Xendit development secret key is required.")
        if not isinstance(account,str) or not ID.fullmatch(account) or not token or len(token)<16:
            raise ValueError("Set the expected test business and its callback verification token.")
        self.account,self._token = account,token
        self._auth = "Basic "+base64.b64encode((key+":").encode()).decode()
        self._wire = transport or self._http

    @classmethod
    def configured(cls):
        return cls(os.getenv("XENDIT_SECRET_KEY"),os.getenv("XENDIT_BUSINESS_ID"),os.getenv("XENDIT_CALLBACK_TOKEN"))

    def callback_auth(self,token):
        if not token or not token.isascii() or not hmac.compare_digest(token,self._token):
            raise DomainError("Callback authentication failed.",403)

    def _http(self,method,path,params,body,headers):
        url = "https://api.xendit.co"+path+("?" + urlencode(params) if params else "")
        request = Request(url,data=canonical(body).encode() if body is not None else None,method=method,
                          headers={"Authorization":self._auth,"Content-Type":"application/json","Accept":"application/json",**headers})
        try:
            with build_opener(NoRedirect()).open(request,timeout=10) as response:
                raw=response.read(2_000_001)
                if len(raw)>2_000_000:
                    raise Uncertain("Response too large")
                return json.loads(raw,parse_float=json_number)
        except (OSError,URLError,HTTPError,ValueError,socket.timeout) as exc:
            raise Uncertain("Provider request needs status verification") from None

    def send(self,i,destination):
        if i["kind"]=="collection":
            return self._wire("POST","/v2/invoices",{},dict(external_id=reference(i),amount=i["amount"],currency="IDR",
                description="Commonspring sandbox contribution",payment_methods=["BCA"],should_send_email=False),{})
        return self._wire("POST","/v2/payouts",{},dict(reference_id=reference(i),currency="IDR",amount=i["amount"],
            channel_code="ID_BCA",channel_properties=destination,description="Commonspring sandbox assistance"),
            {"Idempotency-key":reference(i)})

    def lookup(self,i):
        collection=i["kind"]=="collection"
        path="/v2/invoices" if collection else "/v2/payouts"
        if i["remote_id"]:
            if not ID.fullmatch(i["remote_id"]):
                raise DomainError("Invalid provider identifier.",409)
            return self._wire("GET",path+"/"+quote(i["remote_id"],safe=""),{},None,{})
        key="external_id" if collection else "reference_id"
        result=self._wire("GET",path,{key:reference(i),"limit":2},None,{})
        rows=result if collection else result["data"]
        if len(rows)>1 or (not collection and result.get("has_more")):
            raise DomainError("Duplicate provider reference.",409)
        return rows[0] if rows else None

    def statement(self,start,end,cursor=None,reference=None):
        params={"updated[gte]":iso(start),"updated[lte]":iso(end),"limit":100}
        if cursor:
            params["after_id"]=cursor
        if reference:
            params["reference_id"]=reference
        return self._wire("GET","/transactions",params,None,{})

    def transaction(self,key):
        if not isinstance(key,str) or not ID.fullmatch(key):
            raise DomainError("Invalid statement identifier.")
        return self._wire("GET","/transactions/"+key,{},None,{})

    def cash(self,end):
        return whole(self._wire("GET","/balance",{"account_type":"CASH","currency":"IDR","at_timestamp":iso(end)},None,{})["balance"])

    def validate(self,i,obj,destination):
        collection=i["kind"]=="collection"
        if not isinstance(obj,dict) or obj.get("user_id" if collection else "business_id")!=self.account:
            raise DomainError("Provider business mismatch.",409)
        if obj.get("external_id" if collection else "reference_id")!=reference(i) or obj.get("currency")!="IDR" or whole(obj.get("amount"))!=i["amount"]:
            raise DomainError("Provider reference, amount or currency mismatch.",409)
        if not isinstance(obj.get("id"),str) or not ID.fullmatch(obj["id"]) or (i["remote_id"] and obj["id"]!=i["remote_id"]):
            raise DomainError("Provider transaction identifier mismatch.",409)
        if not collection and (obj.get("channel_code")!="ID_BCA" or
            any(obj.get("channel_properties",{}).get(k)!=v for k,v in destination.items())):
            raise DomainError("Provider destination mismatch.",409)
        status=obj.get("status")
        pending=("PENDING",) if collection else ("ACCEPTED","REQUESTED","LOCKED","PENDING")
        success=("PAID","SETTLED") if collection else ("SUCCEEDED",)
        failed=("EXPIRED",) if collection else ("FAILED","CANCELLED","CANCELED")
        if status in success:
            if collection and whole(obj.get("paid_amount"))!=i["amount"]:
                raise DomainError("Paid amount mismatch.",409)
            return "settling",instant(obj["paid_at"] if collection else obj["updated"])
        if status in pending:
            return "pending",None
        if status in failed:
            return "failed",None
        if not collection and status=="REVERSED":
            return "return_pending",None
        raise DomainError("Unrecognized provider status.",409)
