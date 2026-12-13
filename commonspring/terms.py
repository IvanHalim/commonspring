"""Versioned circle agreements and private, nontransferable veto entitlements.

All mutators expect the caller's BEGIN IMMEDIATE transaction. Every time below
is a server timestamp in UTC. A payment, a vote or a point never mints a veto.
"""
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import Field, model_validator

from .db import require_current
from .domain import DomainError, uid
from .schemas import Model, Money, NonnegativeMoney

DAY = 86400
PROPOSAL_DAYS = 7
MAX_YEARS = 5
PENDING = ("draft", "proposed", "ready")
ACTIONS = ("finalize", "accept", "activate", "cancel", "decline", "commit", "withdraw", "join", "terminate")


class Draft(Model):
    starts: int = Field(default=0, strict=True, ge=0, le=253402300799)
    ends: int = Field(strict=True, gt=0, le=253402300799)
    arrangement: Literal["shared", "personal", "hybrid"] = "shared"
    personal_pct: int | None = Field(default=None, strict=True, ge=0, le=100)
    reserve: NonnegativeMoney = 0
    monthly: NonnegativeMoney = 0
    grant_cap: Money = 1_000_000_000_000
    veto: bool = Field(default=False, strict=True)
    urgent: bool = Field(default=False, strict=True)
    cap: bool = Field(default=False, strict=True)
    cooldown: int = Field(default=14, strict=True, ge=1, le=90)
    voting_hours: int = Field(default=48, strict=True, ge=1, le=168)
    quorum_pct: int = Field(default=50, strict=True, ge=1, le=100)
    approval_pct: int = Field(default=75, strict=True, ge=51, le=100)
    veto_hours: int = Field(default=48, strict=True, ge=1, le=168)
    urgent_hours: int = Field(default=6, strict=True, ge=1, le=168)

    @model_validator(mode="after")
    def valid_mix(self):
        if self.arrangement == "personal" and (self.veto or self.reserve):
            raise ValueError("Personal funds cannot have a shared veto or reserve.")
        if self.urgent and (not self.veto or self.urgent_hours >= self.veto_hours):
            raise ValueError("An urgent path needs a shorter veto window.")
        if self.arrangement == "hybrid":
            if self.personal_pct is None or not 0 < self.personal_pct < 100:
                raise ValueError("Choose the personal percentage from 1 to 99.")
        else:
            share = 100 if self.arrangement == "personal" else 0
            if self.personal_pct not in (None, share):
                raise ValueError("Choose hybrid to split a deposit.")
            self.personal_pct = share
        return self


class Version(Model):
    version: int = Field(strict=True, ge=1, le=2**63-1)


class Adjustment(Version):
    period: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    amount: NonnegativeMoney
    reason: str = Field(min_length=5, max_length=500)


class Review(Version):
    adjustment: str = Field(min_length=1, max_length=64)


