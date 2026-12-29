"""Versioned agreements, explicit consent and one personal exemption per participating owner."""
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import Field, model_validator

from .db import require_current
from . import limits
from .domain import DomainError, uid
from .schemas import Model, Money, NonnegativeMoney

DAY = 86400
PROPOSAL_DAYS = 7
MAX_YEARS = 5
PENDING = ("draft", "proposed", "ready")
ACTIONS = ("finalize", "accept", "activate", "cancel", "join", "terminate")


class Schedule(Model):
    first: int = Field(default=3, strict=True, gt=0, le=60)
    second: int = Field(default=6, strict=True, gt=0, le=60)
    full: int = Field(default=9, strict=True, gt=0, le=60)
    notice_days: int = Field(default=14, strict=True, gt=0, le=14)
    expedited_hours: int = Field(default=72, strict=True, gt=0, le=72)
    reminder_day: int = Field(default=1, strict=True, gt=0, le=365)
    followup_day: int = Field(default=7, strict=True, gt=0, le=365)
    restrict_day: int = Field(default=14, strict=True, gt=0, le=365)
    inactive_day: int = Field(default=30, strict=True, gt=0, le=365)
    closure_day: int = Field(default=44, strict=True, gt=0, le=365)
    response_days: int = Field(default=7, strict=True, gt=0, le=365)
    pause_review_days: int = Field(default=30, strict=True, gt=0, le=365)
    admission_days: int = Field(default=365, strict=True, gt=0, le=365)
    offer_hours: int = Field(default=72, strict=True, gt=0, le=72)
    review_days: int = Field(default=14, strict=True, gt=0, le=14)
    review_pct: int = Field(default=10, strict=True, gt=0, le=10)
    repeat_days: int = Field(default=30, strict=True, ge=30, le=365)
    rolling_days: int = Field(default=30, strict=True, gt=0, le=365)

    @model_validator(mode="after")
    def ordered(self):
        if not self.first < self.second < self.full:
            raise ValueError("Choose ascending qualifying month thresholds.")
        if not self.reminder_day < self.followup_day < self.restrict_day < self.inactive_day < self.closure_day:
            raise ValueError("Choose ascending reminder, follow-up, restriction, inactivity and closure days.")
        return self


class Draft(Model):
    policy_version: int = Field(default=5, strict=True, ge=5, le=6)
    beneficiary_ceiling: Money = 400_000
    request_pct: int = Field(default=20, strict=True, ge=1, le=100)
    rolling_pct: int = Field(default=40, strict=True, ge=1, le=100)
    schedule: Schedule = Field(default_factory=Schedule)
    starts: int = Field(default=0, strict=True, ge=0, le=253402300799)
    ends: int = Field(strict=True, gt=0, le=253402300799)
    arrangement: Literal["shared", "personal", "hybrid"] = "shared"
    personal_pct: int | None = Field(default=None, strict=True, ge=0, le=100)
    reserve: NonnegativeMoney = 0
    monthly: NonnegativeMoney = 0
    grant_cap: Money = 1_000_000
    large_threshold: NonnegativeMoney = 0
    urgent: bool = Field(default=False, strict=True)
    cap: bool = Field(default=False, strict=True)
    cooldown: int = Field(default=14, strict=True, ge=1, le=90)
    voting_hours: int = Field(default=168, strict=True, ge=1, le=168)
    quorum_pct: int = Field(default=50, strict=True, ge=1, le=100)
    approval_pct: int = Field(default=75, strict=True, ge=51, le=100)
    opt_out_hours: int = Field(default=48, strict=True, ge=1, le=168)
    urgent_opt_out_hours: int = Field(default=12, strict=True, ge=1, le=168)

    @model_validator(mode="after")
    def valid_mix(self):
        if self.policy_version == 6:
            if self.request_pct > self.rolling_pct or self.approval_pct != 75:
                raise ValueError("Use 75% of all voters and a request cap within the rolling cap.")
            self.quorum_pct = 100
        elif self.model_fields_set.intersection({"beneficiary_ceiling","request_pct","rolling_pct","schedule"}):
            raise ValueError("Choose policy 6 to offer beneficiary and exposure limits.")
        if self.arrangement == "personal" and self.reserve:
            raise ValueError("Personal funds cannot have a collective reserve.")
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


class Consent(Version):
    exposure: NonnegativeMoney | None = None


