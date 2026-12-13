"""Period-specific ownership, voluntary reservations and payment authorization.

All internal helpers receive the caller's locked connection. Only a confirmed
cash event posts ownership. A pledge and its later payment share one source.
"""
import json

from fastapi import APIRouter, Depends, Query

from . import terms
from .db import require_current
from .domain import DomainError, uid
from .provider import canonical, digest
from .schemas import Contribution, Empty, Model, Money, NonnegativeMoney, Signed


FINAL_DECISIONS = {"none", "approved", "vetoed", "rejected", "no_quorum", "unfunded", "expired"}
HELD = "('reserved','finalized','submitted','uncertain')"
PAGE_SIZE = 25


def _term(c, key):
    row = c.execute("SELECT * FROM terms WHERE id=?", (key,)).fetchone()
    if not row:
        raise DomainError("Agreement unavailable.", 404)
    return row


def _member(c, term, who):
    row = c.execute("""SELECT p.*,m.active,m.role FROM participants p JOIN terms t ON t.id=p.term
        JOIN memberships m ON m.circle_id=t.circle_id AND m.user_id=p.user_id
        WHERE p.term=? AND p.user_id=?""", (term, who)).fetchone()
    if not row:
        raise DomainError("Agreement unavailable.", 404)
    return row


def _need(c, key):
    row = c.execute("SELECT * FROM needs WHERE id=?", (key,)).fetchone()
    if not row:
        raise DomainError("Request unavailable.", 404)
    return row


def _order(c, key):
    row = c.execute("SELECT * FROM payment_orders WHERE id=?", (key,)).fetchone()
    if not row:
        raise DomainError("Payment unavailable.", 404)
    return row


def _repeat(c, who, reference, operation, subject, amount, now):
    require_current(c)
    row = c.execute("SELECT * FROM money_commands WHERE owner=? AND reference=?",
                    (who, reference)).fetchone()
    if row:
        if (row["operation"], row["subject"], row["amount"]) != (operation, subject, amount):
            raise DomainError("A different instruction used this reference.", 409)
        return json.loads(row["result"])
    if type(amount) is not int or not (0 <= amount <= 10**12) or (not amount and operation != "pledge"):
        raise DomainError("Enter a whole rupiah amount.")
    if c.execute("SELECT COUNT(*) FROM money_commands WHERE owner=? AND operation=? AND at>?",
                 (who, operation, now - 3600)).fetchone()[0] >= 60:
        raise DomainError("Too many new instructions. Please try later.", 429)


def _record(c, who, reference, operation, subject, amount, result, now):
    c.execute("INSERT INTO money_commands VALUES (?,?,?,?,?,?,?)",
              (who, reference, operation, subject, amount, canonical(result), now))
    return result


def _funds(c, t, owner):
    row = c.execute("SELECT balance,gifts_paid,withdrawn FROM ownership_totals WHERE term=? AND owner=?",
                    (t["id"], owner)).fetchone()
    balance, gifts, withdrawn = tuple(row) if row else (0, 0, 0)
    reserved = c.execute(f"""SELECT COALESCE(SUM(amount),0) FROM allocations
        WHERE term=? AND owner=? AND state IN {HELD}""", (t["id"], owner)).fetchone()[0]
    floor = 0 if owner else t["reserve"]
    return dict(balance=balance, reserved=reserved, gifts_paid=gifts, withdrawn=withdrawn,
                protected=min(floor, max(0, balance - reserved)),
                available=max(0, balance - reserved - floor), shortfall=max(0, reserved - balance))


def _solvent(c, term):
    # Negative balances reveal actual returns or unexpected fees, never socialized losses.
    return not c.execute(f"""SELECT 1 FROM ownership_totals b WHERE b.term=? AND b.balance <
        COALESCE((SELECT SUM(amount) FROM allocations a WHERE a.term=b.term AND a.owner=b.owner
        AND a.state IN {HELD}),0) LIMIT 1""", (term,)).fetchone()


def _entry(c, event, term, owner, kind, amount, source, now):
    if amount:
        c.execute("INSERT INTO ownership_entries VALUES (?,?,?,?,?,?,?)",
                  (event, term, owner, kind, amount, source, now))