def _rules(d):
    """Persist the prose and numeric rules so a code update cannot change a prior offer."""
    return [
        "This circle agreement is a record of choices. Only test funds are supported. Assistance is discretionary, with no debt, return guarantee or automatic collection. All times use UTC.",
        f"Each confirmed deposit after documented collection fees goes {d.personal_pct}% to its owner, rounded down to whole rupiah, and the rest to this period’s non-refundable shared fund. The protected shared reserve is Rp{d.reserve:,}. Money already paid, charged or reserved is unavailable.",
        (f"Each full UTC month of participation requires Rp{d.monthly:,} in confirmed gross deposits. An independent steward may approve a private reduction or pause for a particular month before the period ends. Additional contributions are optional."
         if d.monthly else "All deposits are optional. No monthly amount is due."),
        "Explain the essential expense, category and month privately and provide evidence or an alternative statement. An independent steward with two-step verification checks the expense, eligibility and urgent exceptions, and must step aside for a conflict. Members see a support summary. Only authorized reviewers and the applicant see raw evidence. Verification is no guarantee of authenticity.",
        ("Personal money belongs to its owner. The owner may use it privately under the evidence rules, or give any affordable amount, including zero, toward another request. Gifts received may exceed the recipient’s contributions. Neither voting nor a veto controls personal money. A donor can withdraw a pledge until the applicant finalizes funding. A confirmed payout completes gifts."
         if d.personal_pct else "Shared gifts give no individual withdrawal right. Support is a non-repayable grant."),
        (f"Only shared grants up to Rp{d.grant_cap:,} require a vote. The applicant is excluded. One vote each on a fixed roster, with {d.voting_hours} hours to vote. At least {d.quorum_pct}% must vote including abstentions. At least {d.approval_pct}% of decisive ballots and at least one yes are needed. Approval cannot spend the protected reserve or previous reservations."
         if d.personal_pct != 100 else "No community vote on personal withdrawals or gifts."),
        f"One active community need per applicant, category and expense month. Add evidence to the existing case. An unchanged repeat waits {d.cooldown} days from a communicated majority rejection. Challenge mistakes privately. New periods are separate. "
        + ("Two ordinary submissions per rolling 30 days. Cancellation still counts. An independently reviewed urgent exception can bypass this cap." if d.cap else "No overall request cap.")
        + " Private self-withdrawals, complaints, evidence and appeals are separate.",
        "Funding closes by the stated deadline within the period. Voting and the applicable veto window must fit. An urgent need can still go to private review. A lost grant cannot pay the minimum. Other sources proceed only if the accepted minimum can still be met, otherwise unspent reservations are released.",
        (f"A holder must commit voluntarily before activation. A commitment is exclusive and may be withdrawn before activation only, reopening acceptance. Each committed veto can permanently block one majority-approved shared grant. All commitments could be used on different grants. This count says nothing about fairness. An eligible non-applicant must have voted no on that exact proposal, remain eligible, authenticate again and explain within {d.veto_hours} hours of provisional approval. "
         + (f"An approved urgent review shortens that to {d.urgent_hours} hours. " if d.urgent else "There is no shorter urgent window. ")
         + "Exercise spends the veto. No later award or replacement can enter this period. An unused commitment stays reserved through departure or suspension until the period ends. Reinstatement restores at most the same unspent commitment." if d.veto else "No blocking veto applies to this agreement."),
        "One unused veto at most, earned through a completed calendar year of previously uncredited participation with obligations met or formally adjusted. Overlap, payment size and points do not add privileges. Completion at capacity earns no replacement. February 29 reaches its anniversary on February 28 the next year.",
        "Any member can file a private dispute without a veto. Independent enrolled reviewers exclude parties and linked voters. Conflicts require recusal. A reasoned safety hold can stop payment. Filing alone cannot stop time. Aim for review within two weekdays, or four hours for urgent cases. One appeal goes to a different reviewer. Without one, the case stays unresolved pending independent help by mutual agreement. Correct proven procedural errors or misuse only. Disagreement cannot overturn a valid veto.",
        "Two distinct stewards independent of the recipient must verify again to authorize payment. Simulation uses a fixed synthetic destination. Provider destinations require independent verification of the current version. Only zero-fee payouts are supported. An unexplained charge or shortfall blocks spending. After funding is finalized the applicant may cancel only before submission. Unsent plans expire at the funding deadline. Uncertain payments retain their reservations.",
        "Every original member accepts this final version. New members accept separately and bring no veto. Departure ends participation. Suspension disables access except to personal records and remedies. Early termination requires unanimous active participant consent. Changes and renewals require a new agreement. No money, request, consent or veto automatically carries over.",
        "At exit or closure, unfinalized pledges are released. Unspent personal money remains due to the owner through two-signature settlement without hardship evidence. Shared funds stay ring-fenced. At term end unfinished governance expires, while sent payments, records, safety holds and dispute rights survive."
    ]


def _date(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc)


def anniversary(stamp, years=1):
    start = _date(stamp)
    try:
        end = start.replace(year=start.year + years)
    except ValueError:  # Leap day in a non-leap destination year.
        end = start.replace(year=start.year + years, day=28)
    return int(end.timestamp())


def _months(joined, ends):
    """Only whole UTC months carry obligations, even for a late entrant."""
    d = _date(joined).replace(day=1, hour=0, minute=0, second=0)
    while d.timestamp() < ends:
        after = d.replace(year=d.year + (d.month == 12), month=d.month % 12 + 1)
        if d.timestamp() >= joined and after.timestamp() <= ends:
            yield d.strftime("%Y-%m")
        d = after


def _check(ok, message, status=409):
    if not ok:
        raise DomainError(message, status)


def _one(c, sql, *args):
    return c.execute(sql, args).fetchone()


def _term(c, term):
    t = _one(c, "SELECT * FROM terms WHERE id=?", term)
    _check(t, "Agreement not found.", 404)
    return t


def _member(c, circle, who):
    row = _one(c, "SELECT * FROM memberships WHERE circle_id=? AND user_id=?", circle, who)
    _check(row, "Agreement not found.", 404)
    return row


def _event(c, term, who, event, now, **details):
    c.execute("INSERT INTO term_events(term,user_id,event,at,details) VALUES(?,?,?,?,?)",
              (term, who, event, now, json.dumps(details, sort_keys=True)))


def _notice(c, circle, users, message, now):
    c.executemany("""INSERT INTO notifications(id,user_id,circle_id,message,created_at)
        VALUES(?,?,?,?,?)""", [(uid(), who, circle, message, now) for who in users])