class Pause(Version):
    reason: str = Field(min_length=5, max_length=500)


class Resume(Version):
    consent: bool = Field(strict=True)


class Adjustment(Version):
    period: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    amount: NonnegativeMoney
    reason: str = Field(min_length=5, max_length=500)


class Review(Version):
    adjustment: str = Field(min_length=1, max_length=64)


def _rules(d):
    """Persist the prose and numeric rules so a code update cannot change a prior offer."""
    rules = [
        "Only test funds are supported. The period starts empty. You keep your balance. There is no debt or automatic renewal.",
        f"An agreement deposit after evidenced collection charges is {d.personal_pct}% freely available (round down). The rest commits to this period in your name. Wallet top-ups remain free. The protected collective reserve is Rp{d.reserve:,}.",
        (f"Each full UTC month calls for Rp{d.monthly:,} confirmed gross deposits. Ask an independent steward privately for a reduction or pause." if d.monthly else "No monthly payment is due."),
        "An independent steward verifies a private statement or evidence and checks any urgent exception. Only the summary is shared. Recuse for conflicts. A private self-funded request needs no group vote.",
        "Gifts from available money are optional, including zero. You can change a pledge until funding is finalized. Grants create no obligation to repay.",
        f"One active community need per applicant, category and month. Append new evidence or challenge linkage privately. A rejected request waits {d.cooldown} days. Insufficient turnout has no cooldown." +
        (" Two ordinary requests per rolling 30 days. Independently verified emergencies may bypass this limit." if d.cap else " No overall frequency cap."),
    ]
    if d.policy_version == 6:
        s = d.schedule
        rules[5] = (f"One active community need per applicant, category and month. Append evidence or challenge linkage privately. A rejected request waits {d.cooldown} days." +
                    (" Two ordinary requests per rolling 30 days. Independently verified emergencies may bypass this limit." if d.cap else " No overall frequency cap."))
        rules[2] = (f"Deposit Rp{d.monthly:,} gross for each full UTC month by 00:00 UTC on the first day of the next month. Confirmed agreement receipts cover the oldest unpaid month through the receipt month. Excess and wallet top-ups cannot prepay future months. A reviewed reduction changes only the specified deposit."
                    if d.monthly else "No scheduled payments. Only full active UTC months count for tenure.")
        if d.arrangement != "personal":
            rules += [
                f"Accept your own IDR exposure budget separately. Each assessment is capped at {d.request_pct}%, all open assessments plus settled shares from the last {s.rolling_days} days at {d.rolling_pct}% and term exposure at 100%, rounded down. Only a verified return offsets settled usage. Increasing your budget requires your consent.",
                f"Request up to Rp{d.grant_cap:,} collectively. At verification, all active funding members except the applicant take the same whole-rupiah share, limited by the lowest available balance and remaining caps. A zero balance can block funding. No rounding extras, replacement charges or automatic gifts.",
                f"The applicant and conflicts cannot vote. At least 75% of all eligible voters at verification must vote yes, rounded up, with at least one yes. Abstentions and silence do not help. The vote lasts {d.voting_hours} hours." +
                (f" Allow 14 days from Rp{d.large_threshold:,}." if d.large_threshold else "") +
                (f" Verified urgent votes take 48 hours plus {d.urgent_opt_out_hours} hours for exemptions." if d.urgent else ""),
                f"A no vote or silence does not release a share. Opt out of your own share once per agreement during voting or up to {d.opt_out_hours} hours after ordinary voting. An approved funding pause stops tentative and new shares until explicit resumption. It changes neither deposits nor voting rights. Small groups may infer choices.",
                f"Everyone has the same collective ceiling of Rp{d.beneficiary_ceiling:,}. Count completed full UTC months with positive adjusted deposits fully met, or tenure if the agreement has no dues. The cumulative limits are zero initially, a quarter from {s.first} months, half from {s.second} and the full ceiling from {s.full}. Pending and paid grants count. You may never reach a tier in a short term.",
                f"From day one request independent urgent review for early access to the first tier, including during a restriction. A documented maximum and expiry apply. The same voting, spending and approval controls remain. Confirm the exact payout before {s.offer_hours} hours have elapsed or the earlier funding deadline. An unresolved internal review blocks an unsent payment for at most {s.review_days} days before safe cancellation.",
                f"Funding pauses have a review date within {s.pause_review_days} days. Only explicit consent can restart funding.",
                f"An outside reviewer checks requests reaching {s.review_pct}% of available commitments at opening, repeats within {s.repeat_days} days, material relationships, emergencies and documented concerns. Two eligible approvers other than the verifier and recipient sign. A majority can still collude. No future deposits are guaranteed. The circle bears the cost even if the recipient leaves immediately.",
            ]
        if d.monthly:
            rules.append(f"After a missed due date expect private reminders on days {s.reminder_day} and {s.followup_day}. Day {s.restrict_day} stops new exposure, future dues, ordinary collective applications and new ballots. Day {s.inactive_day} starts closure notice and day {s.closure_day} closes financial participation. Correct an error or request relief, then consent before restarting. A missed payment is never an automatic finding. A reviewer must check exceptions and allow at least {s.response_days} days after notice delivery for a response.")
        return rules + [
            f"On admission an assigned reviewer may privately consider current upheld incidents from the last {s.admission_days} days. No automatic exclusion, score or transfer of private hardship evidence applies.",
            "A rejected request does not unlock commitments. Appeal a private decision to a different reviewer. You may report concerns, seek hardship relief, leave and access your own available money regardless of earlier assistance or exemptions.",
            f"Leave at any time with {s.notice_days} days’ notice. Stop new exposure and future scheduled expectations at submission. Request independent expedited review within {s.expedited_hours} hours for hardship, emergency, safety, harassment or breach. No majority, fee, repayment or minimum stay applies.",
            "At exit or expiry we release unused funds to you, retaining only identified obligations. Finalized shares remain until settlement or safe cancellation. Uncertain transfers need provider evidence. Owner withdrawals require a verified destination and two signatures. If stewards are unavailable, two separate authorized reviewers may sign only for owner settlement.",
        ]
    if d.arrangement != "personal":
        rules += [
            f"At verification we freeze the amount (up to Rp{d.grant_cap:,}) and eligible funding members, including the applicant. Divide equally. Extra rupiah go first in member ID order. Never deduct above the baseline or available commitment. Missing amounts stay missing.",
            f"Except the applicant and conflicts, each eligible voter may change one vote for {d.voting_hours} hours. No early close. At least {d.quorum_pct}% must vote yes or no. Of those, at least {d.approval_pct}% and at least one must say yes. Abstentions and missing ballots count toward neither threshold.",
            (f"For amounts from Rp{d.large_threshold:,}, allow 14 days for an ordinary vote." if d.large_threshold else "All ordinary votes use the same period."),
            f"Voting no or missing the vote does not exempt you. You may opt out of your own positive assessment once in this contract, except on your own request. Authenticate during voting or within {d.opt_out_hours} hours after scheduled close. This cannot cancel anyone else’s support.",
            ("Verified urgent votes last 48 hours with a further " + str(d.urgent_opt_out_hours) + " hours to opt out." if d.urgent else "No accelerated vote is authorized."),
            "One exemption covers one of four requests or one of forty. It stays reserved until settlement or conclusive cancellation, cannot be banked or transferred, and stays spent after a return. Small groups may infer individual choices.",
            "Ten commitments of Rp100,000 provide Rp1,000,000. A Rp200,000 grant takes Rp20,000 each. One opt-out leaves Rp180,000 if the minimum allows it. The exempt member keeps Rp100,000 and the other nine keep Rp80,000 each.",
        ]
    return rules + [
        "After all windows close, confirm the exact amount at or above minimum. Gifts may cover a shortfall. Allow time for two independent non-recipient stewards to sign before funding expires. Confirmed payout charges must come from a funded sponsor. No member pays them.",
        "File a private dispute for a procedure or safety issue. Independent reviewers exclude parties and linked voters. Aim for two weekdays or four urgent hours. One appeal goes to a different reviewer. Filing does not stop the clock. A documented safety hold can stop payment.",
        "Everyone accepts this version. New participants accept separately for future requests. Leaving or suspension does not free commitments. Ask for an early release for hardship or agreed termination with independent review. Unanimous participant consent may end the term early.",
        "At expiry, cancel unsent support and release each unused balance to its owner. In-flight amounts wait for evidence. Withdrawal uses verified destination and two signatures without a hardship test. A new term requires fresh consent and commitment."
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


def _notice(c, circle, users, message, now, term):
    c.executemany("""INSERT INTO notifications(id,user_id,circle_id,message,created_at,term_id)
        VALUES(?,?,?,?,?,?)""", [(uid(), who, circle, message, now, term) for who in users])


def _limit(c, who, now):
    if _one(c, """SELECT 1 FROM term_events WHERE user_id=? AND at>?
        AND event IN ('draft','finalized','accepted','admitted','adjustment requested',
                      'funding review','budget accepted','resumption consent')
        LIMIT 1 OFFSET 119""", who, now-3600):
        raise DomainError("Too many agreement changes this hour. Please try later.", 429)


def eligible(c, term_id, who, now):
    return bool(_one(c, """SELECT 1 FROM participants p JOIN terms t ON p.term=t.id
        JOIN memberships m ON m.circle_id=t.circle_id AND m.user_id=p.user_id
        WHERE p.term=? AND p.user_id=? AND m.active AND p.departed IS NULL AND p.exited IS NULL
        AND t.policy_version IN (5,6) AND t.state='active' AND t.starts<=? AND ?<t.ends
        AND NOT EXISTS (SELECT 1 FROM missed_episodes e WHERE e.term=p.term AND e.user_id=p.user_id
                        AND e.restricted IS NOT NULL AND e.resumed IS NULL)""", term_id, who, now, now))


def _dues(c, t, p, now=None):
    if not t["monthly"]:
        return {}
    if t["policy_version"] == 6:
        from . import participation
        return participation.dues(c, t, p, now)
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


def resolve_allowance(c, need_id, paid, now):
    for row in c.execute("""SELECT a.*,t.ends,t.state AS lifecycle,p.exited FROM allowances a
            JOIN terms t ON t.id=a.term JOIN participants p USING(term,user_id)
            WHERE a.need=? AND a.state='reserved_for_request'""", (need_id,)).fetchall():
        active = row["lifecycle"] == "active" and now < row["ends"] and row["exited"] is None
        state = "spent" if paid else "available" if active else "expired"
        c.execute("UPDATE allowances SET state=?,need=? WHERE term=? AND user_id=?",
                  (state, need_id if paid else None, row["term"], row["user_id"]))
        _event(c, row["term"], row["user_id"], "allowance "+state, now, request=need_id)


def _close(c, t, state, now):
    term = t["id"]
    actual = min(t["ends"], now)
    c.execute("UPDATE terms SET state=?,ended=? WHERE id=?", (state, actual, term))
    _event(c, term, None, state, now, effective=actual)
    if state == "ended":
        from . import money
        c.execute("UPDATE allowances SET state='expired' WHERE term=? AND state='available'", (term,))
        c.execute("UPDATE exit_requests SET status='expired' WHERE term=? AND status='pending'", (term,))
        money.close(c, term, now)
        members = [r[0] for r in c.execute("SELECT user_id FROM participants WHERE term=?", (term,))]
        _notice(c, t["circle_id"], members, "Agreement ended. Review your released funds and any remaining holds.", now, term)


def tick(c, now):
    """Process a bounded batch. Wall-clock checks independently bar late use."""
    require_current(c)
    from . import participation
    participation.tick(c, now)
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
    from . import participation
    t = _one(c, """SELECT t.* FROM participants p JOIN terms t ON t.id=p.term
        WHERE t.circle_id=? AND p.user_id=? AND p.departed IS NULL AND t.state='active'
        AND t.policy_version=6 AND t.ends>?""", circle_id, who, now)
    if t:
        participation.leave(c, t, who, "ordinary", now, social=True)
    for term, in c.execute("""SELECT d.term FROM departures d JOIN terms t ON d.term=t.id
            WHERE t.circle_id=? AND d.user_id=? AND d.closed IS NULL""",(circle_id,who)).fetchall():
        _event(c,term,who,"membership closed during notice",now)
    c.execute("""UPDATE participants SET departed=? WHERE user_id=? AND departed IS NULL
        AND term IN (SELECT id FROM terms WHERE circle_id=? AND state='active' AND ends>?)""",
              (now, who, circle_id, now))


def create(c, who, circle, draft, now):
    tick(c, now)
    _limit(c, who, now)
    limits.check_term(c, circle, draft)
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
                  state="draft", policy=json.dumps(_rules(draft)),
                  **draft.model_dump(exclude={"beneficiary_ceiling","request_pct","rolling_pct","schedule"}))
    c.execute(f"INSERT INTO terms({','.join(values)}) VALUES({','.join('?' for _ in values)})",
              tuple(values.values()))
    if draft.policy_version == 6:
        c.execute("INSERT INTO participation_terms VALUES(?,?,?,?,?)",
                  (term,draft.beneficiary_ceiling,draft.request_pct,draft.rolling_pct,draft.schedule.model_dump_json()))
    _event(c, term, who, "draft", now, version=version)
    return term


