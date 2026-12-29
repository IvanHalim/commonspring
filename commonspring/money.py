"""Period-specific ownership, voluntary reservations and payment authorization.

All internal helpers receive the caller's locked connection. Only a confirmed
cash event posts ownership. A pledge and its later payment share one source.
"""
import json

from typing import Literal

from fastapi import APIRouter, Depends, Query

from . import batches, independent, limits, terms
from .db import require_current
from .domain import DomainError, uid
from .provider import canonical, digest
from .schemas import Contribution, Empty, Model, Money, NonnegativeMoney, Signed


FINAL_DECISIONS = {"none", "approved", "rejected", "expired_no_quorum", "unfunded", "expired"}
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
    row = c.execute("""SELECT balance,gifts_paid,withdrawn,committed
                       FROM ownership_totals WHERE term=? AND owner=?""", (t["id"], owner)).fetchone()
    total, gifts, withdrawn, committed = tuple(row) if row else (0, 0, 0, 0)
    reserved, locked, flight = c.execute(f"""SELECT
        COALESCE(SUM(CASE WHEN kind!='grant' THEN amount END),0),
        COALESCE(SUM(CASE WHEN kind='grant' THEN amount END),0),
        COALESCE(SUM(CASE WHEN state IN ('uncertain','submitted') THEN amount END),0)
        FROM allocations WHERE term=? AND owner=? AND state IN {HELD}""", (t["id"], owner)).fetchone()
    balance = total - committed
    return dict(total=total, balance=balance, reserved=reserved, gifts_paid=gifts, withdrawn=withdrawn,
                available=max(0, balance - reserved), committed=committed,
                committed_reserved=locked, committed_available=max(0, committed - locked),
                in_flight=flight, shortfall=max(0, reserved - balance) + max(0, locked - committed))


def _pool(c, t):
    if t["policy_version"] < 5:
        return dict(_funds(c, t, ""), protected=0)
    total = c.execute("SELECT COALESCE(SUM(committed),0) FROM ownership_totals WHERE term=?",
                      (t["id"],)).fetchone()[0]
    held = c.execute(f"""SELECT COALESCE(SUM(amount),0) FROM allocations WHERE term=?
                         AND kind='grant' AND state IN {HELD}""", (t["id"],)).fetchone()[0]
    usable = total-held
    if t["policy_version"] == 6:
        # Preserve the title and all prior holds. Do not promise the unused
        # portion of a paused, restricted or departing owner's commitment.
        for owner, in c.execute("""SELECT p.user_id FROM participants p WHERE p.term=?
                AND (p.departed IS NOT NULL OR p.exited IS NOT NULL OR EXISTS(
                  SELECT 1 FROM relief_requests r WHERE r.term=p.term AND r.user_id=p.user_id
                  AND r.kind='funding' AND r.started IS NOT NULL AND r.resumed IS NULL) OR EXISTS(
                  SELECT 1 FROM missed_episodes m WHERE m.term=p.term AND m.user_id=p.user_id
                  AND m.restricted IS NOT NULL AND m.resumed IS NULL))""", (t["id"],)):
            usable -= _funds(c, t, owner)["committed_available"]
    return dict(balance=total, reserved=held, protected=min(t["reserve"], max(0,usable)),
                available=max(0,usable-t["reserve"]))


def _solvent(c, term):
    # A refund may uncover a real shortfall, never conceal it with somebody else's money.
    return not c.execute(f"""SELECT 1 FROM ownership_totals b WHERE b.term=? AND (
        b.balance-b.committed < COALESCE((SELECT SUM(amount) FROM allocations a
        WHERE a.term=b.term AND a.owner=b.owner AND a.kind!='grant' AND a.state IN {HELD}),0)
        OR b.committed < COALESCE((SELECT SUM(amount) FROM allocations a
        WHERE a.term=b.term AND a.owner=b.owner AND a.kind='grant' AND a.state IN {HELD}),0))
        LIMIT 1""", (term,)).fetchone()


def _entry(c, event, term, owner, kind, amount, source, now, locked=0):
    if amount or locked:
        c.execute("INSERT INTO ownership_entries VALUES (?,?,?,?,?,?,?,?)",
                  (event, term, owner, kind, amount, source, now, locked))


def _current(t):
    if t["policy_version"] not in (5, 6):
        raise DomainError("Archived agreements cannot accept new instructions.", 409)


def _paused(c, t):
    return bool(c.execute("""SELECT 1 FROM pauses WHERE scope IN ('account',?)
        UNION ALL SELECT 1 FROM findings WHERE (circle_id IS NULL OR circle_id=?)
        AND severity='material' AND state!='resolved' LIMIT 1""", (t["circle_id"],t["circle_id"])).fetchone())


def _split(c, t, owner, event, source, before, after, kind, now):
    pct = 100 if c.execute("SELECT 1 FROM topups WHERE id=?", (source,)).fetchone() else t["personal_pct"]
    personal = after * pct // 100 - before * pct // 100
    delta = after - before
    locked = delta - personal
    if t["policy_version"] < 5:  # archived receipt correction only
        _entry(c, event, t["id"], owner, kind, personal, source, now)
        _entry(c, event, t["id"], "", kind, locked, source, now)
        return
    if _released(c, t, owner, now):
        locked = 0
    _entry(c, event, t["id"], owner, kind, delta, source, now, locked)


def _receipt(c, t, who, source, event, amount, fee, paid_at, now):
    c.execute("INSERT INTO term_receipts VALUES (?,?,?,?,?,?)",
              (source, t["id"], who, amount, paid_at, fee))
    _split(c, t, who, event, source, 0, max(0, amount - fee), "deposit", now)
    _entry(c, event, t["id"], "#fee", "unallocated_fee", min(0, amount - fee), source, now)


def _released(c, t, who, now):
    return (t["state"] == "ended" or now >= t["ends"]
            or _member(c, t["id"], who)["exited"] is not None)


def close(c, term_id, now, owner=None):
    """Unlock only unused titles. Repeated closes release only newly cleared holds."""
    from .recovery import reconstructed
    if not reconstructed(c):
        require_current(c)
    t = _term(c, term_id)
    _current(t)
    rows = c.execute("""SELECT owner FROM ownership_totals WHERE term=? AND committed>0
                        AND (? IS NULL OR owner=?)""", (term_id, owner, owner)).fetchall()
    for row in rows:
        who = row["owner"]
        if _released(c, t, who, now):
            free = _funds(c, t, who)["committed_available"]
            if free:
                _entry(c, uid(), term_id, who, "release", 0, term_id, now, -free)
                terms._notice(c, t["circle_id"], [who],
                              "Unused commitments were released. Check your personal balance.", now, term_id)