def _limit(c, who, now):
    if _one(c, """SELECT 1 FROM term_events WHERE user_id=? AND at>?
        AND event IN ('draft','finalized','held','accepted','admitted','adjustment requested')
        LIMIT 1 OFFSET 119""", who, now-3600):
        raise DomainError("Too many agreement changes this hour. Please try later.", 429)


def eligible(c, term_id, who, now):
    return bool(_one(c, """SELECT 1 FROM participants p JOIN terms t ON p.term=t.id
        JOIN memberships m ON m.circle_id=t.circle_id AND m.user_id=p.user_id
        WHERE p.term=? AND p.user_id=? AND m.active AND p.departed IS NULL
        AND t.state='active' AND t.starts<=? AND ?<t.ends""", term_id, who, now, now))


def _holding(c, who):
    return _one(c, "SELECT * FROM tokens WHERE user_id=? AND state IN ('available','held','committed')", who)


def _dues(c, t, p):
    if not t["monthly"]:
        return {}
    who, term = p["user_id"], t["id"]
    through = min(v for v in (t["ends"], t["ended"], p["departed"]) if v is not None)
    adjusted = dict(c.execute("""SELECT period,amount FROM term_adjustments
        WHERE term=? AND user_id=? AND status='approved'""", (term, who)))
    paid = dict(c.execute("""SELECT strftime('%Y-%m',r.paid_at,'unixepoch'), SUM(s.remaining)
        FROM term_receipts r JOIN source_contributions s ON s.id=r.id AND s.member=r.owner
        WHERE r.term=? AND r.owner=? AND r.paid_at>=? AND r.paid_at<? GROUP BY 1""",
                          (term, who, p["joined"], through)))
    return {m: dict(due=adjusted.get(m, t["monthly"]), paid=paid.get(m, 0))
            for m in _months(p["joined"], through)}


def _qualifies(c, t, p):
    return all(v["paid"] >= v["due"] for v in _dues(c, t, p).values())


def _evaluate(c, t, p, now):
    """A completion consumes its entire credited interval, even at capacity."""
    term, who, end = t["id"], p["user_id"], t["ends"]
    old = _one(c, "SELECT outcome FROM veto_evaluations WHERE term=? AND user_id=?", term, who)
    if old and old[0] != "unmet obligations":
        return
    prior = _one(c, """SELECT MAX(ends) FROM veto_evaluations WHERE user_id=?
        AND outcome IN ('earned','at capacity')""", who)[0]
    start = max(p["joined"], prior or 0)
    if t["ended"] != end or (p["departed"] is not None and p["departed"] < end):
        outcome = "participation ended early"
    elif anniversary(p["joined"]) > end:
        outcome = "less than a calendar year"
    elif anniversary(start) > end:
        outcome = "overlapping participation"
    elif not _qualifies(c, t, p):
        outcome = "unmet obligations"
    elif _holding(c, who) or _one(c, """SELECT 1 FROM tokens WHERE user_id=? AND issued<=?
        AND (spent IS NULL OR spent>=?) AND (invalidated IS NULL OR invalidated>=?)""",
                                 who, end, end, end):
        # Late confirmations cannot turn a completion at capacity into a deferred award.
        outcome = "at capacity"
    else:
        outcome = "earned"
        c.execute("INSERT INTO tokens(id,user_id,source,issued,state) VALUES(?,?,?,?,'available')",
                  (uid(), who, term, now))
        _notice(c, t["circle_id"], [who], "You earned a veto for a future agreement.", now)
    if old and old[0] == outcome:
        return
    c.execute("""INSERT INTO veto_evaluations VALUES(?,?,?,?,?,?)
        ON CONFLICT(term,user_id) DO UPDATE SET outcome=excluded.outcome,
        starts=excluded.starts,evaluated=excluded.evaluated""", (term, who, start, end, outcome, now))
    _event(c, term, who, "completion evaluated", now, result=outcome, start=start, end=end)


def receipt_changed(c, term_id, who, now):
    """Revisit unpaid obligations after late evidence. Flag disputed awards for review."""
    t = _term(c, term_id)
    if t["state"] != "ended" or not t["monthly"]:
        return
    require_current(c)
    p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term_id, who)
    award = _one(c, "SELECT * FROM tokens WHERE source=? AND user_id=?", term_id, who)
    if not award:
        _evaluate(c, t, p, now)
    elif not award["flagged"] and not _qualifies(c, t, p):
        c.execute("UPDATE tokens SET flagged=1 WHERE id=?", (award["id"],))
        _event(c, term_id, who, "award evidence changed", now)
        _notice(c, t["circle_id"], [who], "A changed receipt requires private review of your veto.", now)


def _release(c, term, who, token, now):
    c.execute("UPDATE commitments SET state='released' WHERE term=? AND user_id=?", (term, who))
    c.execute("UPDATE tokens SET state='available' WHERE id=? AND state IN ('held','committed')", (token,))
    _event(c, term, who, "released", now, token=token)