def _roster(c, circle):
    return dict(c.execute("""SELECT user_id,name FROM memberships m JOIN users u ON m.user_id=u.id
        WHERE m.circle_id=? AND m.active ORDER BY user_id""", (circle,)))


def _snapshot(c, t):
    return _one(c, "SELECT * FROM term_snapshots WHERE term=? AND version=?", t["id"], t["version"])


def _finalize(c, t, who, now):
    roster = _roster(c, t["circle_id"])
    _check(len(roster) >= 3, "Invite at least three members including yourself before finalizing.")
    limits.check_roster(c, len(roster))
    proposal = dict(terms=dict(t), roster=roster)
    if t["policy_version"] == 6:
        proposal["controls"] = dict(_one(c, "SELECT * FROM participation_terms WHERE term=?", t["id"]))
    doc = json.dumps(proposal, sort_keys=True)
    digest = hashlib.sha256(doc.encode()).hexdigest()
    c.execute("INSERT INTO term_snapshots VALUES(?,?,?,?,?)", (t["id"], t["version"], doc, digest, now))
    c.execute("UPDATE terms SET state='proposed' WHERE id=?", (t["id"],))
    _notice(c, t["circle_id"], roster, f"Circle agreement v{t['version']} is ready for your review.", now, t["id"])
    _event(c, t["id"], who, "finalized", now, digest=digest)


