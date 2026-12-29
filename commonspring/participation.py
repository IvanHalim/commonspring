"""Policy six consent, UTC obligations, scoped participation changes and owner statements.

All mutations run inside the caller's writer transaction. Eligibility and overdue
processing use the same receipt allocation, independent of recognition credits.
"""
import json
from datetime import datetime, timezone
from functools import lru_cache

from . import independent, terms
from .domain import uid
from .terms import DAY, _check, _event, _notice, _one


def _participant(c, t, who):
    return _one(c, "SELECT * FROM participants WHERE term=? AND user_id=?", t["id"], who)


def _controls(c, t):
    config = dict(_one(c, "SELECT * FROM participation_terms WHERE term=?", t["id"]))
    config["schedule"] = json.loads(config["schedule"])
    return config


def schedule(c,t):
    """The immutable schedule included in this agreement's accepted digest."""
    return _controls(c,t)["schedule"]


def budget(c, t, who):
    row = _one(c, """SELECT budget FROM exposure_acceptances WHERE term=? AND version=?
                     AND user_id=? ORDER BY id DESC LIMIT 1""", t["id"], t["version"], who)
    return row[0] if row else 0


def validate_exposure(t, exposure):
    if t["arrangement"] == "personal":
        _check(exposure is None or type(exposure) is int and exposure==0,
               "A personal agreement has no exposure budget.")
        return 0
    else:
        _check(type(exposure) is int and 0 < exposure <= 10**12,
               "Accept an explicit whole-rupiah exposure budget first.")
        return exposure


def accept(c, t, who, exposure, now):
    exposure = validate_exposure(t,exposure)
    c.execute("INSERT INTO exposure_acceptances(term,version,user_id,budget,at) VALUES(?,?,?,?,?)",
              (t["id"], t["version"], who, exposure, now))
    _event(c,t["id"],who,"budget accepted",now,version=t["version"],budget=exposure)


def present(c, t, who, now):
    """Includes members under a temporary restriction, never a departing owner."""
    return bool(t["state"] == "active" and t["starts"] <= now < t["ends"] and _one(c,
        """SELECT 1 FROM participants p JOIN memberships m USING(user_id)
        WHERE p.term=? AND m.circle_id=? AND p.user_id=? AND p.departed IS NULL
          AND p.exited IS NULL AND m.active""", t["id"],t["circle_id"],who))


def restricted(c,t,who):
    return bool(_one(c, """SELECT 1 FROM missed_episodes WHERE term=? AND user_id=?
        AND restricted IS NOT NULL AND resumed IS NULL""", t["id"],who))


def _pause(c,t,who):
    return _one(c, """SELECT * FROM relief_requests WHERE term=? AND user_id=? AND kind='funding'
                       AND started IS NOT NULL AND resumed IS NULL""", t["id"],who)


def _pause_pending(c,t,who):
    return bool(_one(c,"""SELECT 1 FROM relief_requests r JOIN cases k ON k.id=r.case_id
            WHERE term=? AND user_id=? AND kind='funding' AND stage NOT IN ('decided','closed')""",
            t["id"],who))


def funding(c,t,who,now):
    return terms.eligible(c,t["id"],who,now) and not _pause(c,t,who)


def can_deposit(c,t,who,now,amount=None):
    if not present(c,t,who,now):
        return False
    if not restricted(c,t,who):
        return True
    # During a restriction only an owner-authorized cure is in scope.
    rows = dues(c,t,_participant(c,t,who),now)
    deficit = sum(r["due"]-r["paid"]-r.get("pending",0) for r in rows.values()
                  if r["status"]=="overdue")
    return deficit>0 and (amount is None or amount<=deficit)


@lru_cache(maxsize=256)
def _instant(period):
    year, month = map(int, period.split("-"))
    return int(datetime(year,month,1,tzinfo=timezone.utc).timestamp())


@lru_cache(maxsize=256)
def _due(period):
    year, month = map(int, period.split("-"))
    return int(datetime(year+(month==12),month%12+1,1,tzinfo=timezone.utc).timestamp())


def _cutoff(t,p):
    return min(at for at in (t["ends"],t["ended"],p["departed"] if p else None) if at is not None)