def _close(c, t, state, now):
    term = t["id"]
    actual = min(t["ends"], now)
    c.execute("UPDATE terms SET state=?,ended=? WHERE id=?", (state, actual, term))
    rows = c.execute("SELECT * FROM commitments WHERE term=? AND state IN ('held','committed')",
                     (term,)).fetchall()
    for row in rows:
        _release(c, term, row["user_id"], row["token"], now)
    _event(c, term, None, state, now, effective=actual)
    if state == "ended":
        ended = _term(c, term)
        for p in c.execute("SELECT * FROM participants WHERE term=?", (term,)).fetchall():
            _evaluate(c, ended, p, now)


def tick(c, now):
    """Process a bounded batch. Wall-clock checks independently bar late use."""
    require_current(c)
    due = c.execute("""SELECT * FROM terms WHERE state IN ('draft','proposed','ready')
        AND expires<=? ORDER BY expires LIMIT 25""", (now,)).fetchall()
    for t in due:
        _close(c, t, "expired", now)
    ended = c.execute("""SELECT * FROM terms WHERE state='active' AND ends<=?
        ORDER BY ends,id LIMIT 25""", (now,)).fetchall()
    for t in ended:
        _close(c, t, "ended", now)
    return len(due) + len(ended)


def membership_left(c, circle_id, who, now):
    tick(c, now)
    c.execute("""UPDATE participants SET departed=? WHERE user_id=? AND departed IS NULL
        AND term IN (SELECT id FROM terms WHERE circle_id=? AND state='active' AND ends>?)""",
              (now, who, circle_id, now))
    row = _one(c, """SELECT t.id,k.token FROM terms t JOIN commitments k ON t.id=k.term
        WHERE t.circle_id=? AND k.user_id=? AND k.state='held'""", circle_id, who)
    if row:
        _release(c, row["id"], who, row["token"], now)
        _reopen(c, row["id"])


def can_consume(c, term_id, who, now):
    return eligible(c, term_id, who, now) and bool(_one(c, """SELECT 1 FROM commitments k
        JOIN tokens v ON v.id=k.token AND v.user_id=k.user_id JOIN terms t ON t.id=k.term
        WHERE k.term=? AND k.user_id=? AND t.veto AND v.issued<=t.activated AND NOT v.flagged
        AND k.state='committed' AND v.state='committed'""", term_id, who))


def consume(c, term_id, who, request_id, now):
    """Caller checks the exact no ballot, window, conflicts and request state under this lock."""
    tick(c, now)
    _check(not _one(c, "SELECT 1 FROM terms WHERE state='active' AND ends<=?", now),
           "Completion processing is catching up. Retry after the next worker pass.", 503)
    used = _one(c, "SELECT * FROM commitments WHERE request_id=?", request_id)
    if used:
        _check(used["user_id"] == who and used["term"] == term_id, "This grant was already blocked.")
        return
    _check(can_consume(c, term_id, who, now), "You have no eligible commitment here.", 403)
    token = _one(c, "SELECT token FROM commitments WHERE term=? AND user_id=?", term_id, who)[0]
    c.execute("UPDATE tokens SET state='consumed',spent=? WHERE id=?", (now, token))
    c.execute("UPDATE commitments SET state='consumed',request_id=? WHERE term=? AND user_id=?",
              (request_id, term_id, who))
    _event(c, term_id, who, "consumed", now, token=token, request=request_id)


def correct_use(c, term_id, who, request_id, now, case_id):
    """Called only by the private, formally decided procedural correction path."""
    tick(c, now)
    row = _one(c, """SELECT v.* FROM commitments k JOIN tokens v ON k.token=v.id
        WHERE k.term=? AND k.user_id=? AND k.request_id=? AND k.state='consumed'""",
               term_id, who, request_id)
    _check(row, "No matching exercise to correct.")
    t = _term(c, term_id)
    if row["invalidated"] is not None or _holding(c, who):
        # Never displace a later independently earned veto or manufacture a second copy.
        state = "void"
    else:
        state = "committed" if t["state"] == "active" and t["ends"] > now else "available"
    c.execute("""UPDATE tokens SET state=?,spent=NULL,invalidated=CASE WHEN ?='void' THEN ? END
        WHERE id=?""", (state, state, now, row["id"]))
    c.execute("UPDATE commitments SET state=?,request_id=NULL WHERE term=? AND user_id=?",
              ("released" if state == "available" else state, term_id, who))
    _event(c, term_id, who, "exercise corrected", now, case=case_id, request=request_id, result=state)