def _accept(c, t, who, late, now, exposure):
    snap = _snapshot(c, t)
    doc = json.loads(snap["document"])
    _check(late or who in doc["roster"], "Only a member of the final roster may accept.", 403)
    if t["policy_version"] == 6:
        from . import participation
        participation.validate_exposure(t,exposure)
    else:
        _check(exposure is None, "An exposure budget needs a policy 6 agreement.")
    if late:
        limits.check_roster(c, _one(c, "SELECT COUNT(*) FROM participants WHERE term=?", t["id"])[0]+1)
    c.execute("INSERT INTO term_acceptances VALUES(?,?,?,?,?,?)",
              (t["id"], t["version"], who, now, snap["digest"], late))
    if t["policy_version"] == 6:
        participation.accept(c, t, who, exposure, now)
    if late:
        c.execute("INSERT INTO participants(term,user_id,joined,late) VALUES(?,?,?,1)",
                  (t["id"], who, max(t["starts"], now)))
        if t["policy_version"] == 6:
            participation.admission(c, t, who, now)
    elif _one(c, "SELECT COUNT(*) FROM term_acceptances WHERE term=? AND version=?",
              t["id"], t["version"])[0] == len(doc["roster"]):
        c.execute("UPDATE terms SET state='ready' WHERE id=?", (t["id"],))
    _event(c, t["id"], who, "admitted" if late else "accepted", now, digest=snap["digest"])