def _release_cleared(c, key, now):
    n = _need(c, key)
    t = _term(c, n["term"])
    if t["policy_version"] in (5, 6):
        for r in c.execute("""SELECT DISTINCT owner FROM allocations WHERE need=? AND kind='grant'
                              AND state='released'""", (key,)):
            if _released(c, t, r[0], now):
                close(c, t["id"], now, r[0])


def deposit(s, pay, who, term_id, amount, reference, *, top_up=False):
    operation = "top-up" if top_up else "deposit"
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, operation, term_id, amount, now)
        if old:
            return old
        t = _term(c, term_id)
        _current(t)
        if t["policy_version"] == 6:
            from . import participation
            terms.tick(c, now)
            t = _term(c, term_id)
        if not (terms.eligible(c, term_id, who, now) or (not top_up and t["policy_version"] == 6
                and participation.can_deposit(c, t, who, now, amount))):
            raise DomainError("Deposit into an active agreement you have joined.", 403)
        limits.check_incoming(c, amount)
        if not top_up and t["personal_pct"] < 100:
            limits.check_commit(c, who, amount - amount * t["personal_pct"] // 100)
        if s.db.mode == "simulation":
            key = uid()
            if top_up:
                c.execute("INSERT INTO topups VALUES (?)", (key,))
            c.execute("""INSERT INTO source_contributions VALUES
                (?,?,?,strftime('%Y-%m',?,'unixepoch'),?,?,'simulation')""",
                (key, t["circle_id"], who, now, amount, amount))
            _receipt(c, t, who, key, key, amount, 0, now, now)
            result = dict(id=key, state="confirmed")
        else:
            pay.require_member_accounts()
            item = pay._create(c, "collection", t["circle_id"], who, amount, uid(),
                               None, None, t["version"], 0)
            c.execute("INSERT INTO term_intents VALUES(?,?,NULL)", (item["id"], term_id))
            if top_up:
                c.execute("INSERT INTO topups VALUES (?)", (item["id"],))
            result = dict(id=item["id"], state=item["state"])
        s._audit(c, t["circle_id"], who, "term."+operation, result["id"])
        return _record(c, who, reference, operation, term_id, amount, result, now)


def _wallet(c, who, preferred):
    # Only free titles owned by this user. Historical communal gifts never qualify.
    return c.execute(f"""SELECT t.*, b.balance-b.committed-COALESCE((
        SELECT SUM(a.amount) FROM allocations a WHERE a.term=t.id AND a.owner=b.owner
        AND a.kind!='grant' AND a.state IN {HELD}),0) AS spendable FROM ownership_totals b
        JOIN terms t ON t.id=b.term WHERE b.owner=? AND b.balance>b.committed
        AND t.policy_version IN (5,6) ORDER BY t.id=? DESC,t.ends,t.id""", (who, preferred)).fetchall()


def commit(s, pay, who, term_id, amount, reference):
    """Move a specified amount from the owner's free wallet to a named agreement."""
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "commit", term_id, amount, now)
        if old:
            return old
        t = _term(c, term_id)
        _current(t)
        if t["policy_version"] == 6:
            terms.tick(c, now)
        if not terms.eligible(c, term_id, who, now) or t["arrangement"] == "personal":
            raise DomainError("Choose your active shared or hybrid agreement.", 403)
        if s.db.mode != "simulation":
            pay.require_member_accounts()
        if _paused(c,t) or not _solvent(c, term_id):
            raise DomainError("Commitments are paused for this agreement.", 409)
        limits.check_commit(c, who, amount)
        remaining, key = amount, uid()
        for source in _wallet(c, who, term_id):
            if not _solvent(c, source["id"]) or _paused(c, source):
                continue
            take = min(remaining, source["spendable"])
            if take <= 0:
                continue
            if source["id"] != term_id:
                event = uid()
                _entry(c, event, source["id"], who, "move", -take, key, now)
                _entry(c, event, term_id, who, "move", take, key, now)
            remaining -= take
            if remaining == 0:
                break
        if remaining:
            raise DomainError("Insufficient available personal funds. Pending or held money cannot be committed.", 409)
        _entry(c, key, term_id, who, "commit", 0, key, now, amount)
        s._audit(c, t["circle_id"], who, "term.committed", key)
        result = dict(id=key, state="committed", amount=amount)
        return _record(c, who, reference, "commit", term_id, amount, result, now)


def _reserve(c, t, need, owner, kind, amount, now):
    bucket = "committed_available" if kind == "grant" else "available"
    _current(t)
    if (_paused(c,t) or sponsor(c)["available"] < 0 or not _solvent(c, t["id"])
            or _funds(c, t, owner)[bucket] < amount):
        raise DomainError("Insufficient available funds or payments paused. Check cleared deposits and holds.", 409)
    if kind != "settlement" or t["policy_version"] != 6:
        limits.check_outgoing(c, amount)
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
    from .support import can_apply
    if not can_apply(c, t, n["applicant"], now, n["urgent"], n["grant_amount"]):
        raise DomainError("This agreement has no available personal source.", 403)
    _reserve(c, t, n["id"], n["applicant"], "own", n["own"], now)


def equal_shares(amount, roster):
    """Earlier immutable user IDs get one extra rupiah until the remainder is gone."""
    quotient, remainder = divmod(amount, len(roster))
    return {who: quotient + (index < remainder) for index, who in enumerate(sorted(roster))}


def reserve_grant(c, need_row, now):
    """Freeze and allocate at independent verification, before any ballot."""
    require_current(c)
    n = need_row
    t = _term(c, n["term"])
    _current(t)
    if t["policy_version"] == 6:
        from . import fair, support
        if not (n["status"] == "open" and n["decision"] == "pending" and now < n["deadline"]
                and 0 < n["grant_amount"] <= t["grant_cap"] and t["arrangement"] != "personal"
                and support.can_apply(c, t, n["applicant"], now, n["urgent"], n["grant_amount"])):
            raise DomainError("The funding roster or grant is unavailable.", 409)
        fair.reserve(c, t, n, now)
        return True
    if not (0 < n["grant_amount"] <= t["grant_cap"] and t["arrangement"] != "personal"
            and now < n["deadline"] and terms.eligible(c, n["term"], n["applicant"], now)
            and _solvent(c, t["id"])):
        raise DomainError("The funding roster or grant is unavailable.", 409)
    if c.execute("SELECT 1 FROM assessments WHERE need=?", (n["id"],)).fetchone():
        return True
    roster = [r[0] for r in c.execute("SELECT user_id FROM participants WHERE term=?", (t["id"],))
              if terms.eligible(c, t["id"], r[0], now)]
    remaining = _pool(c, t)["available"]
    shares = equal_shares(n["grant_amount"], roster)
    for ordinal, (who, baseline) in enumerate(shares.items()):
        amount = min(baseline, _funds(c, t, who)["committed_available"], remaining)
        limits.check_assessment(c, who, baseline)
        c.execute("INSERT INTO assessments VALUES(?,?,?,?,?)", (n["id"], who, ordinal, baseline, amount))
        if amount:
            _reserve(c, t, n["id"], who, "grant", amount, now)
            remaining -= amount
    return True