def dues(c,t,p,now):
    """One FIFO application of confirmed gross deposits, oldest due through paid month.

    Recompute with source corrections and approved reductions. Wallet top-ups,
    recognition credits, unsettled receipts and prepayments for future months
    are deliberately absent. A restriction skips expectations until the next
    full month after explicit resumption.
    """
    if not t["monthly"]:
        return {}
    term, who = t["id"], p["user_id"]
    stop = _cutoff(t,p)
    adjusted = dict(c.execute("""SELECT period,amount FROM term_adjustments
        WHERE term=? AND user_id=? AND status='approved'""", (term,who)))
    waived = {r[0] for r in c.execute("""SELECT e.period FROM missed_episodes e JOIN incident_history h
        ON h.id=(SELECT max(id) FROM incident_history WHERE episode=e.id)
        WHERE e.term=? AND e.user_id=? AND h.status='excused'""", (term,who))}
    gaps = c.execute("""SELECT restricted,coalesce(resumed,?) FROM missed_episodes
                         WHERE term=? AND user_id=? AND restricted IS NOT NULL""", (stop,term,who)).fetchall()
    result = {}
    for period in terms._months(p["joined"],stop-1):
        start, due_at = _instant(period), _due(period)
        if any(due_at >= cut and start < resume for cut,resume in gaps):
            continue
        amount = 0 if period in waived else adjusted.get(period,t["monthly"])
        result[period] = dict(due=amount, paid=0, due_at=due_at, receipts=[])
    until = min(stop,now+1) if now is not None else stop
    for receipt,at,remaining in c.execute("""SELECT r.id,r.paid_at,s.remaining
        FROM term_receipts r JOIN source_contributions s ON s.id=r.id AND s.member=r.owner
        WHERE r.term=? AND r.owner=? AND r.paid_at>=? AND r.paid_at<?
        AND NOT EXISTS (SELECT 1 FROM topups WHERE id=r.id) ORDER BY r.paid_at,r.rowid""",
        (term,who,p["joined"],until)):
        for period,row in result.items():
            if not remaining or _instant(period)>at:
                break
            applied = min(remaining,row["due"]-row["paid"])
            if applied:
                row["paid"] += applied
                row["receipts"].append(dict(id=receipt,amount=applied))
                remaining -= applied
    # A submitted invoice still awaiting evidence is not proof of nonpayment.
    # Scope a pending collection to obligations that it could actually cover.
    # An old unconfirmed invoice must never mask every subsequent month.
    pending = c.execute("""SELECT i.created,i.amount FROM term_intents x JOIN intents i ON x.intent=i.id
        WHERE x.term=? AND i.owner=? AND i.kind='collection' AND i.sent IS NOT NULL
          AND i.state IN ('pending','uncertain','settling') AND NOT EXISTS
          (SELECT 1 FROM topups WHERE id=i.id) ORDER BY i.created,i.rowid""",(term,who))
    for created,amount in pending:
        for period,row in result.items():
            if not amount or _instant(period)>created:
                break
            promised = row.get("pending",0)
            matched = min(amount,row["due"]-row["paid"]-promised)
            if matched:
                row["pending"] = promised+matched
                amount -= matched
    for row in result.values():
        row["status"] = ("waived" if row["due"]==0 else "met" if row["paid"]>=row["due"]
                         else "scheduled" if now is None or row["due_at"]>now
                         else "awaiting provider" if row["paid"]+row.get("pending",0)>=row["due"]
                         else "overdue")
    return result


def _progress(c,t,p,now):
    if t["monthly"]:
        return [period for period,v in dues(c,t,p,now).items()
                if v["status"]=="met" and v["due_at"]<=now]
    return list(terms._months(p["joined"],min(_cutoff(t,p)-1,now)))


def months(c,t,who,now):
    p = _participant(c,t,who)
    return len(_progress(c,t,p,now)) if p else 0