def _split(c, t, owner, event, source, before, after, kind, now):
    pct = t["personal_pct"]
    personal = after * pct // 100 - before * pct // 100
    _entry(c, event, t["id"], owner, kind, personal, source, now)
    _entry(c, event, t["id"], "", kind, after - before - personal, source, now)


def _receipt(c, t, who, source, event, amount, fee, paid_at, now):
    c.execute("INSERT INTO term_receipts VALUES (?,?,?,?,?,?)",
              (source, t["id"], who, amount, paid_at, fee))
    _split(c, t, who, event, source, 0, max(0, amount - fee), "deposit", now)
    _entry(c, event, t["id"], "#fee", "unallocated_fee", min(0, amount - fee), source, now)
    terms.receipt_changed(c, t["id"], who, now)


def deposit(s, pay, who, term_id, amount, reference):
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "deposit", term_id, amount, now)
        if old:
            return old
        if not terms.eligible(c, term_id, who, now):
            raise DomainError("Deposit into an active agreement you have joined.", 403)
        t = _term(c, term_id)
        if s.db.mode == "simulation":
            key = uid()
            c.execute("""INSERT INTO source_contributions VALUES
                (?,?,?,strftime('%Y-%m',?,'unixepoch'),?,?,'simulation')""",
                (key, t["circle_id"], who, now, amount, amount))
            _receipt(c, t, who, key, key, amount, 0, now, now)
            result = dict(id=key, state="confirmed")
        else:
            pay.available()
            item = pay._create(c, "collection", t["circle_id"], who, amount, uid(),
                               None, None, t["version"], 0)
            c.execute("INSERT INTO term_intents VALUES(?,?,NULL)", (item["id"], term_id))
            result = dict(id=item["id"], state=item["state"])
        s._audit(c, t["circle_id"], who, "term.deposit", result["id"])
        return _record(c, who, reference, "deposit", term_id, amount, result, now)


def _reserve(c, t, need, owner, kind, amount, now):
    if not _solvent(c, t["id"]) or _funds(c, t, owner)["available"] < amount:
        raise DomainError("Insufficient available funds. Check reservations and cleared deposits.", 409)
    key = uid()
    c.execute("INSERT INTO allocations VALUES(?,?,?,?,?,?,?,'reserved',NULL)",
              (key, t["id"], need, owner, kind, amount, now))
    return key


def reserve_own(c, need_row, now):
    require_current(c)
    n = need_row
    if not n["own"]:
        return
    t = _term(c, n["term"])
    if not terms.eligible(c, n["term"], n["applicant"], now) or t["arrangement"] == "shared":
        raise DomainError("This agreement has no available personal source.", 403)
    _reserve(c, t, n["id"], n["applicant"], "own", n["own"], now)


def reserve_grant(c, need_row, now):
    require_current(c)
    n = need_row
    t = _term(c, n["term"])
    if not (0 < n["grant_amount"] <= t["grant_cap"] and t["arrangement"] != "personal"
            and now < n["deadline"] and terms.eligible(c, n["term"], n["applicant"], now)
            and _solvent(c, t["id"])):
        return False
    if c.execute("SELECT 1 FROM allocations WHERE need=? AND kind='grant' AND state='reserved'",
                 (n["id"],)).fetchone():
        return True
    if _funds(c, t, "")["available"] < n["grant_amount"]:
        return False
    _reserve(c, t, n["id"], "", "grant", n["grant_amount"], now)
    return True


def release(c, need_row, now, shared_only=False):
    require_current(c)
    key = need_row["id"]
    if c.execute("SELECT 1 FROM allocations WHERE need=? AND state IN ('finalized','submitted','uncertain','paid')",
                 (key,)).fetchone():
        raise DomainError("Use the payment cancellation process. Submitted funds remain protected.", 409)
    c.execute("""UPDATE allocations SET state='released' WHERE need=? AND state='reserved'
                 AND (?=0 OR kind='grant')""", (key, shared_only))


def parties(c, need_id):
    return {r[0] for r in c.execute("""SELECT owner FROM allocations WHERE need=? AND owner!=''
        UNION SELECT signer FROM order_signatures s JOIN payment_orders o ON o.id=s.transfer
        WHERE o.need=?""", (need_id, need_id))}


def _sources(c, key):
    return c.execute("""SELECT * FROM allocations WHERE need=? AND state!='released'
                        ORDER BY id""", (key,)).fetchall()