def exempt(c, n, who, now):
    require_current(c)
    if (who == n["applicant"] or not n["opt_out_until"] or now >= n["opt_out_until"]
            or n["decision"] not in ("voting","provisional") or n["status"] != "open"
            or not terms.eligible(c, n["term"], who, now)):
        raise DomainError("This assessment cannot be exempted.", 409)
    if not c.execute("""UPDATE allocations SET state='released' WHERE need=?
            AND owner=? AND kind='grant' AND state='reserved'""", (n["id"], who)).rowcount:
        raise DomainError("An outstanding positive assessment is required.", 409)


def release(c, need_row, now, shared_only=False):
    require_current(c)
    key = need_row["id"]
    if c.execute("SELECT 1 FROM allocations WHERE need=? AND state IN ('finalized','submitted','uncertain','paid')",
                 (key,)).fetchone():
        raise DomainError("Use the payment cancellation process. Submitted funds remain protected.", 409)
    c.execute("""UPDATE allocations SET state='released' WHERE need=? AND state='reserved'
                 AND (?=0 OR kind='grant')""", (key, shared_only))
    terms.resolve_allowance(c, key, False, now)
    _release_cleared(c, key, now)


def parties(c, need_id):
    return {r[0] for r in c.execute("""SELECT owner FROM allocations WHERE need=? AND owner!='' AND kind!='grant'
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
    remaining = n["target"] - total
    return dict(**totals, total=total, remaining=max(0, remaining),
                shortfall=max(0, n["target"] - total), minimum_shortfall=max(0, n["minimum"] - total))


def _ready(n, funds):
    return (n["verification"] == "verified" and n["decision"] in FINAL_DECISIONS
            and n["minimum"] <= funds["total"] <= n["target"] and funds["total"] > 0
            and funds["own"] == n["own"] and not n["held"]
            and (funds["grant"] <= n["grant_amount"] if n["decision"] == "approved" else funds["grant"] == 0))


def breakdown(c, need_row, who):
    from .support import reviewing
    n = need_row
    rows = _sources(c, n["id"])
    funds = _funded(n, rows)
    mine = next((r for r in rows if r["owner"] == who and r["kind"] == "gift"), None)
    applicant = n["applicant"] == who
    pledge = (n["status"] == "open" and n["verification"] == "verified" and not applicant
              and not n["held"] and n["own"] < n["target"] and (mine or funds["remaining"])
              and not reviewing(c, n["id"], who))
    assessment = c.execute("SELECT baseline FROM assessments WHERE need=? AND owner=?", (n["id"], who)).fetchone()
    counts = c.execute("SELECT COUNT(*) FROM assessments WHERE need=?", (n["id"],)).fetchone()[0]
    assigned = {r["owner"]: r["amount"] for r in rows if r["kind"] == "grant"}
    share = assigned.get(n["applicant"], 0)
    return dict(**funds, baseline=assessment[0] if assessment else 0, assessed=assigned.get(who, 0),
                recipient_share=share, net_help=funds["total"]-share-funds["own"], funding_count=counts,
                my_pledge=mine["amount"] if mine else 0, my_state=mine["state"] if mine else None,
                can_pledge=bool(pledge), can_finalize=bool(applicant and n["status"] == "open" and _ready(n, funds)))


def pledge(s, who, need_id, amount, reference):
    from .support import reviewing, tick, can_apply
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "pledge", need_id, amount, now)
        if old:
            return old
        tick(c, now)
        n = _need(c, need_id)
        t = _term(c, n["term"])
        if (n["own"] == n["target"] or n["applicant"] == who
                or not terms.eligible(c, n["term"], who, now) or reviewing(c, need_id, who)):
            raise DomainError("This request is unavailable for voluntary funding.", 403)
        if n["status"] != "open" or now >= n["deadline"]:
            raise DomainError("The funding window is closed.", 409)
        if amount and (n["held"] or n["verification"] != "verified"
                       or not can_apply(c, t, n["applicant"], now, n["urgent"], n["grant_amount"])):
            raise DomainError("Verification and any review must finish first.", 409)
        # Replace the previous reservation only on success. A failed larger amount
        # rolls back both changes, including the apparent release.
        c.execute("""UPDATE allocations SET state='released' WHERE owner=? AND need=?
                     AND kind='gift' AND state='reserved'""", (who, need_id))
        if amount:
            if amount > _funded(n, _sources(c, need_id))["remaining"]:
                raise DomainError("That amount exceeds the remaining target. Choose a new amount.", 409)
            _reserve(c, t, need_id, who, "gift", amount, now)
        if t["policy_version"] == 6 and n["decision"] == "approved" and n["grant_amount"]:
            from . import fair
            fair.offer(c, t, n, now)
        from .support import notify
        notify(c, n, [n["applicant"]], "funding-"+uid(), now, "Voluntary support changed. Review the current total.")
        result = dict(state="reserved" if amount else "released", amount=amount,
                      available=_funds(c, t, who)["available"])
        return _record(c, who, reference, "pledge", need_id, amount, result, now)


def _stewards(s, c, t):
    # Circle authority alone does not grant access to a prior agreement.
    return s._stewards(c, t["circle_id"]) & {row[0] for row in c.execute(
        "SELECT user_id FROM participants WHERE term=? AND departed IS NULL AND exited IS NULL", (t["id"],))}


def _approvers(s, c, t, owner, need, now):
    choices = _stewards(s, c, t) - {owner}
    if need:
        n = _need(c, need)
        choices = {u for u in choices if not independent.conflicted(c, n, u)}
    if t["policy_version"] == 6:
        from . import participation
        choices = {u for u in choices if not participation.restricted(c, t, u)}
        if need:
            choices.discard(n["verifier"])
        else:
            enrolled = {u for u in choices if c.execute(
                "SELECT 1 FROM factors WHERE user_id=? AND active", (u,)).fetchone()}
            if len(enrolled) < 2:
                choices = independent.settlement_signers(c, t, owner, now)
    return choices


def _destination(s, pay, c, t, who):
    if s.db.mode == "simulation":
        return dict(id=None, version=1, suffix=None, reviewed=True)
    d = pay._latest(c, t["circle_id"], who)
    if d:
        return dict(id=d["id"], version=d["version"], suffix=d["suffix"],
                    reviewed=d["reviewer"] in _stewards(s, c, t) - {who})


def sponsor(c):
    balance = c.execute("SELECT COALESCE(SUM(amount),0) FROM sponsor_entries").fetchone()[0]
    held = c.execute("""SELECT COALESCE(SUM(fee_cap),0) FROM payment_orders
                        WHERE state IN ('finalized','queued','uncertain','submitted')""").fetchone()[0]
    held += c.execute("""SELECT COALESCE(SUM(u.remaining),0) FROM unbilled_fees u JOIN term_intents x
                         ON x.intent=u.intent WHERE x.transfer IS NOT NULL""").fetchone()[0]
    return dict(balance=balance, reserved=held, available=balance-held)


def charge(pay, c, i, event, amount, now):
    """Post actual charges, even when they expose a shortfall."""
    if not amount:
        return
    o = _order(c, binding(c, i["id"])["transfer"])
    c.execute("INSERT INTO sponsor_entries VALUES(?,?,?,?)", (event, o["id"], -amount, now))
    total = c.execute("SELECT -SUM(amount) FROM sponsor_entries WHERE transfer=?", (o["id"],)).fetchone()[0]
    if total > o["fee_cap"] or sponsor(c)["balance"] < 0:
        pay.finding(c, i, "sponsor allowance exceeded", digest([o["id"], event, amount]))


def _binding(s, t, key, who, need, amount, dest, rows, cap, destination):
    return digest([s.db.mode, s.db.account, key, t["id"], t["version"], t["policy"], who, need, amount,
                   "IDR", "sponsor", cap, destination, dest["id"], dest["version"],
                   sorted((r["id"], r["kind"], r["owner"], r["amount"]) for r in rows)])


def _check_sources(c, t, n, rows, now):
    _current(t)
    if not _ready(n, _funded(n, rows)) or n["deadline"] <= now:
        raise DomainError("Check the funding deadline, decision, review and accepted minimum.", 409)
    from . import fair, support
    if not support.can_apply(c, t, n["applicant"], now, n["urgent"], n["grant_amount"]):
        raise DomainError("The applicant must remain eligible.", 409)
    if t["policy_version"] == 6:
        if not fair.verifier_valid(c, t, n, now):
            raise DomainError("An eligible replacement verifier is required.", 409)
        if any(r["kind"] == "grant" for r in rows):
            problem = fair.blocker(c, t, n, now)
            if problem or not fair.confirmed(c, t, n, rows, now):
                raise DomainError(problem or "Confirm the exact, current offer first.", 409)
    for r in rows:
        if t["policy_version"] == 6 and (r["state"] != "reserved" or r["kind"] == "own"):
            continue
        if r["kind"] != "grant" and not terms.eligible(c, t["id"], r["owner"], now):
            raise DomainError("A funding source is no longer eligible.", 409)
    if n["decision"] == "approved":
        if not n["opt_out_until"] or n["opt_out_until"] > now:
            raise DomainError("The opt-out window must close first.", 409)
        f = _pool(c, t)
        if f["balance"] < f["reserved"] + t["reserve"] and any(r["kind"]=="grant" for r in rows):
            raise DomainError("The approved grant must preserve the agreed reserve.", 409)


def _new_order(s, pay, c, t, who, need, rows, now, destination_version, destination="bank"):
    _current(t)
    if not _solvent(c, t["id"]) or _paused(c,t):
        raise DomainError("Payouts paused. Check reconciliation and operator holds.", 409)
    if destination != "bank" and t["policy_version"] == 6 and any(r["kind"] == "grant" for r in rows):
        raise DomainError("The accepted offer specifies a bank destination.", 409)
    if destination != "bank" and (s.db.mode != "simulation" or destination != "wallet" or not need):
        raise DomainError("Wallet delivery is available only in simulation for this request.", 409)
    if s.db.mode != "simulation":
        pay.require_member_accounts()
    dest = _destination(s, pay, c, t, who)
    if not dest or not dest["reviewed"]:
        raise DomainError("A separate steward must review your current destination first.", 409)
    if destination_version is not None and destination_version != dest["version"]:
        raise DomainError("Your destination changed. Review the current destination before approval.", 409)
    cap = pay.member_fee_cap()
    if sponsor(c)["available"] < cap:
        raise DomainError("Sponsor fee coverage is insufficient. Fund the sponsor budget before payment.", 409)
    amount = sum(r["amount"] for r in rows)
    key = uid()
    sig = _binding(s, t, key, who, need, amount, dest, rows, cap, destination)
    c.execute("INSERT INTO payment_orders VALUES(?,?,?,?,?,?,?,?,?,'finalized',?,?)",
              (key, t["id"], need, who, amount, dest["id"], dest["version"], sig, now, cap, destination))
    c.executemany("UPDATE allocations SET state='finalized',transfer=? WHERE id=? AND state='reserved'",
                  [(key, r["id"]) for r in rows])
    if need:
        c.execute("UPDATE needs SET status='finalized' WHERE id=?", (need,))
    result = dict(id=key, state="finalized", digest=sig, amount=amount, fee_cap=cap, destination=destination)
    if s.db.mode != "simulation":
        pay.available()
        intent = pay._create(c, "payout", t["circle_id"], who, amount, key, None, dest["id"], t["version"], cap)
        c.execute("INSERT INTO term_intents VALUES(?,?,?)", (intent["id"], t["id"], key))
        batches.prepare(c, key, rows, sig)
        result["intent"] = intent["id"]
    s._audit(c, t["circle_id"], who, "term.payment.finalized", key)
    terms._notice(c, t["circle_id"], _approvers(s, c, t, who, need, now),
                  "A payment safety check awaits two independent approvals.", now, t["id"])
    return result


def respond(s, who, need_id, token, accept):
    """An authenticated response is independent of the application, vote and order."""
    from . import fair, support
    with s.db.transaction(True) as c:
        now = s.now()
        require_current(c)
        n = _need(c, need_id)
        if n["applicant"] != who:
            raise DomainError("Only the recipient can answer a payout offer.", 403)
        old = c.execute("""SELECT r.accepted FROM fair_responses r JOIN fair_offers f USING(digest)
            WHERE f.need=? AND r.digest=? AND r.actor=?""", (need_id, token, who)).fetchone()
        if old:
            if bool(old[0]) != accept:
                raise DomainError("This offer already has a response.", 409)
            if accept and n["status"] in ("open", "finalized"):
                t = _term(c, n["term"])
                if (fair.latest(c, need_id)["digest"] != token or
                        not fair.confirmed(c, t, n, _sources(c, need_id), now)):
                    raise DomainError("Review the changed funding plan or destination.", 409)
            return dict(accepted=accept, digest=token)
        support.tick(c, now)
        n = _need(c, need_id)
        t = _term(c, n["term"])
        offer = fair.latest(c, need_id)
        if n["status"] == "open" and offer and token == offer["digest"] and now < offer["deadline"]:
            dest = fair.destination(c, t, n, now)
            rows = _sources(c, need_id)
            if not dest or fair.instructions(t, n, rows, dest, offer["deadline"]) != offer["plan"]:
                raise DomainError("Review the changed funding plan or destination.", 409)
            if accept:
                problem = fair.blocker(c, t, n, now)
                if problem or not _ready(n, _funded(n, rows)):
                    raise DomainError(problem or "The original minimum must be met.", 409)
            c.execute("INSERT INTO fair_responses VALUES(?,?,?,?)", (token, who, int(accept), now))
            support.event(c, need_id, who, "confirmed" if accept else "declined", now, token)
            if not accept:
                fair.cancel(c, n, now, "declined")
            return dict(accepted=accept, digest=token)
    # Commit synchronous expiry and its releases even when a late reply is rejected.
    raise DomainError("This offer expired, changed or is unavailable.", 409)


def finalize(s, pay, who, need_id, *, amount=None, destination_version=None, destination="bank"):
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        n = _need(c, need_id)
        if n["applicant"] != who:
            raise DomainError("Only the applicant can finalize funding.", 403)
        from . import support
        if _term(c, n["term"])["policy_version"] == 6:
            support.tick(c, now)
            n = _need(c, need_id)
        support.advance(c, _term(c,n["term"]), n, now)
        n = _need(c, need_id)
        prior = c.execute("SELECT id,state,digest,amount,destination_version,destination FROM payment_orders WHERE need=? ORDER BY rowid DESC LIMIT 1",
                          (need_id,)).fetchone()
        if prior:
            if prior["destination"] != destination or amount is not None and (amount, destination_version) != (prior["amount"], prior["destination_version"]):
                raise DomainError("Funding was already finalized under different terms.", 409)
            return dict(prior)
        if n["status"] != "open":
            raise DomainError("Only an open request can be finalized.", 409)
        t = _term(c, n["term"])
        rows = _sources(c, need_id)
        _check_sources(c, t, n, rows, now)
        if amount is not None and amount != sum(r["amount"] for r in rows):
            raise DomainError("Funding changed. Review the current amount before finalizing.", 409)
        return _new_order(s, pay, c, t, who, need_id, rows, now, destination_version, destination)


def settle(s, pay, who, term_id, amount, reference, *, destination_version=None):
    from . import support
    with s.db.transaction(True) as c:
        now = s.now()
        old = _repeat(c, who, reference, "settle", term_id, amount, now)
        if old:
            if destination_version is not None and destination_version != _order(c, old["id"])["destination_version"]:
                raise DomainError("That settlement reference uses a different destination.", 409)
            return old
        _member(c, term_id, who)
        support.tick(c, now)
        t = _term(c, term_id)
        limits.check_request(c, amount)
        if t["policy_version"] == 6 and len(_approvers(s, c, t, who, None, now)) < 2:
            raise DomainError("Two eligible settlement authorizers are unavailable. Your claim remains yours.", 409)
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
        WHERE a.transfer=? AND a.digest=? AND NOT EXISTS (SELECT 1 FROM revoked_signatures r
        WHERE r.transfer=a.transfer AND r.signer=a.signer)""", (order["id"], order["digest"]))}