def _activate(c, t, who, now):
    term = t["id"]
    snap = _snapshot(c, t)
    doc = json.loads(snap["document"])
    if t["policy_version"] == 6:
        from . import independent, participation
        _check(doc["controls"] == dict(_one(c,"SELECT * FROM participation_terms WHERE term=?",term)),
               "Review the current controls again.")
        _check(independent.covered(c,t,now), "Independent primary or backup and appeal review coverage required.")
        _check(len(independent.settlement_signers(c,t,None,now)) == 2,
               "Two separate settlement authorizers must be available before activation.")
    _check(all(doc["terms"][k] == t[k] for k in t.keys() if k != "state"),
           "The finalized terms changed. Review the agreement again.")
    roster = _roster(c, t["circle_id"])
    limits.check_roster(c, len(roster))
    signed = {row[0] for row in c.execute("""SELECT user_id FROM term_acceptances
        WHERE term=? AND version=? AND digest=? AND NOT late""", (term, t["version"], snap["digest"]))}
    _check(signed == set(roster) == set(doc["roster"]), "Membership or signatures changed. Review again.")
    _check(not _one(c, "SELECT 1 FROM terms WHERE circle_id=? AND state='active'", t["circle_id"]),
           "The current agreement must end before another activates.")
    start = t["starts"] or now
    c.execute("UPDATE terms SET state='active',starts=?,activated=? WHERE id=?", (start, now, term))
    c.executemany("INSERT INTO participants(term,user_id,joined,late) VALUES(?,?,?,0)",
                  [(term, member, start) for member in roster])
    if t["policy_version"] == 6:
        for member in roster:
            participation.admission(c, t, member, now)
    _event(c, term, who, "activated", now, digest=snap["digest"], start=start)
    _notice(c, t["circle_id"], roster, f"Circle agreement v{t['version']} has activated.", now, t["id"])