def correct_award(c, term_id, who, now, case_id):
    tick(c, now)
    token = _one(c, "SELECT * FROM tokens WHERE source=? AND user_id=? AND invalidated IS NULL", term_id, who)
    _check(token, "No matching award to correct.")
    held = _one(c, "SELECT term,state FROM commitments WHERE token=? AND state IN ('held','committed')", token["id"])
    if held:
        c.execute("UPDATE commitments SET state='void' WHERE term=? AND user_id=?", (held["term"], who))
        if held["state"] == "held":
            _reopen(c, held["term"])
    c.execute("UPDATE tokens SET state='void',invalidated=? WHERE id=?", (now, token["id"]))
    _event(c, term_id, who, "award corrected", now, case=case_id, token=token["id"])


def create(c, who, circle, draft, now):
    tick(c, now)
    _limit(c, who, now)
    member = _member(c, circle, who)
    _check(member["active"] and member["role"] == "steward", "A current steward must open the draft.", 403)
    _check(not draft.starts or draft.starts >= now, "Choose a future start or start at activation.")
    _check((draft.starts or now) < draft.ends <= anniversary(now, MAX_YEARS),
           "Choose an end after the start and within five years.")
    _check(not _one(c, """SELECT 1 FROM terms WHERE circle_id=? AND state IN ('draft','proposed','ready')""",
                    circle), "Finish or cancel the existing proposal first.")
    version = _one(c, "SELECT COALESCE(MAX(version),0)+1 FROM terms WHERE circle_id=?", circle)[0]
    term = uid()
    expiry = min(now + PROPOSAL_DAYS*DAY, draft.starts + 1 if draft.starts else draft.ends)
    values = dict(id=term, circle_id=circle, version=version, created=now, expires=expiry,
                  state="draft", policy=json.dumps(_rules(draft)), **draft.model_dump())
    c.execute(f"INSERT INTO terms({','.join(values)}) VALUES({','.join('?' for _ in values)})",
              tuple(values.values()))
    _event(c, term, who, "draft", now, version=version)
    return term


def _roster(c, circle):
    return dict(c.execute("""SELECT user_id,name FROM memberships m JOIN users u ON m.user_id=u.id
        WHERE m.circle_id=? AND m.active ORDER BY user_id""", (circle,)))


def _snapshot(c, t):
    return _one(c, "SELECT * FROM term_snapshots WHERE term=? AND version=?", t["id"], t["version"])


def _held(c, t, roster):
    rows = c.execute("""SELECT k.user_id,k.token,v.state,v.flagged FROM commitments k JOIN tokens v
        ON k.token=v.id WHERE k.term=? AND k.state='held' ORDER BY k.user_id""", (t["id"],))
    held = {}
    for row in rows:
        _check(t["veto"] and row["user_id"] in roster and row["state"] == "held" and not row["flagged"],
               "A commitment is no longer available. Cancel or withdraw and review again.")
        held[row["user_id"]] = row["token"]
    return held


def _reopen(c, term):
    c.execute("UPDATE terms SET version=version+1,state='draft',original=0 WHERE id=? AND state IN ('draft','proposed','ready')", (term,))


def _finalize(c, t, who, now):
    roster = _roster(c, t["circle_id"])
    _check(len(roster) >= 3, "Invite at least three members including yourself before finalizing.")
    held = _held(c, t, roster)
    doc = json.dumps(dict(terms=dict(t), roster=roster, commitments=held), sort_keys=True)
    digest = hashlib.sha256(doc.encode()).hexdigest()
    c.execute("INSERT INTO term_snapshots VALUES(?,?,?,?,?)", (t["id"], t["version"], doc, digest, now))
    c.execute("UPDATE terms SET state='proposed',original=? WHERE id=?", (len(held), t["id"]))
    _notice(c, t["circle_id"], roster, f"Circle agreement v{t['version']} is ready for your review.", now)
    _event(c, t["id"], who, "finalized", now, digest=digest)


def _accept(c, t, who, late, now):
    snap = _snapshot(c, t)
    doc = json.loads(snap["document"])
    _check(late or who in doc["roster"], "Only a member of the final roster may accept.", 403)
    c.execute("INSERT INTO term_acceptances VALUES(?,?,?,?,?,?)",
              (t["id"], t["version"], who, now, snap["digest"], late))
    if late:
        c.execute("INSERT INTO participants(term,user_id,joined,late) VALUES(?,?,?,1)",
                  (t["id"], who, max(t["starts"], now)))
    elif _one(c, "SELECT COUNT(*) FROM term_acceptances WHERE term=? AND version=?",
              t["id"], t["version"])[0] == len(doc["roster"]):
        c.execute("UPDATE terms SET state='ready' WHERE id=?", (t["id"],))
    _event(c, t["id"], who, "admitted" if late else "accepted", now, digest=snap["digest"])