def _funded(n, rows):
    totals = dict(own=0, gifts=0, grant=0)
    for r in rows:
        totals["gifts" if r["kind"] == "gift" else r["kind"]] += r["amount"]
    total = sum(totals.values())
    # Keep space for the exact shared decision until refused or definitively unfunded.
    grant_space = 0 if n["decision"] in FINAL_DECISIONS - {"approved"} else n["grant_amount"]
    remaining = n["target"] - total - max(0, grant_space - totals["grant"])
    return dict(**totals, total=total, remaining=max(0, remaining))


def _ready(n, funds):
    return (n["verification"] == "verified" and n["decision"] in FINAL_DECISIONS
            and n["minimum"] <= funds["total"] <= n["target"] and funds["total"] > 0
            and funds["own"] == n["own"] and not n["held"]
            and funds["grant"] == (n["grant_amount"] if n["decision"] == "approved" else 0))


def breakdown(c, need_row, who):
    from .support import reviewing
    n = need_row
    rows = _sources(c, n["id"])
    funds = _funded(n, rows)
    mine = next((r for r in rows if r["owner"] == who and r["kind"] == "gift"), None)
    applicant = n["applicant"] == who
    pledge = (n["status"] == "open" and n["verification"] == "verified" and not applicant
              and not n["held"] and n["own"] < n["target"] and (mine or funds["remaining"])
              and _term(c, n["term"])["arrangement"] != "shared" and not reviewing(c, n["id"], who))
    return dict(**funds, my_pledge=mine["amount"] if mine else 0, my_state=mine["state"] if mine else None,
                can_pledge=bool(pledge), can_finalize=bool(applicant and n["status"] == "open" and _ready(n, funds)))


def pledge(s, who, need_id, amount, reference):
    from .support import reviewing
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "pledge", need_id, amount, now)
        if old:
            return old
        n = _need(c, need_id)
        t = _term(c, n["term"])
        if (t["arrangement"] == "shared" or n["own"] == n["target"] or n["applicant"] == who
                or not terms.eligible(c, n["term"], who, now) or reviewing(c, need_id, who)):
            raise DomainError("This request is unavailable for voluntary funding.", 403)
        if n["status"] != "open" or now >= n["deadline"]:
            raise DomainError("The funding window is closed.", 409)
        if amount and (n["held"] or n["verification"] != "verified"
                       or not terms.eligible(c, n["term"], n["applicant"], now)):
            raise DomainError("Verification and any review must finish first.", 409)
        # Replace the previous reservation only on success. A failed larger amount
        # rolls back both changes, including the apparent release.
        c.execute("""UPDATE allocations SET state='released' WHERE owner=? AND need=?
                     AND kind='gift' AND state='reserved'""", (who, need_id))
        if amount:
            if amount > _funded(n, _sources(c, need_id))["remaining"]:
                raise DomainError("That amount exceeds the remaining target. Choose a new amount.", 409)
            _reserve(c, t, need_id, who, "gift", amount, now)
        result = dict(state="reserved" if amount else "released", amount=amount,
                      available=_funds(c, t, who)["available"])
        return _record(c, who, reference, "pledge", need_id, amount, result, now)


def _stewards(s, c, t):
    # Circle authority alone does not grant access to a prior agreement.
    return s._stewards(c, t["circle_id"]) & {row[0] for row in c.execute(
        "SELECT user_id FROM participants WHERE term=? AND departed IS NULL", (t["id"],))}


def _destination(s, pay, c, t, who):
    if s.db.mode == "simulation":
        return dict(id=None, version=1, suffix=None, reviewed=True)
    d = pay._latest(c, t["circle_id"], who)
    if d:
        return dict(id=d["id"], version=d["version"], suffix=d["suffix"],
                    reviewed=d["reviewer"] in _stewards(s, c, t) - {who})


def _binding(s, t, key, who, need, amount, dest, rows):
    return digest([s.db.mode, s.db.account, key, t["id"], t["version"], who, need, amount,
                   "IDR", 0, dest["id"], dest["version"],
                   sorted((r["id"], r["kind"], r["owner"], r["amount"]) for r in rows)])