def _validate(s, pay, c, o, now, dispatch=False, secured=False):
    require_current(c)
    t = _term(c, o["term"])
    _current(t)
    if _paused(c,t) or pay.member_fee_cap() != o["fee_cap"] or sponsor(c)["available"] < 0:
        raise DomainError("Payments are paused or sponsor fee coverage changed.", 409)
    if not o["need"] and o["created"] + 72*3600 <= now:
        raise DomainError("The 72-hour withdrawal approval window closed.", 409)
    if (o["state"] != ("uncertain" if secured else "queued" if dispatch else "finalized") or not _solvent(c, t["id"])
            or c.execute("SELECT 1 FROM invalid_orders WHERE transfer=?", (o["id"],)).fetchone()):
        raise DomainError("This order is no longer available or needs reconciliation.", 409)
    dest = _destination(s, pay, c, t, o["owner"])
    rows = c.execute("SELECT * FROM allocations WHERE transfer=?", (o["id"],)).fetchall()
    if (not dest or not dest["reviewed"] or dest["id"] != o["dest"]
            or _binding(s, t, o["id"], o["owner"], o["need"], o["amount"], dest, rows, o["fee_cap"], o["destination"]) != o["digest"]
            or any(r["state"] != ("uncertain" if secured else "finalized") for r in rows) or sum(r["amount"] for r in rows) != o["amount"]):
        raise DomainError("The destination or funding changed. New authorization is required.", 409)
    if o["need"]:
        n = _need(c, o["need"])
        if n["status"] != ("uncertain" if secured else "finalized") or n["applicant"] != o["owner"]:
            raise DomainError("A current finalized request is required.", 409)
        _check_sources(c, t, n, rows, now)
    elif len(rows) != 1 or rows[0]["kind"] != "settlement" or rows[0]["owner"] != o["owner"]:
        raise DomainError("This is no longer an eligible settlement.", 409)
    eligible = _approvers(s, c, t, o["owner"], o["need"], now)
    signed = _signers(c, o)
    recorded = c.execute("""SELECT COUNT(*) FROM order_signatures s WHERE transfer=? AND NOT EXISTS
        (SELECT 1 FROM revoked_signatures r WHERE r.transfer=s.transfer AND r.signer=s.signer)""",
        (o["id"],)).fetchone()[0]
    if (len(eligible) < 2 or not signed <= eligible or len(signed) != recorded
            or dispatch and len(signed) != 2):
        raise DomainError("Two current, independent approvals are required. Check for stale signatures.", 409)
    if s.db.mode != "simulation":
        i = _intent(c, o["id"])
        pay.require_member_accounts()
        if (not i or i["state"] != ("uncertain" if secured else "queued" if dispatch else "draft")
                or (i["sent"] is not None) != secured
                or (i["owner"], i["amount"], i["policy"], i["dest"], i["fee_cap"]) !=
                (o["owner"], o["amount"], t["version"], o["dest"], o["fee_cap"])):
            raise DomainError("Provider instructions need fresh approval.", 409)
    return eligible