def _activate(c, t, who, now):
    term = t["id"]
    snap = _snapshot(c, t)
    doc = json.loads(snap["document"])
    _check(all(doc["terms"][k] == t[k] for k in t.keys() if k not in ("state", "original")),
           "The finalized terms changed. Review the agreement again.")
    roster = _roster(c, t["circle_id"])
    held = _held(c, t, roster)
    signed = {row[0] for row in c.execute("""SELECT user_id FROM term_acceptances
        WHERE term=? AND version=? AND digest=? AND NOT late""", (term, t["version"], snap["digest"]))}
    _check(signed == set(roster) == set(doc["roster"]) and held == doc["commitments"]
           and t["original"] == len(held), "Membership, signatures or commitments changed. Review again.")
    _check(not _one(c, "SELECT 1 FROM terms WHERE circle_id=? AND state='active'", t["circle_id"]),
           "The current agreement must end before another activates.")
    start = t["starts"] or now
    c.execute("UPDATE terms SET state='active',starts=?,activated=? WHERE id=?", (start, now, term))
    c.executemany("INSERT INTO participants(term,user_id,joined,late) VALUES(?,?,?,0)",
                  [(term, member, start) for member in roster])
    c.executemany("UPDATE tokens SET state='committed' WHERE id=?", [(token,) for token in held.values()])
    c.execute("UPDATE commitments SET state='committed' WHERE term=? AND state='held'", (term,))
    _event(c, term, who, "activated", now, digest=snap["digest"], start=start)
    _notice(c, t["circle_id"], roster, f"Circle agreement v{t['version']} has activated.", now)


def _terminate(c, t, who, now):
    c.execute("UPDATE participants SET terminate=? WHERE term=? AND user_id=?", (now, t["id"], who))
    _event(c, t["id"], who, "early end consent", now)
    outstanding = _one(c, """SELECT 1 FROM participants p JOIN memberships m ON m.user_id=p.user_id
        WHERE p.term=? AND m.circle_id=? AND m.active AND p.departed IS NULL AND p.terminate IS NULL""",
                       t["id"], t["circle_id"])
    if not outstanding:
        _close(c, t, "ended", now)


def _actions(c, t, who, m, now):
    allowed = []
    term = t["id"]
    if not m["active"]:
        return allowed
    steward = m["role"] == "steward"
    if t["state"] in PENDING and now < t["expires"]:
        if steward:
            allowed.append("cancel")
            if t["state"] == "draft":
                allowed.append("finalize")
            if t["state"] == "ready":
                allowed.append("activate")
        if t["state"] == "proposed" and not _one(c,
                "SELECT 1 FROM term_acceptances WHERE term=? AND version=? AND user_id=?", term, t["version"], who):
            allowed.append("accept")
        if t["veto"]:
            held = _one(c, "SELECT 1 FROM commitments WHERE term=? AND user_id=? AND state='held'", term, who)
            if held:
                allowed.append("withdraw")
            else:
                h = _holding(c, who)
                if h and h["state"] == "available" and not h["flagged"]:
                    allowed.append("commit")
                    if not _one(c, "SELECT 1 FROM term_declines WHERE term=? AND user_id=?", term, who):
                        allowed.append("decline")
    elif t["state"] == "active" and now < t["ends"]:
        p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term, who)
        if not p:
            allowed.append("join")
        elif p["departed"] is None:
            if p["terminate"] is None:
                allowed.append("terminate")
            if t["monthly"] and t["starts"] <= now:
                allowed.append("adjust")
    return allowed


def act(c, who, term_id, action, version, now):
    tick(c, now)
    if action in ("commit", "finalize", "accept", "join"):
        _limit(c, who, now)
    t = _term(c, term_id)
    m = _member(c, t["circle_id"], who)
    _check(m["active"], "Active circle membership required.", 403)
    _check(t["version"] == version, "This agreement has changed. Review the latest version.")
    _check(action in ACTIONS and action in _actions(c, t, who, m, now),
           "This action is unavailable. Check your role, commitment and the latest agreement.")
    if action == "finalize":
        _finalize(c, t, who, now)
    elif action in ("accept", "join"):
        _accept(c, t, who, action == "join", now)
    elif action == "activate":
        _activate(c, t, who, now)
    elif action == "cancel":
        _event(c, term_id, who, "cancel requested", now)
        _close(c, t, "cancelled", now)
    elif action == "terminate":
        _terminate(c, t, who, now)
    elif action == "decline":
        c.execute("INSERT INTO term_declines VALUES(?,?,?)", (term_id, who, now))
        _event(c, term_id, who, "declined", now)
    elif action == "withdraw":
        token = _one(c, "SELECT token FROM commitments WHERE term=? AND user_id=?", term_id, who)[0]
        _release(c, term_id, who, token, now)
        _reopen(c, term_id)
    elif action == "commit":
        token = _holding(c, who)["id"]
        c.execute("UPDATE tokens SET state='held' WHERE id=? AND state='available'", (token,))
        c.execute("""INSERT INTO commitments(term,user_id,token,state) VALUES(?,?,?,'held')
            ON CONFLICT(term,user_id) DO UPDATE SET token=excluded.token,state='held'""", (term_id, who, token))
        c.execute("DELETE FROM term_declines WHERE term=? AND user_id=?", (term_id, who))
        _reopen(c, term_id)
        _event(c, term_id, who, "held", now, token=token)
    return _term(c, term_id)["version"]