def _check_sources(c, t, n, rows, now):
    if not _ready(n, _funded(n, rows)) or n["deadline"] <= now:
        raise DomainError("Check the funding deadline, decision, review and accepted minimum.", 409)
    if not terms.eligible(c, t["id"], n["applicant"], now):
        raise DomainError("The applicant must remain eligible.", 409)
    for r in rows:
        if r["owner"] and not terms.eligible(c, t["id"], r["owner"], now):
            raise DomainError("A funding source is no longer eligible.", 409)
    if n["decision"] == "approved":
        if (t["veto"] and (not n["veto_until"] or n["veto_until"] > now)
                or c.execute("SELECT 1 FROM exercises WHERE need=? AND invalid_case IS NULL", (n["id"],)).fetchone()):
            raise DomainError("A veto or its exercise window blocks this grant.", 409)
        f = _funds(c, t, "")
        if f["balance"] < f["reserved"] + t["reserve"]:
            raise DomainError("The approved grant must preserve the shared reserve.", 409)


def _new_order(s, pay, c, t, who, need, rows, now, destination_version):
    if not _solvent(c, t["id"]):
        raise DomainError("A shortfall requires reconciliation.", 409)
    dest = _destination(s, pay, c, t, who)
    if not dest or not dest["reviewed"]:
        raise DomainError("A separate steward must review your current destination first.", 409)
    if destination_version is not None and destination_version != dest["version"]:
        raise DomainError("Your destination changed. Review the current destination before approval.", 409)
    if s.db.mode != "simulation" and pay.daily_fee_hold:
        raise DomainError("This provider requires a fee allowance outside the accepted agreement. Payout paused.", 409)
    amount = sum(r["amount"] for r in rows)
    key = uid()
    sig = _binding(s, t, key, who, need, amount, dest, rows)
    c.execute("INSERT INTO payment_orders VALUES(?,?,?,?,?,?,?,?,?,'finalized')",
              (key, t["id"], need, who, amount, dest["id"], dest["version"], sig, now))
    c.executemany("UPDATE allocations SET state='finalized',transfer=? WHERE id=? AND state='reserved'",
                  [(key, r["id"]) for r in rows])
    if need:
        c.execute("UPDATE needs SET status='finalized' WHERE id=?", (need,))
    result = dict(id=key, state="finalized", digest=sig, amount=amount)
    if s.db.mode != "simulation":
        pay.available()
        intent = pay._create(c, "payout", t["circle_id"], who, amount, key, None, dest["id"], t["version"], 0)
        c.execute("INSERT INTO term_intents VALUES(?,?,?)", (intent["id"], t["id"], key))
        result["intent"] = intent["id"]
    s._audit(c, t["circle_id"], who, "term.payment.finalized", key)
    s._notify(c, t["circle_id"], "A payment safety check awaits two independent approvals.",
              only=_stewards(s, c, t) - {who})
    return result


def finalize(s, pay, who, need_id, *, amount=None, destination_version=None):
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        n = _need(c, need_id)
        if n["applicant"] != who:
            raise DomainError("Only the applicant can finalize funding.", 403)
        prior = c.execute("SELECT id,state,digest,amount,destination_version FROM payment_orders WHERE need=? ORDER BY rowid DESC LIMIT 1",
                          (need_id,)).fetchone()
        if prior:
            if amount is not None and (amount, destination_version) != (prior["amount"], prior["destination_version"]):
                raise DomainError("Funding was already finalized under different terms.", 409)
            return dict(prior)
        if n["status"] != "open":
            raise DomainError("Only an open request can be finalized.", 409)
        t = _term(c, n["term"])
        rows = _sources(c, need_id)
        _check_sources(c, t, n, rows, now)
        if amount is not None and amount != sum(r["amount"] for r in rows):
            raise DomainError("Funding changed. Review the current amount before finalizing.", 409)
        return _new_order(s, pay, c, t, who, need_id, rows, now, destination_version)


def _exiting(t, member, now):
    return bool(member["departed"] is not None or t["state"] == "ended" or t["ends"] <= now)