def _transition(c, o, state, now, need_state=None):
    c.execute("UPDATE payment_orders SET state=? WHERE id=?", (state, o["id"]))
    if o["state"] != state:
        msg = "Payment status — " + state + ". Review the details in your agreement."
        if o["need"]:
            from .support import notify
            notify(c, _need(c, o["need"]), [o["owner"]], "order-"+o["id"]+"-"+state, now, msg)
        else:
            terms._notice(c, _term(c,o["term"])["circle_id"], [o["owner"]], msg, now, o["term"])
    allocation_state = "released" if state in ("failed", "cancelled") else state
    c.execute("UPDATE allocations SET state=? WHERE transfer=?", (allocation_state, o["id"]))
    if o["need"] and _term(c, o["term"])["policy_version"] in (5, 6):
        if state in ("failed", "cancelled", "paid"):
            terms.resolve_allowance(c, o["need"], state == "paid", now)
            if state != "paid":
                _release_cleared(c, o["need"], now)
        c.execute("UPDATE needs SET status=? WHERE id=?", (need_state or state, o["need"]))


def _complete(s, c, o, event, now, settled=None):
    if o["state"] not in ("finalized", "submitted", "uncertain"):
        raise DomainError("This payment has already closed.", 409)
    recipients = {o["owner"]}
    rows = c.execute("SELECT * FROM allocations WHERE transfer=?", (o["id"],)).fetchall()
    if sum(r["amount"] for r in rows) != o["amount"]:
        raise DomainError("The confirmed amount differs from its funding instructions.", 409)
    for row in rows:
        _entry(c, event, o["term"], row["owner"], row["kind"], -row["amount"], o["id"], now,
               -row["amount"] if row["kind"] == "grant" else 0)
        if row["owner"]:
            recipients.add(row["owner"])
    if o["destination"] == "wallet":
        _entry(c, event, o["term"], o["owner"], "received", o["amount"], o["id"], now)
    _transition(c, o, "paid", now)
    t = _term(c, o["term"])
    if t["policy_version"] == 6:
        c.execute("INSERT INTO fair_settlements VALUES(?,?,?)", (o["id"], settled if settled is not None else now, now))
    terms._notice(c, t["circle_id"], recipients - {o["owner"]},
                  "A payment you participated in has settled.", now, t["id"])
    s._audit(c, t["circle_id"], o["owner"], "term.payment.confirmed", o["id"])