def _terminate(c, t, who, now):
    c.execute("UPDATE participants SET terminate=? WHERE term=? AND user_id=?", (now, t["id"], who))
    _event(c, t["id"], who, "early end consent", now)
    outstanding = _one(c, """SELECT 1 FROM participants p JOIN memberships m ON m.user_id=p.user_id
        WHERE p.term=? AND m.circle_id=? AND m.active AND p.departed IS NULL AND p.exited IS NULL AND p.terminate IS NULL""",
                       t["id"], t["circle_id"])
    if not outstanding:
        _close(c, t, "ended", now)


def _actions(c, t, who, m, now):
    allowed = []
    term = t["id"]
    if t["policy_version"] not in (5,6):
        return allowed
    if t["state"] == "active" and now < t["ends"] and _one(c, """SELECT 1 FROM participants
        WHERE user_id=? AND term=? AND exited IS NULL AND (departed IS NULL OR ?=5)
        AND NOT EXISTS(SELECT 1 FROM exit_requests WHERE user_id=? AND term=? AND status='pending')""",
          who, term, t["policy_version"], who, term):
        allowed.append("exit")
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
    elif t["state"] == "active" and now < t["ends"]:
        p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term, who)
        if not p:
            allowed.append("join")
        elif p["departed"] is None and p["exited"] is None:
            if p["terminate"] is None:
                allowed.append("terminate")
            if t["monthly"] and t["starts"] <= now:
                allowed.append("adjust")
    return allowed


def act(c, who, term_id, action, version, now, exposure=None):
    tick(c, now)
    if action in ("finalize", "accept", "join"):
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
        _accept(c, t, who, action == "join", now, exposure)
    elif action == "activate":
        _activate(c, t, who, now)
    elif action == "cancel":
        _event(c, term_id, who, "cancel requested", now)
        _close(c, t, "cancelled", now)
    elif action == "terminate":
        _terminate(c, t, who, now)
    return _term(c, term_id)["version"]