def settle(s, pay, who, term_id, amount, reference, *, destination_version=None):
    from . import support
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "settle", term_id, amount, now)
        if old:
            if destination_version is not None and destination_version != _order(c, old["id"])["destination_version"]:
                raise DomainError("That settlement reference uses a different destination.", 409)
            return old
        member = _member(c, term_id, who)
        support.tick(c, now)
        t = _term(c, term_id)
        if not _exiting(t, member, now) or not t["personal_pct"]:
            raise DomainError("Exit settlement is for remaining personal funds after departure or term end.", 409)
        key = _reserve(c, t, None, who, "settlement", amount, now)
        row = c.execute("SELECT * FROM allocations WHERE id=?", (key,)).fetchone()
        result = _new_order(s, pay, c, t, who, None, [row], now, destination_version)
        return _record(c, who, reference, "settle", term_id, amount, result, now)


def _intent(c, key):
    return c.execute("SELECT i.* FROM term_intents x JOIN intents i ON x.intent=i.id WHERE x.transfer=?",
                     (key,)).fetchone()


def _signers(c, order):
    return {r[0] for r in c.execute("""SELECT a.signer FROM order_signatures a JOIN factors f
        ON f.user_id=a.signer AND f.active AND f.generation=a.generation
        WHERE a.transfer=? AND a.digest=?""", (order["id"], order["digest"]))}


def _validate(s, pay, c, o, now, dispatch=False):
    require_current(c)
    t = _term(c, o["term"])
    if (o["state"] != ("queued" if dispatch else "finalized") or not _solvent(c, t["id"])
            or c.execute("SELECT 1 FROM invalid_orders WHERE transfer=?", (o["id"],)).fetchone()):
        raise DomainError("This order is no longer available or needs reconciliation.", 409)
    dest = _destination(s, pay, c, t, o["owner"])
    rows = c.execute("SELECT * FROM allocations WHERE transfer=?", (o["id"],)).fetchall()
    if (not dest or not dest["reviewed"] or dest["id"] != o["dest"]
            or _binding(s, t, o["id"], o["owner"], o["need"], o["amount"], dest, rows) != o["digest"]
            or any(r["state"] != "finalized" for r in rows) or sum(r["amount"] for r in rows) != o["amount"]):
        raise DomainError("The destination or funding changed. New authorization is required.", 409)
    if o["need"]:
        n = _need(c, o["need"])
        if n["status"] != "finalized" or n["applicant"] != o["owner"]:
            raise DomainError("A current finalized request is required.", 409)
        _check_sources(c, t, n, rows, now)
    elif not _exiting(t, _member(c, t["id"], o["owner"]), now):
        raise DomainError("This is no longer an eligible settlement.", 409)
    eligible = _stewards(s, c, t) - {o["owner"]}
    signed = _signers(c, o)
    recorded = c.execute("SELECT COUNT(*) FROM order_signatures WHERE transfer=?", (o["id"],)).fetchone()[0]
    if (len(eligible) < 2 or not signed <= eligible or len(signed) != recorded
            or dispatch and len(signed) != 2):
        raise DomainError("Two current, independent approvals are required. Check for stale signatures.", 409)
    if s.db.mode != "simulation":
        i = _intent(c, o["id"])
        if (not i or i["state"] != ("queued" if dispatch else "draft") or i["sent"] is not None
                or (i["owner"], i["amount"], i["policy"], i["dest"], i["fee_cap"]) !=
                (o["owner"], o["amount"], t["version"], o["dest"], 0)):
            raise DomainError("Provider instructions need fresh approval.", 409)
    return eligible


def _transition(c, o, state, need_state=None):
    c.execute("UPDATE payment_orders SET state=? WHERE id=?", (state, o["id"]))
    allocation_state = "released" if state in ("failed", "cancelled") else state
    c.execute("UPDATE allocations SET state=? WHERE transfer=?", (allocation_state, o["id"]))
    if o["need"]:
        c.execute("UPDATE needs SET status=? WHERE id=?", (need_state or state, o["need"]))


def _complete(s, c, o, event, now):
    if o["state"] not in ("finalized", "submitted", "uncertain"):
        raise DomainError("This payment has already closed.", 409)
    recipients = {o["owner"]}
    for row in c.execute("SELECT * FROM allocations WHERE transfer=?", (o["id"],)):
        _entry(c, event, o["term"], row["owner"], row["kind"], -row["amount"], o["id"], now)
        if row["owner"]:
            recipients.add(row["owner"])
    _transition(c, o, "paid")
    t = _term(c, o["term"])
    s._notify(c, t["circle_id"], "A payment you participated in has settled.", only=recipients)
    s._audit(c, t["circle_id"], o["owner"], "term.payment.confirmed", o["id"])