def _tier(m,ceiling,s):
    return (ceiling if m>=s["full"] else ceiling//2 if m>=s["second"]
            else ceiling//4 if m>=s["first"] else 0)


def profile(c,t,who,now):
    config = _controls(c,t)
    p = _participant(c,t,who)
    s = config["schedule"]
    exposure = budget(c,t,who)
    ceiling = config["ceiling"] if t["arrangement"]!="personal" else 0
    qualified = _progress(c,t,p,now) if p else []
    start = p["joined"] if p else max(t["starts"],now)
    # An eligibility tier reached exactly at term expiry is not usable.
    possible = [_due(m) for m in terms._months(start,_cutoff(t,p)-1)]
    if p and t["monthly"]:
        possible = [v["due_at"] for v in dues(c,t,p,now).values() if v["due"]]
    thresholds = (s["first"],s["second"],s["full"])
    dates = {level: possible[level-1] for level in thresholds if level<=len(possible)}
    count = len(qualified)
    return dict(months=count, qualifying_months=qualified, limit=_tier(count,ceiling,s),
                ceiling=ceiling, basis="deposits" if t["monthly"] else "tenure", schedule=s,
                earliest=dates.get(s["first"]), achievable=_tier(len(possible),ceiling,s),
                next_date=next((max(now,d) for level,d in dates.items() if level>count),None),
                exposure=exposure, request_pct=config["request_pct"], rolling_pct=config["rolling_pct"],
                request_limit=exposure*config["request_pct"]//100,
                rolling_limit=exposure*config["rolling_pct"]//100)


def refer(c,t,who,kind,now,*,reason=None,adjustment=None):
    title = {"funding":"Funding pause requested.", "adjustment":"Monthly adjustment requested.",
             "exit":"Expedited exit requested.", "admission":"Private admission review."}[kind]
    case = independent.refer(c,t,who,title,now,urgent=kind=="exit")
    review = (now+_controls(c,t)["schedule"]["expedited_hours"]*3600 if kind=="exit"
              else now+7*DAY)
    c.execute("""INSERT INTO relief_requests(case_id,term,user_id,kind,reason,adjustment,review_at)
                 VALUES(?,?,?,?,?,?,?)""", (case,t["id"],who,kind,reason,adjustment,review))
    _event(c,t["id"],who,kind+" review",now,case=case)
    return case


def admission(c,t,who,now):
    # A reviewer can see only the minimum current outcome in the agreed period.
    if _one(c,"""SELECT 1 FROM current_incidents i JOIN cases k ON i.case_id=k.id
                 WHERE i.user_id=? AND i.term!=? AND i.at>? AND k.stage IN ('decided','closed')""",
             who,t["id"],now-schedule(c,t)["admission_days"]*DAY):
        refer(c,t,who,"admission",now)


def change(c,who,term,data,now,protection):
    terms.tick(c,now)
    t = terms._term(c,term)
    _check(t["policy_version"]==6 and data.version==t["version"] and present(c,t,who,now),
           "Only a current participant can change this agreement.",403)
    terms._limit(c,who,now)
    if isinstance(data,terms.Resume):
        _check(data.consent, "Consent is required to restart contributions.")
        _check(not _one(c,"SELECT 1 FROM missed_episodes WHERE term=? AND user_id=? AND resolved IS NULL",
                        term,who), "Resolve the outstanding deposit or request relief first.")
        resumed = c.execute("""UPDATE missed_episodes SET resumed=? WHERE term=? AND user_id=?
            AND restricted IS NOT NULL AND resumed IS NULL""",(now,term,who)).rowcount
        resumed += c.execute("""UPDATE relief_requests SET resumed=? WHERE term=? AND user_id=?
            AND kind='funding' AND started IS NOT NULL AND resumed IS NULL""",(now,term,who)).rowcount
        _check(resumed, "Nothing is paused.")
        _event(c,term,who,"resumption consent",now)
    elif isinstance(data,terms.Pause):
        _check(t["arrangement"]!="personal" and not _pause(c,t,who) and not _pause_pending(c,t,who),
               "Review the existing funding pause first.")
        return dict(id=refer(c,t,who,"funding",now,reason=protection.encrypt(data.reason)))
    else:
        _check(t["arrangement"]!="personal" and data.exposure and data.exposure>budget(c,t,who),
               "Accept a higher prospective exposure budget.")
        accept(c,t,who,data.exposure,now)
    return dict(id=term)


def _cut(c,t,who,now,kind,*,effective=None):
    from . import fair, support
    # A worker delay cannot reopen the voting window. Finish overdue ballots
    # before a social departure can trigger the legacy membership revocation.
    if kind=="exit":
        for n in c.execute("""SELECT n.* FROM needs n JOIN electorate e ON n.id=e.need
                WHERE n.term=? AND e.voter=? AND n.status='open' AND n.decision='voting'
                AND n.closes_at<=?""",(t["id"],who,now)).fetchall():
            support.close_vote(c,t,n,now)
    fair.cutoff(c,t,who,now,kind)
    if kind != "pause":
        c.execute("""UPDATE intents SET state='stale' WHERE owner=? AND kind='collection'
            AND sent IS NULL AND state IN ('draft','queued') AND id IN
            (SELECT intent FROM term_intents WHERE term=?)""",(who,t["id"]))
        c.execute("""UPDATE electorate SET revoked=1 WHERE voter=? AND need IN
            (SELECT id FROM needs WHERE term=? AND status='open' AND decision='voting'
            AND closes_at>?)""", (who,t["id"],effective if effective is not None else now))


def leave(c,t,who,basis,now,*,social=False):
    term = t["id"]
    p = _participant(c,t,who)
    _check(p and p["departed"] is None and p["exited"] is None, "Participation has already ended.")
    key = uid()
    rules = schedule(c,t)
    notice = rules["notice_days"]*DAY
    deadline = min(t["ends"],now+notice)
    if restricted(c,t,who):
        prior = _one(c,"""SELECT min(due_at) FROM missed_episodes
            WHERE term=? AND user_id=? AND resolved IS NULL""",term,who)[0]
        if prior:
            deadline = min(deadline,prior+rules["closure_day"]*DAY)
    case = None if basis=="ordinary" else refer(c,t,who,"exit",now)
    c.execute("INSERT INTO departures VALUES(?,?,?,?,?,?,?,NULL)",
              (key,term,who,basis,now,deadline,case))
    _cut(c,t,who,now,"exit")
    c.execute("UPDATE participants SET departed=? WHERE term=? AND user_id=?", (now,term,who))
    _event(c,term,who,"exit cutoff",now,deadline=deadline,request=key,social=social)
    _notice(c,t["circle_id"],[who],"Your exit is recorded. See your cutoff, settlement and appeal options.",now,term)
    if terms._member(c,t["circle_id"],who)["role"] == "steward":
        peers = [u for u, in c.execute("""SELECT user_id FROM memberships WHERE circle_id=?
                   AND user_id!=? AND active""",(t["circle_id"],who))]
        _notice(c,t["circle_id"],peers,"Review steward coverage and nominate a successor during notice.",now,term)
    return key


def _close(c,t,who,at,now,*,social):
    from . import money
    term = t["id"]
    if not c.execute("""UPDATE participants SET exited=?,departed=coalesce(departed,?)
            WHERE term=? AND user_id=? AND exited IS NULL""",(at,at,term,who)).rowcount:
        return
    c.execute("UPDATE allowances SET state='expired' WHERE term=? AND user_id=? AND state='available'",(term,who))
    money.close(c,term,now,who)
    if social:
        from .services import close_membership
        c.execute("UPDATE departures SET closed=? WHERE term=? AND user_id=?",(at,term,who))
        member = terms._member(c,t["circle_id"],who)
        # A new social invitation gives no financial rights in the old agreement.
        if member["active"] and not _one(c,"""SELECT 1 FROM term_events WHERE term=?
                AND user_id=? AND event='membership closed during notice'""",term,who):
            close_membership(c,t["circle_id"],who,now)
    _event(c,term,who,"participation closed",now,effective=at)
    _notice(c,t["circle_id"],[who],"Participation closed. See your private statement and recovery options.",now,term)


def _notice_day(c,t,e,day,amount,now,active,rules):
    key = uid()
    message = (f"Rp{amount:,} remains on your {e['period']} deposit, due "
               f"{terms._date(e['due_at']):%d %b %Y %H:%M} UTC. ")
    if not active:
        message += "Review your earlier obligation privately. Exit and settlement are separate."
    else:
        message += {
            rules["reminder_day"]:"Request a pause or leave at any time.",
            rules["followup_day"]:"Check the provider record or request relief.",
            rules["restrict_day"]:"Participation limited. Correct the record or seek independent review.",
            rules["inactive_day"]:f"Inactive. Resolve or seek relief by day {rules['closure_day']} to avoid closure.",
            rules["closure_day"]:"Participation closed. View settlement and recovery."
        }[day]
    c.execute("INSERT INTO notifications(id,user_id,circle_id,message,created_at,term_id) VALUES(?,?,?,?,?,?)",
              (key,e["user_id"],t["circle_id"],message,now,t["id"]))
    c.execute("INSERT INTO episode_notices VALUES(?,?,?)",(e["id"],day,key))
    c.execute("UPDATE missed_episodes SET stage=? WHERE id=?",(day,e["id"]))
    _event(c,t["id"],e["user_id"],"obligation notice",now,notice=key,episode=e["id"],day=day)


def _resolve(c,t,e,now):
    c.execute("UPDATE missed_episodes SET resolved=? WHERE id=?", (now,e["id"]))
    latest = _one(c,"SELECT status FROM incident_history WHERE episode=? ORDER BY id DESC LIMIT 1",e["id"])
    if latest and latest[0]=="incident":
        c.execute("INSERT INTO incident_history(episode,status,at) VALUES(?,'corrected',?)",(e["id"],now))
    _event(c,t["id"],e["user_id"],"obligation corrected",now,episode=e["id"])
    _notice(c,t["circle_id"],[e["user_id"]],
            "Earlier deposit notices have been corrected. Review your status and consent before resuming.",
            now,t["id"])


def _link_grants(c,t,who,rows,e,now):
    """Only the first still-required obligation strictly after an actual settlement."""
    for transfer, settled in c.execute("""SELECT f.transfer,f.settled FROM fair_settlements f
        JOIN payment_orders o ON o.id=f.transfer WHERE o.term=? AND o.owner=?
        AND EXISTS (SELECT 1 FROM allocations a WHERE a.transfer=o.id AND a.kind='grant')""",
        (t["id"],who)).fetchall():
        first = next((m for m,r in rows.items() if r["due"] and r["due_at"]>settled),None)
        link = _one(c,"SELECT episode FROM episode_grants WHERE transfer=? AND superseded IS NULL",transfer)
        if link and (not first or _one(c,"SELECT period FROM missed_episodes WHERE id=?",link[0])[0]!=first):
            c.execute("UPDATE episode_grants SET superseded=? WHERE transfer=? AND superseded IS NULL",
                      (now,transfer))
            link = None
        if e and first==e["period"] and not link:
            c.execute("INSERT INTO episode_grants VALUES(?,?,?,NULL)",(e["id"],transfer,now))
            _event(c,t["id"],who,"payment linked to obligation",now,episode=e["id"],transfer=transfer)


def _process(c,t,p,now):
    term, who = t["id"],p["user_id"]
    rows = dues(c,t,p,now)
    missing = next((m for m,r in rows.items() if r["status"]=="overdue"),None)
    # Provider uncertainty covers only the matching obligation. Do not clear
    # its history, permit a restart, or mask a different overdue month.
    e = None
    for prior in c.execute("""SELECT * FROM missed_episodes WHERE term=? AND user_id=?
            AND resolved IS NULL ORDER BY due_at""",(term,who)).fetchall():
        status = rows.get(prior["period"],{}).get("status")
        if status not in ("overdue","awaiting provider"):
            _resolve(c,t,prior,now)
        elif prior["case_id"] or (prior["period"]==missing and not e):
            e = prior
    if not missing:
        _link_grants(c,t,who,rows,e,now)
        return
    # Keep the exact due instant open to a simultaneous exit. The member can
    # already see that the obligation is due, but no episode exists on a tie.
    if missing and not e and rows[missing]["due_at"] < now:
        r = rows[missing]
        key = uid()
        c.execute("""INSERT INTO missed_episodes(id,term,user_id,period,due_at,opened,original)
                     VALUES(?,?,?,?,?,?,?)""",(key,term,who,missing,r["due_at"],now,r["due"]-r["paid"]))
        e = _one(c,"SELECT * FROM missed_episodes WHERE id=?",key)
        _event(c,term,who,"overdue",now,episode=key,period=missing,obligation=r)
    if not e:
        _link_grants(c,t,who,rows,None,now)
        return
    # An older provider reversal may move the clock. An existing referral
    # remains scoped to its original obligation, including any hardship relief.
    timeline = dict(e,period=missing,due_at=rows[missing]["due_at"])
    # A late worker replays each scheduled event once against current evidence.
    # The effective cutoff stops dues even when the recording time is later.
    rules = schedule(c,t)
    for day in (rules["reminder_day"],rules["followup_day"],rules["restrict_day"],
                rules["inactive_day"],rules["closure_day"]):
        at = timeline["due_at"]+day*DAY
        if e["stage"]>=day or now<at:
            continue
        active = at < _cutoff(t,p)
        if not active and day>rules["restrict_day"]:
            continue
        if day==rules["restrict_day"]:
            case = independent.refer(c,t,who,"Review of an unresolved scheduled contribution.",now)
            c.execute("UPDATE missed_episodes SET restricted=?,case_id=? WHERE id=?",
                      (at if active else None,case,e["id"]))
            if active:
                _cut(c,t,who,now,"restriction",effective=at)
                rows = dues(c,t,p,now)
            _event(c,term,who,"obligation review",now,case=case,episode=e["id"])
        if day==rules["closure_day"] and active:
            _cut(c,t,who,now,"exit")
            _close(c,t,who,at,now,social=False)
        _notice_day(c,t,timeline,day,rows[missing]["due"]-rows[missing]["paid"],now,active,rules)
    _link_grants(c,t,who,rows,e,now)


def tick(c,now):
    """Serialized with receipts, review decisions and dispatch by the caller."""
    for t in c.execute("""SELECT * FROM terms WHERE policy_version=6 AND state IN ('active','ended')
                          AND monthly>0 AND starts<=?""",(now,)).fetchall():
        for p in c.execute("SELECT * FROM participants WHERE term=?",(t["id"],)).fetchall():
            _process(c,t,p,now)
    for row in c.execute("""SELECT x.* FROM departures x JOIN terms t ON t.id=x.term
            WHERE x.closed IS NULL AND (x.deadline<=? OR t.state='ended')""",(now,)).fetchall():
        t = terms._term(c,row["term"])
        _close(c,t,row["user_id"],min(row["deadline"],t["ended"] or now),now,social=True)


def _notices(c,e):
    return [dict(r) for r in c.execute("""SELECT n.day,d.state,d.attempts,d.delivered FROM episode_notices n
        JOIN deliveries d ON d.id=n.notice WHERE n.episode=? ORDER BY n.day""",(e["id"],))]


def detail(c,case_id,protection,now):
    """Called only after the assigned external reviewer's case access is logged."""
    e = _one(c,"SELECT * FROM missed_episodes WHERE case_id=?",case_id)
    if e:
        t = terms._term(c,e["term"])
        row = dues(c,t,_participant(c,t,e["user_id"]),now).get(e["period"])
        shortfall = max(0,row["due"]-row["paid"]) if row else 0
        grants = [r[0] for r in c.execute("""SELECT transfer FROM episode_grants
            WHERE episode=? AND superseded IS NULL""",(e["id"],))]
        return dict(kind="missed",reason="Check actual duty, exceptions, notice and opportunity to respond.",
                    period=e["period"],due_at=e["due_at"],amount=row["due"] if row else 0,
                    shortfall=shortfall,notices=_notices(c,e),grants=grants,
                    remedies=["excused","unsubstantiated"]+(["incident"] if not e["resolved"] and row
                        and row["status"]=="overdue" else []))
    r = _one(c,"SELECT * FROM relief_requests WHERE case_id=?",case_id)
    if not r:
        return None
    result = dict(kind=r["kind"],reason="",period=None,amount=None,shortfall=None,notices=[],
                  review_at=r["review_at"],remedies=["allow_relief","decline_relief"])
    if r["kind"]=="adjustment":
        a = _one(c,"SELECT * FROM term_adjustments WHERE id=?",r["adjustment"])
        result.update(period=a["period"],amount=a["amount"],reason=protection.decrypt(a["reason"]))
    elif r["kind"]=="exit":
        result.update(reason=_one(c,"SELECT basis FROM departures WHERE case_id=?",case_id)[0])
    elif r["kind"]=="admission":
        days = schedule(c,terms._term(c,r["term"]))["admission_days"]
        count = _one(c,"""SELECT COUNT(*) FROM current_incidents i JOIN cases k ON k.id=i.case_id
            WHERE i.user_id=? AND i.term!=? AND i.at>? AND k.stage IN ('decided','closed')""",
            r["user_id"],r["term"],now-days*DAY)[0]
        result.update(reason=f"Current independently upheld incidents within {days} days total {count}. "
                      "Consider recovery and any corrections. No automatic exclusion.",remedies=["explanation"])
    elif r["reason"]:
        result.update(reason=protection.decrypt(r["reason"]))
    return result


def decide(c,case_id,round_number,who,remedy,note,now):
    """Apply a scoped external decision. Cases owns reviewer checks and appeal routing."""
    r = _one(c,"SELECT * FROM relief_requests WHERE case_id=?",case_id)
    e = _one(c,"SELECT * FROM missed_episodes WHERE case_id=?",case_id)
    if not r and not e:
        _check(remedy not in independent.RELIEF, "Choose a matching participation case.")
        return
    term, owner = (r or e)["term"], (r or e)["user_id"]
    t = terms._term(c,term)
    case = _one(c,"SELECT * FROM cases WHERE id=?",case_id)
    _check(owner!=who and case["round"]==round_number and case["stage"]=="reviewing"
           and independent.has_access(c,case,who,now), "Current independent assignment required.",403)
    if e:
        _process(c,t,_participant(c,t,owner),now)
        e = _one(c,"SELECT * FROM missed_episodes WHERE case_id=?",case_id)
        _check(remedy in ("incident","excused","unsubstantiated"), "Decide the contribution issue separately.")
        if remedy=="incident":
            row = dues(c,t,_participant(c,t,owner),now).get(e["period"])
            _check(e["resolved"] is None and row and row["status"]=="overdue",
                   "This amount is not an unresolved overdue obligation.")
            days = schedule(c,t)["response_days"]
            _check(any(n["delivered"] is not None and n["delivered"]<=now-days*DAY for n in _notices(c,e)),
                   f"Confirm delivery and allow {days} elapsed days for a response.")
            _check(not _one(c,"""SELECT 1 FROM term_adjustments WHERE term=? AND user_id=?
                AND period=? AND status='pending'""",term,owner,e["period"]),
                "Resolve the pending hardship review first.")
        c.execute("""INSERT INTO incident_history(episode,status,at,reviewer,reason,round)
            VALUES(?,?,?,?,?,?)""",(e["id"],remedy,now,who,note,round_number))
        if remedy=="excused":
            _process(c,t,_participant(c,t,owner),now)
    elif r["kind"]=="admission":
        _check(remedy=="explanation","Admission review allows only a private explanation.")
    else:
        _check(remedy in ("allow_relief","decline_relief"),"Choose an outcome for this relief request.")
        approved = remedy=="allow_relief"
        if r["kind"]=="adjustment":
            if not r["started"] or approved:
                c.execute("UPDATE term_adjustments SET status=?,reviewer=?,reviewed=? WHERE id=?",
                          ("approved" if approved else "denied",who,now,r["adjustment"]))
                if approved:
                    _process(c,t,_participant(c,t,owner),now)
        elif r["kind"]=="funding" and approved and r["started"] is None:
            _check(present(c,t,owner,now) and not _pause(c,t,owner),"No active funding to pause.")
            _cut(c,t,owner,now,"pause")
        elif r["kind"]=="exit" and approved:
            d = _one(c,"SELECT * FROM departures WHERE case_id=?",case_id)
            if d["closed"] is None:
                _close(c,t,owner,min(d["deadline"],now),now,social=True)
        if approved:
            c.execute("""UPDATE relief_requests SET started=coalesce(started,?),reviewer=?,
                review_at=CASE WHEN kind='funding' THEN ? ELSE review_at END WHERE case_id=?""",
                (now,who,min(t["ends"],now+schedule(c,t)["pause_review_days"]*DAY),case_id))
    _event(c,term,who,"independent decision",now,case=case_id,remedy=remedy,round=round_number)
    _notice(c,t["circle_id"],[owner],"Review your private decision, correction and appeal options.",now,term)


def _statement(c,t,who,release_at):
    from . import fair,money
    mine = money._funds(c,t,who)
    term = t["id"]
    retained = []
    for r in c.execute(f"""SELECT a.*, n.deadline, o.created AS ordered FROM allocations a
            LEFT JOIN needs n ON n.id=a.need LEFT JOIN payment_orders o ON o.id=a.transfer
            WHERE a.term=? AND a.owner=? AND a.state IN {money.HELD} ORDER BY a.created,a.id""",(term,who)):
        uncertain = r["state"] in ("submitted","uncertain")
        reason = ("Awaiting verified provider outcome" if uncertain else
                  "Finalized order awaiting payment or cancellation" if r["transfer"] else
                  "Tentative reservation released at exit")
        retained.append(dict(kind=r["kind"],amount=r["amount"],transfer=r["transfer"],need=r["need"],
                             state=r["state"],reason=reason,
                             deadline=None if uncertain else r["deadline"] or r["ordered"]+72*3600))
    gross,fees = _one(c,"SELECT coalesce(sum(amount),0),coalesce(sum(fee),0) FROM term_receipts WHERE term=? AND owner=?",
                      term,who)
    financed = _one(c,"""SELECT coalesce(-sum(amount),0) FROM ownership_entries
        WHERE term=? AND owner=? AND kind='grant'""",term,who)[0]
    return dict(gross=gross,fees=fees,owner_balance=mine["total"],available=mine["available"],
                releasable=mine["available"]+mine["committed_available"],retained=retained,release_at=release_at,
                financed=financed,received=fair.usage(c,t,who)["settled"],shortfall=mine["shortfall"])


def view(c,t,who,now,p):
    info = profile(c,t,who,now)
    info.update(state="offered",actions=[],paused=False,cutoff=None,deadline=None,episodes=[],statement=None,
                coverage=independent.covered(c,t,now) and (t["state"] not in terms.PENDING
                    or len(independent.settlement_signers(c,t,None,now))==2))
    if not p:
        return info
    term = t["id"]
    due = dues(c,t,p,now)
    departure = _one(c,"SELECT * FROM departures WHERE term=? AND user_id=?",term,who)
    pause = _pause(c,t,who)
    current = None
    for e in c.execute("""SELECT * FROM missed_episodes WHERE term=? AND user_id=?
                          ORDER BY (resolved IS NULL) DESC,opened DESC LIMIT 60""",(term,who)):
        r = due.get(e["period"])
        incident = bool(_one(c,"SELECT 1 FROM current_incidents WHERE id=?",e["id"]))
        info["episodes"].append(dict(case_id=e["case_id"],period=e["period"],due_at=e["due_at"],
            shortfall=max(0,r["due"]-r["paid"]) if r else 0,stage=e["stage"],resolved=e["resolved"],
            incident=incident,notices=_notices(c,e)))
        if e["resolved"] is None and (not current or e["case_id"]):
            current = e
    closed = p["exited"] is not None or t["state"]=="ended"
    state = "closed" if closed else "leaving" if departure else "active"
    deadline = departure["deadline"] if departure else None
    cutoff = p["departed"]
    if not departure and restricted(c,t,who):
        state = "closed" if closed else "awaiting consent"
        if current:
            if not closed:
                state = "inactive" if current["stage"]>=info["schedule"]["inactive_day"] else "limited"
            deadline = min(t["ended"] or t["ends"],current["due_at"]+info["schedule"]["closure_day"]*DAY)
            cutoff = current["restricted"]
    if present(c,t,who,now):
        if t["arrangement"]!="personal":
            if not pause and not _pause_pending(c,t,who):
                info["actions"].append("pause")
            info["actions"].append("exposure")
        if not current and (pause or state=="awaiting consent"):
            info["actions"].append("resume")
    release_at = p["exited"] or t["ended"] or deadline or min(t["ends"],now+info["schedule"]["notice_days"]*DAY)
    info.update(state=state,paused=bool(pause),cutoff=cutoff,deadline=deadline,
                pause_review_at=pause["review_at"] if pause else None,
                statement=_statement(c,t,who,release_at))
    return info