def sign(s, pay, who, transfer_id, signature):
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        o = _order(c, transfer_id)
        t = _term(c, o["term"])
        if t["policy_version"] == 6:
            from . import support
            support.tick(c, now)
            o = _order(c, transfer_id)
            t = _term(c, o["term"])
        if who not in _approvers(s, c, t, o["owner"], o["need"], now) or c.execute(
                "SELECT 1 FROM revoked_signatures WHERE transfer=? AND signer=?", (transfer_id, who)).fetchone():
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


def _cancel(c, o, need_state, now):
    i = _intent(c, o["id"])
    if o["state"] not in ("queued", "finalized") or (i and i["sent"] is not None):
        raise DomainError("A submitted payment cannot be cancelled. Its sources stay protected.", 409)
    if i:
        c.execute("UPDATE intents SET state='stale' WHERE id=?", (i["id"],))
    _transition(c, o, "cancelled", now, need_state)


def cancel(s, pay, who, transfer_id):
    with s.db.transaction(True) as c:
        require_current(c)
        o = _order(c, transfer_id)
        if who != o["owner"]:
            raise DomainError("Only the recipient may cancel finalized funding.", 403)
        if o["state"] != "cancelled":
            if o["need"] and _need(c, o["need"])["held"] and _term(c, o["term"])["policy_version"] == 5:
                raise DomainError("Review must resolve the payment hold first.", 409)
            _cancel(c, o, "cancelled", s.now())
            s._audit(c, _term(c, o["term"])["circle_id"], who, "term.payment.cancelled", transfer_id)
        return dict(state="cancelled")


def tick(c, now):
    """Release only when no external delivery is possible."""
    require_current(c)
    # Previously eligible signers can lose their authority while an order is
    # queued. Preserve the instruction and require actual replacements.
    for o in c.execute("""SELECT o.* FROM payment_orders o JOIN terms t ON t.id=o.term
            WHERE o.state='queued' AND t.policy_version=6 AND EXISTS(
            SELECT 1 FROM revoked_signatures r WHERE r.transfer=o.id)""").fetchall():
        if len(_signers(c, o)) < 2:
            i = _intent(c, o["id"])
            if i and i["sent"] is None and i["state"] == "queued":
                c.execute("UPDATE intents SET state='draft' WHERE id=?", (i["id"],))
                c.execute("UPDATE payment_orders SET state='finalized' WHERE id=?", (o["id"],))
    for o in c.execute("""SELECT * FROM payment_orders WHERE need IS NULL
                AND state IN ('finalized','queued') AND created<=? LIMIT 100""", (now-72*3600,)).fetchall():
        _cancel(c, o, "expired", now)
    for o in c.execute("""SELECT o.* FROM payment_orders o JOIN needs n ON n.id=o.need
        JOIN terms t ON t.id=o.term WHERE o.state IN ('finalized','queued')
        AND (n.deadline<=? OR t.ends<=? OR t.state='ended') LIMIT 100""", (now, now)).fetchall():
        _cancel(c, o, "expired", now)


def binding(c, intent):
    return c.execute("SELECT * FROM term_intents WHERE intent=?", (intent,)).fetchone()


def authorize_claim(pay, c, link, now):
    """Called under the worker's intent lock, immediately before its durable claim."""
    require_current(c)
    if link["transfer"]:
        o = _order(c, link["transfer"])
        t = _term(c, o["term"])
        if t["policy_version"] == 6:
            from . import support, fair
            support.tick(c, now)
            o = _order(c, link["transfer"])
            if o["state"] != "queued":
                return False
            if o["need"]:
                n = _need(c, o["need"])
                if n["grant_amount"] and fair.blocker(c, t, n, now):
                    return False
        if o["need"] and _need(c, o["need"])["held"]:
            return False
        _validate(pay.s, pay, c, o, now, dispatch=True)
    return True


def collection_open(c, link, owner, now):
    """Only an already transmitted invoice can settle after departure or expiry."""
    require_current(c)
    t = _term(c, link["term"])
    if t["policy_version"] == 6:
        from . import participation
        terms.tick(c, now)
        if not c.execute("SELECT 1 FROM topups WHERE id=?", (link["intent"],)).fetchone():
            return participation.can_deposit(c, _term(c, link["term"]), owner, now)
    return terms.eligible(c, link["term"], owner, now)


def provider_state(c, link, state, now):
    if not link or not link["transfer"]:
        return
    from .recovery import lookup_allowed
    if not lookup_allowed(c, _intent(c,link["transfer"])):
        require_current(c)
    o = _order(c, link["transfer"])
    if o["state"] in ("paid", "reversed", "failed", "cancelled"):
        return
    if state in ("failed", "uncertain"):
        _transition(c, o, state, now)
    elif state in ("pending", "settling", "return_pending"):
        _transition(c, o, "submitted", now)