def sign(s, pay, who, transfer_id, signature):
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        o = _order(c, transfer_id)
        t = _term(c, o["term"])
        if who not in _stewards(s, c, t) - {o["owner"]}:
            raise DomainError("An independent steward must authorize this payment.", 403)
        if signature != o["digest"]:
            raise DomainError("Review the current payment details.", 409)
        signed = _signers(c, o)
        if who in signed:
            return dict(state=o["state"], approvals=len(signed))
        _validate(s, pay, c, o, now)
        factor = c.execute("SELECT generation FROM factors WHERE user_id=? AND active", (who,)).fetchone()
        if not factor:
            raise DomainError("Enroll an authenticator before approving payments.", 403)
        c.execute("INSERT INTO order_signatures VALUES(?,?,?,?,?)", (o["id"], who, factor[0], signature, now))
        s._audit(c, t["circle_id"], who, "term.payment.approved", o["id"])
        if len(signed) == 1:
            if s.db.mode == "simulation":
                _complete(s, c, o, o["id"], now)
            else:
                c.execute("UPDATE payment_orders SET state='queued' WHERE id=?", (o["id"],))
                c.execute("UPDATE intents SET state='queued',due=? WHERE id=?", (now, _intent(c, o["id"])["id"]))
        return dict(state=_order(c, o["id"])["state"], approvals=len(signed) + 1)


def _cancel(c, o, need_state):
    i = _intent(c, o["id"])
    if o["state"] not in ("queued", "finalized") or (i and i["sent"] is not None):
        raise DomainError("A submitted payment cannot be cancelled. Its sources stay protected.", 409)
    if i:
        c.execute("UPDATE intents SET state='stale' WHERE id=?", (i["id"],))
    _transition(c, o, "cancelled", need_state)


def cancel(s, pay, who, transfer_id):
    with s.db.transaction(True) as c:
        require_current(c)
        o = _order(c, transfer_id)
        if who != o["owner"]:
            raise DomainError("Only the recipient may cancel finalized funding.", 403)
        if o["state"] != "cancelled":
            if o["need"] and _need(c, o["need"])["held"]:
                raise DomainError("Review must resolve the payment hold first.", 409)
            _cancel(c, o, "cancelled")
            s._audit(c, _term(c, o["term"])["circle_id"], who, "term.payment.cancelled", transfer_id)
        return dict(state="cancelled")


def tick(c, now):
    """Release only when no external delivery is possible."""
    require_current(c)
    for o in c.execute("""SELECT o.* FROM payment_orders o JOIN needs n ON n.id=o.need
        JOIN terms t ON t.id=o.term WHERE o.state IN ('finalized','queued')
        AND (n.deadline<=? OR t.ends<=? OR t.state='ended') LIMIT 100""", (now, now)).fetchall():
        _cancel(c, o, "expired")


def binding(c, intent):
    return c.execute("SELECT * FROM term_intents WHERE intent=?", (intent,)).fetchone()


def authorize_claim(pay, c, link, now):
    """Called under the worker's intent lock, immediately before its durable claim."""
    require_current(c)
    if link["transfer"]:
        o = _order(c, link["transfer"])
        if o["need"] and _need(c, o["need"])["held"]:
            return False
        _validate(pay.s, pay, c, o, now, dispatch=True)
    return True


def collection_open(c, link, owner, now):
    """Only an already transmitted invoice can settle after departure or expiry."""
    require_current(c)
    return terms.eligible(c, link["term"], owner, now)


def provider_state(c, link, state):
    if not link or not link["transfer"]:
        return
    require_current(c)
    o = _order(c, link["transfer"])
    if o["state"] in ("paid", "reversed", "failed", "cancelled"):
        return
    if state in ("failed", "uncertain"):
        _transition(c, o, state)
    elif state in ("pending", "settling", "return_pending"):
        _transition(c, o, "submitted")