def adjust(c, who, term, data, now, protection):
    tick(c, now)
    _limit(c, who, now)
    t = _term(c, term)
    from . import participation
    _check(t["version"] == data.version and (eligible(c, term, who, now) or
           t["policy_version"] == 6 and participation.present(c,t,who,now)),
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
    if t["policy_version"] == 6:
        participation.refer(c,t,who,"adjustment",now,adjustment=key)
        return key
    reviewers = [r[0] for r in c.execute("""SELECT m.user_id FROM memberships m JOIN participants p
        ON p.user_id=m.user_id WHERE m.circle_id=? AND m.active AND m.role='steward'
        AND p.term=? AND p.departed IS NULL AND p.exited IS NULL AND m.user_id!=?""", (t["circle_id"], term, who))]
    _notice(c, t["circle_id"], reviewers, "A private adjustment awaits independent review.", now, t["id"])
    return key


def review_adjustment(c, who, term, action, data, now):
    tick(c, now)
    t = _term(c, term)
    _check(t["policy_version"] == 5 and t["version"] == data.version and eligible(c, term, who, now)
           and _member(c, t["circle_id"], who)["role"] == "steward", "An independent steward is required.", 403)
    row = _one(c, """SELECT * FROM term_adjustments WHERE term=? AND id=? AND status='pending'
        AND user_id!=?""", term, data.adjustment, who)
    _check(row and action in ("approve", "deny"), "This adjustment is unavailable for review.", 403)
    status = "approved" if action == "approve" else "denied"
    c.execute("UPDATE term_adjustments SET reviewer=?,reviewed=?,status=? WHERE id=?",
              (who, now, status, row["id"]))
    _event(c, term, who, "adjustment reviewed", now, adjustment=row["id"], status=status)
    _notice(c, t["circle_id"], [row["user_id"]], "Your private adjustment has a decision.", now, t["id"])


def _view(c, t, who, m, now, protection):
    term = t["id"]
    details = dict(t)
    details["archived"] = t["policy_version"] == 4
    details["rules"] = json.loads(details.pop("policy"))
    snap = _snapshot(c, t)
    roster = json.loads(snap["document"])["roster"] if snap else _roster(c, t["circle_id"])
    p = _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", term, who)
    _check(m["active"] or p, "Agreement not found.", 404)
    # Former members retain their record and settlement route, not the current roster.
    former = t["policy_version"]==6 and p and p["exited"] is not None
    names = list(roster.values()) if m["active"] and not former else [roster.get(who, "Your membership")]
    accepted, mine = _one(c, """SELECT COUNT(*),MAX(user_id=?) FROM term_acceptances
        WHERE term=? AND version=? AND NOT late""", who, term, t["version"])
    right = _one(c, "SELECT state,need FROM allowances WHERE term=? AND user_id=?", term, who)
    dues = _dues(c, t, p, now) if p else {}
    reviewer = t["policy_version"] == 5 and m["role"] == "steward" and eligible(c, term, who, now)
    adjustments = []
    for row in c.execute("""SELECT a.*,u.name FROM term_adjustments a JOIN users u ON u.id=a.user_id
            WHERE a.term=? AND (a.user_id=? OR (? AND a.status='pending'))
            ORDER BY (a.status='pending') DESC,a.created LIMIT 100""", (term, who, reviewer)):
        adjustments.append(dict(id=row["id"], period=row["period"], amount=row["amount"], name=row["name"],
                                status=row["status"], reason=protection.decrypt(row["reason"]),
                                can_review=bool(reviewer and row["user_id"] != who and row["status"] == "pending")))
    details.update(roster=names, total=len(roster), accepted=accepted, my_acceptance=bool(mine or p),
                   my_participation=bool(p and p["departed"] is None and p["exited"] is None),
                   allowance=right["state"] if right else None, reserved_for=right["need"] if right else None,
                   actions=_actions(c, t, who, m, now), adjustments=adjustments, dues=dues,
                   exits=[dict(id=r["id"], name=r["name"], basis=r["basis"], status=r["status"],
                               can_review=bool(reviewer and who!=r["user_id"] and r["status"]=="pending"))
                          for r in c.execute("""SELECT x.*,u.name FROM exit_requests x JOIN users u ON u.id=x.user_id
                              WHERE term=? AND (user_id=? OR (? AND status='pending')) ORDER BY requested DESC LIMIT 100""",
                                             (term,who,reviewer))])
    if t["policy_version"] == 6:
        from . import fair, participation
        details["participation"] = participation.view(c,t,who,now,p)
        details["participation"].update(fair.usage(c,t,who))
    return details


def page(s, who, *, circle=None, term=None, number=1):
    from .support import current_view
    with current_view(s) as (c, now):
        if term:
            t = _term(c, term)
            circle = t["circle_id"]
        m = _member(c, circle, who)
        result = dict(mode=s.db.mode, now=now, active_member=bool(m["active"]),
                      circle_name=_one(c, "SELECT name FROM circles WHERE id=?", circle)[0],
                      limits=dict(limits.preset(c)))
        if term:
            result["term"] = _view(c, t, who, m, now, s.protection)
        else:
            rows = c.execute("""SELECT * FROM terms t WHERE circle_id=? AND (? OR EXISTS
                (SELECT 1 FROM participants p WHERE p.term=t.id AND p.user_id=?))
                ORDER BY version DESC LIMIT 11 OFFSET ?""", (circle, m["active"], who, (number-1)*10)).fetchall()
            result["terms"] = [_view(c, row, who, m, now, s.protection) for row in rows[:10]]
            result["more"] = len(rows) > 10
        return result


class ExitRequest(Version):
    basis: Literal["ordinary","hardship","emergency","harassment","safety","breach","agreed termination"]


class ExitReview(Version):
    exit_id: str = Field(min_length=1,max_length=64)
    approve: bool = Field(strict=True)


def exit_action(c, who, term, data, now):
    from . import money, support
    support.tick(c,now)
    t = _term(c,term)
    _check(t["state"] == "active" and t["version"] == data.version and now < t["ends"],
           "Review the current active agreement.")
    m = _member(c,t["circle_id"],who)
    if isinstance(data,ExitRequest):
        _check("exit" in _actions(c,t,who,m,now), "An eligible participant with no pending exit is required.")
        if t["policy_version"] == 6:
            from . import participation
            _check(data.basis!="agreed termination", "Choose ordinary or expedited exit.")
            return participation.leave(c,t,who,data.basis,now)
        _check(data.basis in ("hardship","agreed termination"), "Use the accepted departure procedure.")
        key = uid()
        c.execute("INSERT INTO exit_requests VALUES(?,?,?,?,'pending',?,NULL,NULL)",
                  (key,term,who,data.basis,now))
        _event(c,term,who,"exit requested",now,request=key)
        reviewers = [r[0] for r in c.execute("""SELECT user_id FROM memberships
            WHERE circle_id=? AND role='steward' AND active AND user_id!=?""", (t["circle_id"],who))
                     if eligible(c,term,r[0],now)]
        _notice(c,t["circle_id"],reviewers,"An early exit needs independent review.",now,term)
        return key
    key = data.exit_id
    x = _one(c,"SELECT * FROM exit_requests WHERE id=? AND term=? AND status='pending'",key,term)
    _check(x and x["user_id"] != who and m["role"] == "steward" and eligible(c,term,who,now),
           "A different participating steward must review a pending exit.",403)
    owner = x["user_id"]
    status = "approved" if data.approve else "denied"
    c.execute("UPDATE exit_requests SET reviewer=?,reviewed=?,status=? WHERE id=?", (who,now,status,key))
    if data.approve:
        support.depart(c,t["circle_id"],owner,now)
        c.execute("UPDATE participants SET exited=?,departed=COALESCE(departed,?) WHERE term=? AND user_id=?",
                  (now,now,term,owner))
        c.execute("UPDATE allowances SET state='expired' WHERE term=? AND user_id=? AND state='available'",
                  (term,owner))
        money.close(c,term,now,owner)
    _event(c,term,who,"exit "+status,now,request=key)
    _notice(c,t["circle_id"],[owner],"Your exit review is complete. Check your balance and outstanding holds.",now,term)
    return key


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

    @r.post("/terms/{term}/pause")
    def pause(term: str, data: Pause, user=Depends(auth)):
        from . import participation
        with s.db.transaction(True) as c:
            return participation.change(c, user["id"], term, data, s.now(), s.protection)

    @r.post("/terms/{term}/resume")
    def resume(term: str, data: Resume, user=Depends(sensitive)):
        from . import participation
        with s.db.transaction(True) as c:
            return participation.change(c, user["id"], term, data, s.now(), s.protection)

    @r.post("/terms/{term}/exposure")
    def increase(term: str, data: Consent, user=Depends(sensitive)):
        from . import participation
        with s.db.transaction(True) as c:
            return participation.change(c, user["id"], term, data, s.now(), s.protection)

    @r.post("/terms/{term}/exit")
    def exit_request(term: str, data: ExitRequest, user=Depends(sensitive)):
        with s.db.transaction(True) as c:
            return dict(id=exit_action(c,user["id"],term,data,s.now()))

    @r.post("/terms/{term}/review-exit")
    def exit_review(term: str, data: ExitReview, user=Depends(sensitive)):
        with s.db.transaction(True) as c:
            return dict(id=exit_action(c,user["id"],term,data,s.now()))

    def endpoint(action):
        dependency = sensitive if action in ("approve", "deny") else auth

        def change(term: str, data: Consent, user=Depends(dependency)):
            with s.db.transaction(True) as c:
                version = act(c, user["id"], term, action, data.version, s.now(), exposure=data.exposure)
                return dict(id=term, version=version)

        def review(term: str, data: Review, user=Depends(dependency)):
            with s.db.transaction(True) as c:
                review_adjustment(c, user["id"], term, action, data, s.now())
                return dict(id=term, version=data.version)

        return review if action in ("approve", "deny") else change

    for operation in (*ACTIONS, "approve", "deny"):
        r.add_api_route("/terms/{term}/" + operation, endpoint(operation), methods=["POST"], name="term_"+operation)
    app.include_router(r)