def adjust(c, who, term, data, now, protection):
    tick(c, now)
    _limit(c, who, now)
    t = _term(c, term)
    _check(t["version"] == data.version and eligible(c, term, who, now),
           "An active participating member is required.", 403)
    p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term, who)
    _check(data.period in _months(p["joined"], t["ends"]), "Choose a full UTC month of participation.")
    _check(data.amount < t["monthly"], "A reduction must be below your agreed monthly amount.")
    _check(not _one(c, "SELECT 1 FROM term_adjustments WHERE term=? AND user_id=? AND period=?",
                    term, who, data.period), "This month already has a request. Use a private case to challenge it.")
    key = uid()
    c.execute("""INSERT INTO term_adjustments VALUES(?,?,?,?,?,?,?,NULL,NULL,'pending')""",
              (key, term, who, data.period, data.amount, protection.encrypt(data.reason), now))
    _event(c, term, who, "adjustment requested", now, adjustment=key)
    reviewers = [r[0] for r in c.execute("""SELECT m.user_id FROM memberships m JOIN participants p
        ON p.user_id=m.user_id WHERE m.circle_id=? AND m.active AND m.role='steward'
        AND p.term=? AND p.departed IS NULL AND m.user_id!=?""", (t["circle_id"], term, who))]
    _notice(c, t["circle_id"], reviewers, "A private adjustment awaits independent review.", now)
    return key


def review_adjustment(c, who, term, action, data, now):
    tick(c, now)
    t = _term(c, term)
    _check(t["version"] == data.version and eligible(c, term, who, now)
           and _member(c, t["circle_id"], who)["role"] == "steward", "An independent steward is required.", 403)
    row = _one(c, """SELECT * FROM term_adjustments WHERE term=? AND id=? AND status='pending'
        AND user_id!=?""", term, data.adjustment, who)
    _check(row and action in ("approve", "deny"), "This adjustment is unavailable for review.", 403)
    status = "approved" if action == "approve" else "denied"
    c.execute("UPDATE term_adjustments SET reviewer=?,reviewed=?,status=? WHERE id=?",
              (who, now, status, row["id"]))
    _event(c, term, who, "adjustment reviewed", now, adjustment=row["id"], status=status)
    _notice(c, t["circle_id"], [row["user_id"]], "Your private adjustment has a decision.", now)


def _view(c, t, who, m, now, protection):
    term = t["id"]
    details = dict(t)
    details["synthetic"] = bool(_one(c, "SELECT 1 FROM settings WHERE key='synthetic_period' AND value=?", term))
    details["rules"] = json.loads(details.pop("policy"))
    snap = _snapshot(c, t)
    roster = json.loads(snap["document"])["roster"] if snap else _roster(c, t["circle_id"])
    p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term, who)
    _check(m["active"] or p, "Agreement not found.", 404)
    # Former members retain their record and settlement route, not the current roster.
    names = list(roster.values()) if m["active"] else [roster.get(who, "Your membership")]
    accepted, mine = _one(c, """SELECT COUNT(*),MAX(user_id=?) FROM term_acceptances
        WHERE term=? AND version=? AND NOT late""", who, term, t["version"])
    choice = _one(c, "SELECT state FROM commitments WHERE term=? AND user_id=?", term, who)
    declined = _one(c, "SELECT 1 FROM term_declines WHERE term=? AND user_id=?", term, who)
    counts = dict(c.execute("SELECT state,COUNT(*) FROM commitments WHERE term=? GROUP BY state", (term,)))
    exercisable = 0
    if t["state"] == "active" and t["starts"] <= now < t["ends"]:
        exercisable = _one(c, """SELECT COUNT(*) FROM commitments k JOIN tokens v ON k.token=v.id
            JOIN participants p ON p.term=k.term AND p.user_id=k.user_id
            JOIN memberships m ON m.user_id=p.user_id
            WHERE k.term=? AND m.circle_id=? AND m.active AND p.departed IS NULL
            AND k.state='committed' AND v.state='committed' AND NOT v.flagged""", term, t["circle_id"])[0]
    outcome = _one(c, "SELECT outcome FROM veto_evaluations WHERE term=? AND user_id=?", term, who)
    dues = _dues(c, t, p) if p else {}
    if outcome:
        progress = f"Participation review · {outcome[0]}."
    elif not p:
        progress = "A full calendar year of accepted participation is required."
    else:
        before = _one(c, """SELECT MAX(ends) FROM veto_evaluations WHERE user_id=?
            AND outcome IN ('earned','at capacity')""", who)[0]
        date = anniversary(max(p["joined"], before or 0))
        progress = (f"Earliest qualifying anniversary · {_date(date):%Y-%m-%d %H:%M UTC}. "
                    "Eligibility is evaluated at completion.")
        if p["departed"] is not None or date > t["ends"]:
            progress = "This period cannot provide a full new year of participation."
    if dues:
        complete = sum(item["paid"] >= item["due"] for item in dues.values())
        progress += f" Agreed amounts met or paused for {complete} of {len(dues)} full months."
    reviewer = m["role"] == "steward" and eligible(c, term, who, now)
    adjustments = []
    for row in c.execute("""SELECT a.*,u.name FROM term_adjustments a JOIN users u ON u.id=a.user_id
            WHERE a.term=? AND (a.user_id=? OR (? AND a.status='pending'))
            ORDER BY (a.status='pending') DESC,a.created LIMIT 100""", (term, who, reviewer)):
        adjustments.append(dict(id=row["id"], period=row["period"], amount=row["amount"], name=row["name"],
                                status=row["status"], reason=protection.decrypt(row["reason"]),
                                can_review=bool(reviewer and row["user_id"] != who and row["status"] == "pending")))
    details.update(roster=names, total=len(roster), accepted=accepted, my_acceptance=bool(mine or p),
                   my_participation=bool(p and p["departed"] is None),
                   my_choice="declined" if declined else (choice[0] if choice else None),
                   committed=t["original"] if snap else counts.get("held", 0),
                   unspent=counts.get("committed", 0) + counts.get("held", 0),
                   used=counts.get("consumed", 0), exercisable=exercisable,
                   actions=_actions(c, t, who, m, now), adjustments=adjustments, dues=dues, progress=progress)
    return details