def _return(c, o, event, amount, now):
    """Restore the remaining original sources in proportion, never exceeding each one."""
    rows = c.execute("""SELECT owner,kind,-SUM(amount) AS amount FROM ownership_entries
        WHERE source=? AND kind IN ('gift','grant','own','settlement')
        GROUP BY owner,kind HAVING SUM(amount)<0 ORDER BY owner""", (o["id"],)).fetchall()
    original = sum(r["amount"] for r in rows)
    if not 0 < amount <= original:
        raise DomainError("The return exceeds unreversed funding.", 409)
    portions = [divmod(amount * r["amount"], original) for r in rows]
    left = amount - sum(p[0] for p in portions)
    extras = set(sorted(range(len(rows)), key=lambda i: -portions[i][1])[:left])
    for i, r in enumerate(rows):
        _entry(c, event, o["term"], r["owner"], r["kind"], portions[i][0] + (i in extras), o["id"], now)
    if amount == original:
        _transition(c, o, "reversed")


def post_provider(pay, c, link, i, e):
    """Invoked once per unique, read-back verified statement, in the posting transaction."""
    require_current(c)
    now = pay.s.now()
    t = _term(c, link["term"])
    event, key, owner = e["id"], i["id"], i["owner"]
    if e["kind"] == "collection":
        _receipt(c, t, owner, key, event, e["gross"], e["fee"], i["paid_at"], now)
    elif e["kind"] == "refund":
        after, fee = c.execute("""SELECT s.remaining,r.fee FROM source_contributions s
            JOIN term_receipts r ON s.id=r.id WHERE s.id=?""", (key,)).fetchone()
        before = after - e["gross"]
        _split(c, t, owner, event, key, max(0, before - fee), max(0, after - fee), "refund", now)
        excess = min(0, after - fee) - min(0, before - fee) - e["fee"]
        _entry(c, event, t["id"], "#fee", "unallocated_fee", excess, key, now)
        terms.receipt_changed(c, t["id"], owner, now)
    else:
        o = _order(c, link["transfer"])
        if e["kind"] == "return":
            _return(c, o, event, e["gross"], now)
        else:
            _complete(pay.s, c, o, event, now)
        _entry(c, event, t["id"], "#fee", "unallocated_fee", -e["fee"], key, now)
    if not _solvent(c, t["id"]):
        pay.finding(c, i, "agreement shortfall", digest([t["id"], event]))