def _return(c, o, event, amount, now):
    """Restore the remaining original sources in proportion, never exceeding each one."""
    rows = c.execute("""SELECT owner,kind,-SUM(amount) AS amount FROM ownership_entries
        WHERE source=? AND kind IN ('gift','grant','own','settlement')
        GROUP BY owner,kind HAVING SUM(amount)<0 ORDER BY owner,kind""", (o["id"],)).fetchall()
    original = sum(r["amount"] for r in rows)
    if not 0 < amount <= original:
        raise DomainError("The return exceeds unreversed funding.", 409)
    portions = [divmod(amount * r["amount"], original) for r in rows]
    left = amount - sum(p[0] for p in portions)
    extras = set(sorted(range(len(rows)), key=lambda i: -portions[i][1])[:left])
    for i, r in enumerate(rows):
        part = portions[i][0] + (i in extras)
        t = _term(c, o["term"])
        locked = part if r["kind"] == "grant" and t["policy_version"] in (5, 6) and not _released(c,t,r["owner"],now) else 0
        _entry(c, event, o["term"], r["owner"], r["kind"], part, o["id"], now, locked)
    if amount == original:
        _transition(c, o, "reversed", now)


def post_provider(pay, c, link, i, e):
    """Invoked once per unique, read-back verified statement, in the posting transaction."""
    from .recovery import lookup_allowed
    if not lookup_allowed(c, i):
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
    else:
        o = _order(c, link["transfer"])
        if e["kind"] == "return":
            _return(c, o, event, e["gross"], now)
        else:
            batches.verify(pay, c, i, o["id"], "captured")
            _complete(pay.s, c, o, event, now, e["occurred"])
        if t["policy_version"] in (5, 6):
            charge(pay, c, i, event, e["fee"], now)
        else:
            _entry(c, event, t["id"], "#fee", "unallocated_fee", -e["fee"], key, now)
    cash = c.execute("SELECT COALESCE(SUM(amount),0) FROM ownership_entries WHERE event=?", (event,)).fetchone()[0]
    sponsor_delta = c.execute("SELECT COALESCE(SUM(amount),0) FROM sponsor_entries WHERE event=?", (event,)).fetchone()[0]
    if cash + sponsor_delta != e["gross"] - e["fee"]:
        raise DomainError("The source journal does not match the verified cash event.", 409)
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
        if t["policy_version"] == 6:
            from .participation import restricted
            if restricted(c, t, who):
                active = False
        shared = _pool(c, t) if active else dict(balance=0, available=0, reserved=0, protected=0)
        steward = who in _stewards(s, c, t) and active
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
            charged = c.execute("SELECT COALESCE(-SUM(amount),0) FROM sponsor_entries WHERE transfer=?",
                                (row["id"],)).fetchone()[0]
            pending_fee = c.execute("SELECT COALESCE(SUM(remaining),0) FROM unbilled_fees WHERE intent=?",
                                    (intent["id"],)).fetchone()[0] if intent else 0
            released_fee = (max(0, row["fee_cap"] - charged - pending_fee)
                            if row["state"] in ("paid","reversed","failed","cancelled") else 0)
            payments.append(dict(id=row["id"], need=row["need"], amount=row["amount"], state=state,
                sources=sources, held=held,
                beneficiary=row["name"], suffix=row["suffix"], destination_version=row["destination_version"],
                settlement=row["need"] is None, fee_cap=row["fee_cap"], destination=row["destination"],
                fee_charged=charged, fee_released=released_fee,
                source_status=dict(c.execute("SELECT state,COUNT(*) FROM source_claims WHERE transfer=? GROUP BY state",
                                            (row["id"],))),
                digest=row["digest"], signatures=len(signed),
                signed=who in signed, can_cancel=not restored and not held and applicant and row["state"] in ("finalized", "queued"),
                can_sign=bool(not restored and not held and steward and not applicant and who not in signed
                    and state == "finalized" and who in _approvers(s, c, t, row["owner"], row["need"], now)
                    and not c.execute("SELECT 1 FROM revoked_signatures WHERE transfer=? AND signer=?",
                                      (row["id"], who)).fetchone())))
        history = [dict(r) for r in c.execute("""SELECT kind,amount,state,created AS at,need FROM allocations
            WHERE term=? AND owner=? ORDER BY created DESC,rowid DESC LIMIT ? OFFSET ?""",
            (term_id, who, *page_params))]
        if s.db.mode == "simulation":
            receipts = [dict(r) for r in c.execute("""SELECT id,amount,fee,paid_at AS at,'confirmed' AS state,NULL AS checkout
                FROM term_receipts WHERE term=? AND owner=? ORDER BY paid_at DESC,rowid DESC LIMIT ? OFFSET ?""",
                (term_id, who, *page_params))]
        else:
            receipts = [dict(r) for r in c.execute("""SELECT i.id,i.amount,i.state,COALESCE(r.paid_at,i.created) AS at,r.fee,
                CASE WHEN i.state='pending' AND ?=0 THEN i.checkout END AS checkout FROM intents i
                JOIN term_intents x ON x.intent=i.id LEFT JOIN term_receipts r ON r.id=i.id
                WHERE i.owner=? AND x.term=? AND i.kind='collection'
                ORDER BY i.created DESC,i.rowid DESC LIMIT ? OFFSET ?""", (restored, who, term_id, *page_params))]
        for r in receipts:
            if r["fee"] is not None:
                net = max(0, r["amount"] - r["fee"])
                r["net"] = net
                if t["policy_version"] in (5, 6):
                    commitment = c.execute("""SELECT COALESCE(SUM(locked),0) FROM ownership_entries
                        WHERE source=? AND owner=? AND kind='deposit'""", (r["id"],who)).fetchone()[0]
                    r["personal"] = net - commitment
                else:
                    r["personal"] = net * t["personal_pct"] // 100
                r["shared"] = net - r["personal"]
        pending = c.execute("""SELECT COALESCE(SUM(i.amount),0) FROM intents i JOIN term_intents x ON x.intent=i.id
            WHERE i.owner=? AND x.term=? AND i.kind='collection' AND i.state IN ('queued','pending','uncertain','settling')""",
            (who, term_id)).fetchone()[0]
        dest = _destination(s, pay, c, t, who)
        mine["protected"] = shared["protected"]
        budget, fee_cap = sponsor(c), pay.member_fee_cap()
        supported = s.db.mode == "simulation" or pay.supports_member_accounts()
        blocked = (restored or t["policy_version"] < 5 or not _solvent(c, term_id) or _paused(c, t)
                   or budget["available"] < fee_cap or not supported)
        if blocked:
            for payment in payments:
                payment["can_sign"] = False
        mine["wallet_total"] = c.execute("""SELECT COALESCE(SUM(b.balance),0) FROM ownership_totals b
            JOIN terms t ON t.id=b.term WHERE b.owner=? AND t.policy_version IN (5,6)""", (who,)).fetchone()[0]
        mine["commitments"] = [dict(r) for r in c.execute("""SELECT b.term,c.name AS circle,t.version,b.committed
            FROM ownership_totals b JOIN terms t ON t.id=b.term JOIN circles c ON c.id=t.circle_id
            WHERE b.owner=? AND b.committed>0 AND t.policy_version IN (5,6)
            ORDER BY b.committed DESC,t.id LIMIT 20""", (who,))]
        mine["wallet_available"] = sum(max(0,r["spendable"]) for r in _wallet(c, who, term_id))
        mine["released"] = c.execute("""SELECT COALESCE(-SUM(locked),0) FROM ownership_entries
            WHERE term=? AND owner=? AND kind='release'""", (term_id,who)).fetchone()[0]
        mine["holds"] = [dict(amount=r["amount"], reviewer="Reconciliation operator",
            due=r["created"]+86400, reason="Awaiting verified provider outcome") for r in
            c.execute("""SELECT a.amount, COALESCE(i.sent,a.created) AS created FROM allocations a
                LEFT JOIN term_intents x ON x.transfer=a.transfer LEFT JOIN intents i ON i.id=x.intent
                WHERE a.term=? AND a.owner=? AND a.state IN ('submitted','uncertain')
                ORDER BY a.created LIMIT 25""", (term_id,who))]
        if t["policy_version"] == 6:
            for a in c.execute("""SELECT a.amount,o.id,o.created,n.deadline FROM allocations a
                    JOIN payment_orders o ON a.transfer=o.id LEFT JOIN needs n ON n.id=o.need
                    WHERE a.term=? AND a.owner=? AND a.state='finalized'""", (term_id, who)):
                mine["holds"].append(dict(amount=a["amount"], reviewer="Payment authorizers",
                    due=a["deadline"] or a["created"]+72*3600, reason="Finalized order "+a["id"]))
        if restored:
            mine["available"] = mine["wallet_available"] = mine["committed_available"] = shared["available"] = 0
        dependency = ""
        if t["policy_version"] == 6:
            if not supported:
                dependency = "Provider cannot settle member accounts."
            elif not dest or not dest["reviewed"]:
                dependency = "A verified destination and an independent destination reviewer are required."
            elif len(_approvers(s, c, t, who, None, now)) < 2:
                dependency = "Two eligible settlement authorizers are unavailable. Your claim remains yours."
            elif budget["available"] < fee_cap:
                dependency = "Waiting for sponsor payment fee coverage."
            elif blocked:
                dependency = "Payment safety or reconciliation review is required."
        return dict(**mine, settlement_blocker=dependency, pending=pending, receipts=receipts[:PAGE_SIZE], shared_total=shared["balance"],
            shared_available=shared["available"], shared_reserved=shared["reserved"],
            shared_protected=shared["protected"], mode=s.db.mode, payments=payments[:PAGE_SIZE],
            history=history[:PAGE_SIZE], page=page, more=max(map(len, (payments, history, receipts))) > PAGE_SIZE,
            blocked=blocked, can_settle=bool(mine["available"] and not blocked and not dependency),
            sponsor_available=budget["available"], fee_cap=fee_cap,
            destination=dest, restored=restored, provider_supported=supported, payout_supported=supported and budget["available"] >= fee_cap)