def page(s, who, *, circle=None, term=None, number=1):
    from .support import current_view
    with current_view(s) as (c, now):
        if term:
            t = _term(c, term)
            circle = t["circle_id"]
        m = _member(c, circle, who)
        token = _holding(c, who)
        result = dict(mode=s.db.mode, now=now, active_member=bool(m["active"]),
                      circle_name=_one(c, "SELECT name FROM circles WHERE id=?", circle)[0],
                      holding="review" if token and token["flagged"] else (token["state"] if token else "none"))
        if term:
            result["term"] = _view(c, t, who, m, now, s.protection)
        else:
            rows = c.execute("""SELECT * FROM terms t WHERE circle_id=? AND (? OR EXISTS
                (SELECT 1 FROM participants p WHERE p.term=t.id AND p.user_id=?))
                ORDER BY version DESC LIMIT 11 OFFSET ?""", (circle, m["active"], who, (number-1)*10)).fetchall()
            result["terms"] = [_view(c, row, who, m, now, s.protection) for row in rows[:10]]
            result["more"] = len(rows) > 10
        return result


def add_routes(app, s, pay, auth, sensitive):
    r = APIRouter(prefix="/api")

    @r.get("/circles/{circle}/terms")
    def periods(circle: str, number: int = Query(1, alias="page", ge=1, le=100000), user=Depends(auth)):
        return page(s, user["id"], circle=circle, number=number)

    @r.get("/terms/{term}")
    def period(term: str, user=Depends(auth)):
        return page(s, user["id"], term=term)

    @r.post("/circles/{circle}/terms")
    def draft(circle: str, data: Draft, user=Depends(auth)):
        with s.db.transaction(True) as c:
            term = create(c, user["id"], circle, data, s.now())
            return dict(id=term, version=_term(c, term)["version"])

    @r.post("/terms/{term}/adjust")
    def adjustment(term: str, data: Adjustment, user=Depends(auth)):
        with s.db.transaction(True) as c:
            return dict(id=adjust(c, user["id"], term, data, s.now(), s.protection))

    def endpoint(action):
        dependency = sensitive if action in ("commit", "withdraw", "approve", "deny") else auth

        def change(term: str, data: Version, user=Depends(dependency)):
            with s.db.transaction(True) as c:
                version = act(c, user["id"], term, action, data.version, s.now())
                return dict(id=term, version=version)

        def review(term: str, data: Review, user=Depends(dependency)):
            with s.db.transaction(True) as c:
                review_adjustment(c, user["id"], term, action, data, s.now())
                return dict(id=term, version=data.version)

        return review if action in ("approve", "deny") else change

    for operation in (*ACTIONS, "approve", "deny"):
        r.add_api_route("/terms/{term}/" + operation, endpoint(operation), methods=["POST"], name="term_"+operation)
    app.include_router(r)