def view(s, pay, who, term_id, page=1):
    from . import support
    page_params = (PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)
    with support.current_view(s, allow_snapshot=True) as (c, now):
        member = _member(c, term_id, who)
        restored = c.execute("SELECT restored FROM environment").fetchone()[0] is not None
        t = _term(c, term_id)
        mine = _funds(c, t, who)
        active = member["active"] and member["departed"] is None
        shared = _funds(c, t, "") if active else dict(balance=0, available=0, reserved=0, protected=0)
        steward = who in _stewards(s, c, t)
        payments = []
        for row in c.execute("""SELECT o.*,u.name,d.suffix FROM payment_orders o JOIN users u ON u.id=o.owner
            LEFT JOIN destinations d ON d.id=o.dest WHERE o.term=? AND (o.owner=? OR ?)
            ORDER BY o.state IN ('finalized','queued') DESC,o.created DESC,o.rowid DESC LIMIT ? OFFSET ?""",
            (term_id, who, steward, *page_params)):
            signed = _signers(c, row)
            applicant = row["owner"] == who
            intent = _intent(c, row["id"])
            stale = bool(c.execute("SELECT 1 FROM invalid_orders WHERE transfer=?", (row["id"],)).fetchone()
                         or (intent and intent["state"] == "stale"))
            state = "stale" if stale and row["state"] in ("queued", "finalized") else row["state"]
            sources = dict(c.execute("""SELECT kind,SUM(amount) FROM allocations WHERE transfer=?
                                        GROUP BY kind""", (row["id"],)))
            held = bool(row["need"] and _need(c,row["need"])["held"])
            payments.append(dict(id=row["id"], need=row["need"], amount=row["amount"], state=state,
                sources=sources, held=held,
                beneficiary=row["name"], suffix=row["suffix"], destination_version=row["destination_version"],
                settlement=row["need"] is None, fee_cap=0, digest=row["digest"], signatures=len(signed),
                signed=who in signed, can_cancel=not restored and not held and applicant and row["state"] in ("finalized", "queued"),
                can_sign=bool(not restored and not held and steward and not applicant and who not in signed and state == "finalized")))
        history = [dict(r) for r in c.execute("""SELECT kind,amount,state,created AS at,need FROM allocations
            WHERE term=? AND owner=? ORDER BY created DESC,rowid DESC LIMIT ? OFFSET ?""",
            (term_id, who, *page_params))]
        if s.db.mode == "simulation":
            receipts = [dict(r) for r in c.execute("""SELECT amount,fee,paid_at AS at,'confirmed' AS state,NULL AS checkout
                FROM term_receipts WHERE term=? AND owner=? ORDER BY paid_at DESC,rowid DESC LIMIT ? OFFSET ?""",
                (term_id, who, *page_params))]
        else:
            receipts = [dict(r) for r in c.execute("""SELECT i.amount,i.state,COALESCE(r.paid_at,i.created) AS at,r.fee,
                CASE WHEN i.state='pending' AND ?=0 THEN i.checkout END AS checkout FROM intents i
                JOIN term_intents x ON x.intent=i.id LEFT JOIN term_receipts r ON r.id=i.id
                WHERE i.owner=? AND x.term=? AND i.kind='collection'
                ORDER BY i.created DESC,i.rowid DESC LIMIT ? OFFSET ?""", (restored, who, term_id, *page_params))]
        for r in receipts:
            if r["fee"] is not None:
                net = max(0, r["amount"] - r["fee"])
                r["personal"] = net * t["personal_pct"] // 100
                r["shared"] = net - r["personal"]
        pending = c.execute("""SELECT COALESCE(SUM(i.amount),0) FROM intents i JOIN term_intents x ON x.intent=i.id
            WHERE i.owner=? AND x.term=? AND i.kind='collection' AND i.state IN ('queued','pending','uncertain','settling')""",
            (who, term_id)).fetchone()[0]
        dest = _destination(s, pay, c, t, who)
        mine["protected"] = shared["protected"]
        if restored:
            mine["available"] = shared["available"] = 0
        return dict(**mine, pending=pending, receipts=receipts[:PAGE_SIZE], shared_total=shared["balance"],
            shared_available=shared["available"], shared_reserved=shared["reserved"],
            shared_protected=shared["protected"], mode=s.db.mode, payments=payments[:PAGE_SIZE],
            history=history[:PAGE_SIZE], page=page, more=max(map(len, (payments, history, receipts))) > PAGE_SIZE,
            blocked=restored or not _solvent(c, term_id), can_settle=bool(mine["available"] and _exiting(t, member, s.now())),
            destination=dest, restored=restored, payout_supported=s.db.mode == "simulation" or not pay.daily_fee_hold)


class Pledge(Contribution):
    amount: NonnegativeMoney


class Finalization(Model):
    amount: Money
    destination_version: Money


class Settlement(Contribution):
    destination_version: Money


def add_routes(app, s, pay, auth, sensitive):
    router = APIRouter(prefix="/api")

    @router.get("/terms/{term}/money")
    def balances(term: str, page: int = Query(1, ge=1, le=100000), user=Depends(auth)):
        return view(s, pay, user["id"], term, page)

    @router.post("/terms/{term}/deposit")
    def topup(term: str, data: Contribution, user=Depends(auth)):
        return deposit(s, pay, user["id"], term, data.amount, data.reference)

    @router.post("/terms/{term}/settle")
    def settlement(term: str, data: Settlement, user=Depends(sensitive)):
        return settle(s, pay, user["id"], term, data.amount, data.reference,
                      destination_version=data.destination_version)

    @router.post("/needs/{key}/pledge")
    def voluntary(key: str, data: Pledge, user=Depends(sensitive)):
        return pledge(s, user["id"], key, data.amount, data.reference)

    @router.post("/needs/{key}/finalize-payment")
    def finalize_payment(key: str, data: Finalization, user=Depends(sensitive)):
        return finalize(s, pay, user["id"], key, amount=data.amount,
                        destination_version=data.destination_version)

    @router.post("/transfers/{key}/sign")
    def approval(key: str, data: Signed, user=Depends(sensitive)):
        return sign(s, pay, user["id"], key, data.digest)

    @router.post("/transfers/{key}/cancel")
    def cancellation(key: str, data: Empty, user=Depends(sensitive)):
        return cancel(s, pay, user["id"], key)

    app.include_router(router)