def settlement_work(s, who):
    from . import support
    with support.current_view(s) as (c, now):
        items = []
        for row in c.execute("""SELECT o.*,u.name,d.suffix FROM payment_orders o JOIN terms t ON t.id=o.term
                JOIN independent_staff i ON t.circle_id=i.circle JOIN users u ON u.id=o.owner
                LEFT JOIN destinations d ON d.id=o.dest WHERE i.actor=? AND i.available
                AND i.duty IN ('settlement1','settlement2') AND t.policy_version=6 AND o.need IS NULL
                AND o.state='finalized' ORDER BY o.created""", (who,)):
            t = _term(c, row["term"])
            if who in _approvers(s, c, t, row["owner"], None, now) and who not in _signers(c, row):
                items.append(dict(id=row["id"], digest=row["digest"], amount=row["amount"], suffix=row["suffix"],
                                  beneficiary=row["name"], destination_version=row["destination_version"]))
        return dict(items=items)


class Pledge(Contribution):
    amount: NonnegativeMoney


class Finalization(Model):
    destination: Literal["bank","wallet"] = "bank"
    amount: Money
    destination_version: Money


class Settlement(Contribution):
    destination_version: Money


def add_routes(app, s, pay, auth, sensitive):
    router = APIRouter(prefix="/api")

    @router.post("/needs/{key}/confirm")
    def confirm(key: str, data: Signed, user=Depends(sensitive)):
        return respond(s, user["id"], key, data.digest, True)

    @router.post("/needs/{key}/decline")
    def decline(key: str, data: Signed, user=Depends(sensitive)):
        return respond(s, user["id"], key, data.digest, False)

    @router.get("/settlement-queue")
    def settlement_queue(user=Depends(auth)):
        return settlement_work(s, user["id"])

    @router.get("/terms/{term}/money")
    def balances(term: str, page: int = Query(1, ge=1, le=100000), user=Depends(auth)):
        return view(s, pay, user["id"], term, page)

    @router.post("/terms/{term}/deposit")
    def topup(term: str, data: Contribution, user=Depends(auth)):
        return deposit(s, pay, user["id"], term, data.amount, data.reference)

    @router.post("/terms/{term}/top-up")
    def personal_topup(term: str, data: Contribution, user=Depends(auth)):
        return deposit(s, pay, user["id"], term, data.amount, data.reference, top_up=True)

    @router.post("/terms/{term}/commit")
    def commit_funds(term: str, data: Contribution, user=Depends(sensitive)):
        return commit(s, pay, user["id"], term, data.amount, data.reference)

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
                        destination_version=data.destination_version, destination=data.destination)

    @router.post("/transfers/{key}/sign")
    def approval(key: str, data: Signed, user=Depends(sensitive)):
        return sign(s, pay, user["id"], key, data.digest)

    @router.post("/transfers/{key}/cancel")
    def cancellation(key: str, data: Empty, user=Depends(sensitive)):
        return cancel(s, pay, user["id"], key)

    app.include_router(router)
