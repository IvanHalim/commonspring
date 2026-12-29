"""Agreement support. Each command reads its policy and authority under a write lock."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import Field

from . import terms, money, limits, fair, independent
from .db import require_current
from .domain import DomainError, uid
from .schemas import Model, Money, NonnegativeMoney, Vote, Empty

DAY = 86400
# Policy v5 rolling preset. New presets require a new policy version.
FREQUENCY = (2, 30 * DAY)
ACTIVE = ("open", "finalized", "submitted", "uncertain")


class Application(Model):
    category: Literal["Housing", "Health", "Livelihood", "Education", "Essentials", "Other"]
    period: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    summary: str = Field(min_length=10, max_length=500)
    evidence: str = Field(min_length=10, max_length=3000)
    target: Money
    minimum: Money
    own: NonnegativeMoney = 0
    grant_amount: NonnegativeMoney = 0
    deadline: int = Field(strict=True, gt=0, lt=253402300800)
    urgent: bool = Field(default=False, strict=True)
    draft: bool = Field(default=False, strict=True)
    reference: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{8,100}$")


class Preview(Model):
    target: Money
    minimum: Money
    own: NonnegativeMoney = 0
    grant_amount: NonnegativeMoney


class Reason(Model):
    reason: str = Field(min_length=10, max_length=500)


class Verification(Reason):
    result: Literal["verify", "more", "deny", "recuse"]


class Evidence(Model):
    body: str = Field(min_length=10, max_length=3000)


def check(condition, msg, status=409):
    if not condition:
        raise DomainError(msg, status)


def get_term(c, key):
    row = c.execute("SELECT * FROM terms WHERE id=?", (key,)).fetchone()
    check(row, "Agreement unavailable.", 404)
    return row


def get(c, key):
    n = c.execute("SELECT * FROM needs WHERE id=?", (key,)).fetchone()
    check(n, "Request unavailable.", 404)
    return n


def reviewing(c, key, who):
    return bool(c.execute("""SELECT 1 FROM cases WHERE link_kind='need' AND link_id=? AND reviewer=?
                          AND stage NOT IN ('closed','escalated')""", (key, who)).fetchone())


def participant(c, t, who):
    return c.execute("""SELECT m.role FROM participants p JOIN memberships m ON m.user_id=p.user_id
        WHERE m.circle_id=? AND p.term=? AND p.user_id=? AND m.active AND p.departed IS NULL AND p.exited IS NULL""",
                     (t["circle_id"], t["id"], who)).fetchone()


def event(c, key, actor, name, now, details=""):
    c.execute("INSERT INTO need_events(need,actor,event,details,created_at) VALUES(?,?,?,?,?)",
              (key, actor, name, details, now))


def notify(c, n, users, name, now, message):
    for user in set(users):
        if c.execute("INSERT OR IGNORE INTO support_notices VALUES(?,?,?)", (n["id"], user, name)).rowcount:
            c.execute("""INSERT INTO notifications(id,user_id,circle_id,message,created_at,term_id,need_id)
                SELECT ?,?,circle_id,?,?,id,? FROM terms WHERE id=?""", (uid(), user, message, now, n["id"], n["term"]))


def reviewers(c, n):
    return {r[0] for r in c.execute("""SELECT p.user_id FROM participants p JOIN terms t ON t.id=p.term
        JOIN memberships m ON m.user_id=p.user_id AND m.circle_id=t.circle_id
        WHERE p.term=? AND m.active AND p.departed IS NULL AND p.exited IS NULL AND m.role='steward' AND m.user_id!=?
        AND NOT EXISTS(SELECT 1 FROM missed_episodes e WHERE e.term=t.id AND e.user_id=m.user_id
            AND e.restricted IS NOT NULL AND e.resumed IS NULL)
        AND NOT EXISTS(SELECT 1 FROM need_events WHERE actor=m.user_id AND need=? AND event='recuse')""",
                                    (n["term"], n["applicant"], n["id"]))}


def cap_until(c, t, who, now):
    if t["cap"]:
        count, span = FREQUENCY
        row = c.execute("""SELECT n.submitted FROM needs n JOIN terms t ON t.id=n.term
            WHERE n.applicant=? AND n.ordinary=1 AND n.submitted>? AND t.circle_id=?
            ORDER BY n.submitted DESC LIMIT 1 OFFSET ?""", (who, now-span, t["circle_id"], count-1)).fetchone()
        if row:
            return row[0]+span


def utc(when):
    return datetime.fromtimestamp(when, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def timeline(t, n, now):
    if n["urgent"] and t["urgent"]:
        hours, extra = 48, t["urgent_opt_out_hours"]
    else:
        large = t["large_threshold"] and n["grant_amount"] >= t["large_threshold"]
        hours, extra = 336 if large else t["voting_hours"], t["opt_out_hours"]
    return now + 3600*hours, now + 3600*(hours+extra)


def check_deadline(t, n, now):
    check(now < n["deadline"] <= t["ends"], "Choose a future funding deadline within this period.")
    if n["grant_amount"]:
        check(timeline(t, n, now)[1] + 3600 <= n["deadline"],
              "Allow the full vote and opt-out windows plus at least one hour to authorize payment.")


def evidence(s, c, n, body, now):
    c.execute("INSERT INTO evidence VALUES(?,?,?,?)", (uid(), n["id"], s.protection.encrypt(body), now))
    event(c, n["id"], n["applicant"], "evidence", now)


def can_apply(c, t, who, now, urgent, grant):
    if t["policy_version"] == 6 and (urgent or not grant):
        from .participation import present
        return present(c, t, who, now)
    return terms.eligible(c, t["id"], who, now)


def preview(s, who, term_id, data):
    with current_view(s) as (c, now):
        t = get_term(c, term_id)
        check(t["policy_version"] == 6 and terms.eligible(c, term_id, who, now), "Participation required.", 403)
        check(t["arrangement"] != "personal" and data.grant_amount <= t["grant_cap"]
              and data.minimum <= data.target and data.grant_amount+data.own <= data.target,
              "Check the minimum, target and sources.", 400)
        limits.check_request(c, data.target)
        proposed = dict(data.model_dump(), id=None, applicant=who, urgent=False, term=term_id)
        return fair.plan(c, t, proposed, now)[0]


def open_need(s, who, term_id, data):
    with s.db.transaction(True) as c:
        now = s.now()
        tick(c, now)
        t = get_term(c, term_id)
        if data.reference:
            digest = hashlib.sha256((term_id+data.model_dump_json()).encode()).hexdigest()
            old = c.execute("SELECT need,digest FROM application_commands WHERE member=? AND reference=?",
                            (who, data.reference)).fetchone()
            if old:
                check(old["digest"] == digest, "This reference already identifies a different application.")
                return {"id": old["need"]}
        check(can_apply(c, t, who, now, data.urgent, data.grant_amount), "An active participant must apply.", 403)
        s._limit(c, "needs", "applicant", who, now, 20)
        limits.check_request(c, data.target)
        check(data.minimum <= data.target and data.own + data.grant_amount <= data.target,
              "Check the requested total, minimum and funding sources.", 400)
        check(data.grant_amount <= t["grant_cap"], "The grant exceeds the accepted limit.")
        if t["policy_version"] == 5 and t["arrangement"] == "shared" and data.own != data.target:
            check(data.grant_amount == data.target, "Shared aid requires a grant for the full amount.")
        if t["arrangement"] == "personal":
            check(not data.grant_amount, "Personal balances cannot fund a grant.")
        private = data.target == data.own
        subject = (term_id, who, data.category, data.period, private)
        c.execute("INSERT OR IGNORE INTO subjects VALUES(?,?,?,?,?,?)", (uid(), *subject))
        group = c.execute("""SELECT id FROM subjects WHERE term=? AND applicant=? AND category=?
                             AND period=? AND private=?""", subject).fetchone()[0]
        key = uid()
        c.execute("""INSERT INTO needs(id,term,subject,applicant,category,period,summary,target,minimum,own,
            grant_amount,private,urgent,deadline,created_at,decision) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (key, term_id, group, who, data.category, data.period, data.summary, data.target, data.minimum,
                   data.own, data.grant_amount, private, data.urgent, data.deadline, now,
                   "pending" if data.grant_amount else "none"))
        n = get(c, key)
        check_deadline(t, n, now)
        evidence(s, c, n, data.evidence, now)
        if data.reference:
            c.execute("INSERT INTO application_commands VALUES(?,?,?,?)", (who, data.reference, key, digest))
        if not data.draft:
            submit(c, t, n, now)
        return {"id": key}


def submit(c, t, n, now):
    check(n["status"] == "draft", "Already submitted.")
    check_deadline(t, n, now)
    key, who = n["id"], n["applicant"]
    prior = None
    if not n["private"]:
        previous = c.execute("""SELECT * FROM needs WHERE subject=? AND submitted IS NOT NULL
            ORDER BY submitted DESC,rowid DESC LIMIT 1""", (n["subject"],)).fetchone()
        if previous:
            prior = previous["id"]
            check(previous["status"] not in ACTIVE, "This expense already has an active case. Add evidence there.")
            check(not c.execute("""SELECT 1 FROM needs WHERE subject=? AND
                     status IN ('paid','reversed')""", (n["subject"],)).fetchone(),
                  "Already funded for this expense. Challenge a mistaken link through private review.")
            cooldown = c.execute("SELECT MAX(cooldown_until) FROM needs WHERE subject=? AND decision='rejected'",
                                 (n["subject"],)).fetchone()[0]
            if cooldown and cooldown > now:
                raise DomainError(f"Unchanged request eligible {utc(cooldown)}. Submit new evidence in a private appeal.", 409)
        until = cap_until(c, t, who, now)
        if until and not n["urgent"]:
            raise DomainError(f"Ordinary support available {utc(until)}. A new emergency may request private review.", 429)
    c.execute("UPDATE needs SET status='open',prior=?,submitted=?,ordinary=? WHERE id=?",
              (prior, now, int(not n["private"] and not n["urgent"]), key))
    if t["policy_version"] == 6 and n["grant_amount"]:
        if not n["urgent"]:
            check(fair.profile(c, t, who, now)["remaining"] > 0,
                  "No ordinary allowance remains. Request emergency review or separate voluntary help.")
        independent.opened(c, t, get(c, key), now, money._pool(c, t)["available"])
    elif n["own"]:
        money.reserve_own(c, get(c, key), now)
    event(c, key, who, "submitted", now)
    notify(c, n, reviewers(c, n), "verify", now, "A request needs private evidence review.")


def tally(c, key):
    counts = dict(yes=0, no=0, abstain=0, electorate=0)
    if c.execute("SELECT 1 FROM fair_plans WHERE need=?", (key,)).fetchone():
        counts.update(invalidated=0, did_not_vote=0)
        for choice, revoked, invalid in c.execute(
                "SELECT choice,revoked,invalid_case FROM electorate WHERE need=?", (key,)):
            counts["electorate"] += 1
            counts["did_not_vote" if not choice else "invalidated" if revoked or invalid else choice] += 1
        return counts
    for choice, count in c.execute("""SELECT CASE WHEN invalid_case IS NULL THEN choice END,count(*)
        FROM electorate WHERE need=? GROUP BY 1""", (key,)):
        if choice:
            counts[choice] = count
        counts["electorate"] += count
    counts["did_not_vote"] = counts["electorate"] - sum(counts[x] for x in ("yes","no","abstain"))
    return counts


def open_vote(c, t, n, now):
    key = n["id"]
    closes, until = timeline(t, n, now)
    if t["policy_version"] == 6:
        money.reserve_grant(c, n, now)
    else:
        c.execute("""INSERT INTO electorate(need,voter) SELECT ?,p.user_id FROM participants p
            JOIN memberships m ON m.user_id=p.user_id AND m.circle_id=?
            WHERE p.term=? AND p.departed IS NULL AND p.exited IS NULL AND m.active AND p.user_id!=?
            AND NOT EXISTS (SELECT 1 FROM need_events WHERE actor=p.user_id AND event='recuse' AND need=?)
            AND NOT EXISTS (SELECT 1 FROM cases WHERE link_kind='need' AND link_id=? AND reviewer=p.user_id
                            AND stage NOT IN ('closed','escalated'))""", (key,t["circle_id"],n["term"],n["applicant"],key,key))
        check(tally(c, key)["electorate"] >= 2, "At least two independent voters are needed.")
    digest = c.execute("SELECT digest FROM term_snapshots WHERE term=? AND version=?",
                       (t["id"],t["version"])).fetchone()[0]
    c.execute("INSERT INTO vote_openings VALUES(?,?,?,?,?,?,?,'sponsor')",
              (key,now,digest,n["grant_amount"],closes,until,n["deadline"]))
    c.execute("UPDATE needs SET decision='voting',closes_at=?,opt_out_until=? WHERE id=?", (closes,until,key))
    if t["policy_version"] == 5:
        money.reserve_grant(c, get(c,key), now)
    c.executemany("INSERT INTO reminders VALUES(?,?,?,?)", [
        (key,"vote",max((now+closes)//2,closes-DAY),closes),
        (key,"opt-out",max((closes+until)//2,until-12*3600),until),
        (key,"funding",(until+n["deadline"])//2,n["deadline"])])


def verify(c, t, n, who, data, now, protection):
    key = n["id"]
    check(who in reviewers(c, n) and not reviewing(c, key, who), "An independent steward must review.", 403)
    if t["policy_version"] == 6 and n["verification"] == "verified":
        check(data.result == "verify" and not fair.verifier_valid(c, t, n, now),
              "Only a disqualified verifier can be replaced.")
        check(not c.execute("""SELECT 1 FROM order_signatures a JOIN payment_orders o ON o.id=a.transfer
            WHERE o.need=? AND a.signer=?""", (key, who)).fetchone(), "Payment approvers cannot verify.")
        event(c, key, who, "verify", now, protection.encrypt(data.reason))
        c.execute("UPDATE needs SET verifier=?,reason=? WHERE id=?", (who, protection.encrypt(data.reason), key))
        return
    check(n["verification"] in ("pending", "more"), "Verification is already final.")
    reason = protection.encrypt(data.reason)
    event(c, key, who, data.result, now, reason)
    if data.result == "recuse":
        c.execute("UPDATE electorate SET revoked=1 WHERE need=? AND voter=?", (key, who))
        independent.review_triggered(c, n, now)
        return
    if data.result == "verify":
        check_deadline(t, n, now)
        if n["grant_amount"]:
            open_vote(c, t, n, now)
        c.execute("UPDATE needs SET verification='verified',reason=?,verifier=? WHERE id=?", (reason, who, key))
        if not n["private"]:
            recipients = [r[0] for r in c.execute("""SELECT p.user_id FROM participants p JOIN memberships m
                ON m.user_id=p.user_id WHERE p.term=? AND m.circle_id=? AND m.active AND p.departed IS NULL AND p.exited IS NULL""",
                                                   (n["term"], t["circle_id"]))]
            notify(c, n, recipients, "published", now, "A verified support request is open.")
    elif data.result == "more":
        c.execute("UPDATE needs SET verification='more',reason=?,verifier=? WHERE id=?", (reason, who, key))
    else:
        c.execute("UPDATE needs SET verification='denied',status='denied',reason=?,verifier=? WHERE id=?",
                  (reason, who, key))
        money.release(c, n, now)
    notify(c, n, [n["applicant"]], data.result, now, "Your private verification status changed.")


def lose_component(c, n, now):
    can_continue = n["minimum"] <= n["target"] - n["grant_amount"]
    money.release(c, n, now, shared_only=can_continue)
    if not can_continue:
        c.execute("UPDATE needs SET status='insufficient' WHERE id=?", (n["id"],))


def outcome(electorate, yes, no, quorum_pct=50, approval_pct=75):
    decisive = yes + no
    if not decisive or decisive*100 < quorum_pct*electorate:
        return "expired_no_quorum"
    return "approved" if yes and yes*100 >= approval_pct*decisive else "rejected"


def audience(c, key):
    return [r[0] for r in c.execute("SELECT owner FROM assessments WHERE need=?", (key,))]


def close_vote(c, t, n, now):
    key = n["id"]
    check(n["decision"] == "voting" and now >= n["closes_at"], "Wait for the published voting deadline.")
    v = tally(c, key)
    if t["policy_version"] == 6:
        result = "approved" if v["electorate"] and v["yes"] >= fair.required(v["electorate"]) else "rejected"
    else:
        result = outcome(v["electorate"], v["yes"], v["no"], t["quorum_pct"], t["approval_pct"])
    cooldown = n["closes_at"] + t["cooldown"]*DAY if result == "rejected" else None
    if result == "approved" and now < n["opt_out_until"]:
        result = "provisional"
    c.execute("UPDATE needs SET decision=?,cooldown_until=? WHERE id=?", (result,cooldown,key))
    if result in ("rejected","expired_no_quorum"):
        lose_component(c, n, now)
    event(c, key, None, result, now)
    notify(c, n, audience(c,key), result, now, "Vote result — " + result.replace("_"," ") + ". Review funding dates.")


def can_opt_out(c, n, who, now):
    return (who != n["applicant"] and n["status"] == "open" and n["decision"] in ("voting","provisional")
            and now < n["opt_out_until"] and terms.eligible(c, n["term"], who, now)
            and bool(c.execute("""SELECT 1 FROM allowances a JOIN allocations x ON x.term=a.term AND x.owner=a.user_id
                WHERE a.user_id=? AND a.state='available' AND x.need=? AND x.kind='grant' AND x.state='reserved'""",
                                (who, n["id"])).fetchone()))


def opt_out(c, n, who, now):
    key = n["id"]
    check(can_opt_out(c,n,who,now), "A current positive assessment and an unused allowance are required.", 403)
    money.exempt(c,n,who,now)
    check(c.execute("""UPDATE allowances SET state='reserved_for_request',need=?
          WHERE term=? AND user_id=? AND state='available'""", (key,n["term"],who)).rowcount,
          "This allowance is already in use.")
    event(c,key,who,"personal exemption",now)
    notify(c,n,[who],"personal exemption",now,"Your personal share is exempt while this request is pending.")


def expire(c, n, now, status="expired"):
    money.release(c, n, now)
    c.execute("""UPDATE needs SET status=?,decision=CASE WHEN decision IN ('voting','pending','provisional')
        THEN 'expired' ELSE decision END WHERE id=?""", (status, n["id"]))
    event(c, n["id"], None, status, now)
    notify(c,n,[n["applicant"]],status,now,"Your request closed. Check the release of any reserved funds.")


def depart(c, circle, who, now):
    for n in c.execute("""SELECT n.* FROM needs n JOIN terms t ON n.term=t.id WHERE t.circle_id=?
                          AND n.applicant=? AND n.status IN ('draft','open')""", (circle, who)).fetchall():
        require_current(c)
        expire(c, n, now, "cancelled")


def advance(c, t, n, now):
    if n["status"] not in ("open", "draft"):
        return
    if t["state"] != "active" or now >= t["ends"]:
        expire(c,n,now)
        return
    if n["decision"] == "voting" and now >= n["closes_at"]:
        close_vote(c,t,n,now)
        n = get(c,n["id"])
    if n["decision"] == "provisional" and now >= n["opt_out_until"]:
        c.execute("UPDATE needs SET decision='approved' WHERE id=?", (n["id"],))
        event(c,n["id"],None,"approved",now)
        notify(c,n,audience(c,n["id"]),"approved",now,"Final decision recorded. Review funding and any shortfall.")
    if n["status"] in ("open","draft") and now >= n["deadline"]:
        expire(c,n,now)


def tick(c, now):
    require_current(c)
    terms.tick(c, now)
    independent.tick(c, now)
    money.tick(c, now)
    rows = c.execute("""SELECT * FROM needs WHERE id IN (
        SELECT id FROM needs WHERE status IN ('draft','open') AND deadline<=? UNION ALL
        SELECT id FROM needs WHERE decision='voting' AND status='open' AND closes_at<=? UNION ALL
        SELECT id FROM needs WHERE decision='provisional' AND status='open' AND opt_out_until<=? UNION ALL
        SELECT n.id FROM term_cleanup t CROSS JOIN needs n ON n.term=t.term WHERE n.status IN ('open','draft')
        LIMIT 100)""", (now, now, now)).fetchall()
    for n in rows:
        advance(c, get_term(c, n["term"]), n, now)
    fair.tick(c, now)
    c.execute("""DELETE FROM term_cleanup WHERE term IN (SELECT term FROM term_cleanup t WHERE NOT EXISTS
                 (SELECT 1 FROM needs WHERE term=t.term AND status IN ('open','draft','finalized')) LIMIT 100)""")


def step(s, who, key, action, data=None):
    with s.db.transaction(True) as c:
        now = s.now()
        tick(c, now)
        n = get(c, key)
        t = get_term(c, n["term"])
        advance(c, t, n, now)
        n = get(c,key)
        check(terms.eligible(c, t["id"], who, now) or (who == n["applicant"] and
              can_apply(c, t, who, now, n["urgent"], n["grant_amount"])), "Active participation required.", 403)
        s._limit(c, "need_events", "actor", who, now, 120)
        mine = n["applicant"] == who
        check(mine or (not n["private"] and n["verification"] == "verified") or
              (n["submitted"] is not None and who in reviewers(c, n)), "Request unavailable.", 404)
        if action == "opt-out" and c.execute("""SELECT 1 FROM allowances
                WHERE need=? AND user_id=?""", (key, who)).fetchone():
            return {"id": key, "decision": n["decision"], "status": n["status"]}
        if action == "submit" and mine:
            submit(c, t, n, now)
        elif action == "cancel" and mine and n["status"] in ("draft", "open"):
            expire(c, n, now, "cancelled")
        elif action == "close" and n["closes_at"] and now >= n["closes_at"]:
            pass  # advance() already applied the fixed outcome, including a decisive rejection.
        elif action == "evidence" and mine:
            evidence(s, c, n, data.body, now)
            if n["verification"] == "verified":
                independent.review_triggered(c, n, now)
            if n["verification"] == "more":
                c.execute("UPDATE needs SET verification='pending' WHERE id=?", (key,))
            notify(c, n, reviewers(c, n) if n["status"] == "open" else [], "update", now,
                   "There is additional evidence on a private request.")
        else:
            replacement = t["policy_version"] == 6 and action == "verify" and n["status"] == "finalized"
            check((n["status"] == "open" or replacement) and now < n["deadline"], "This request is no longer open.")
            if action == "verify":
                verify(c, t, n, who, data, now, s.protection)
            elif action == "vote":
                check(n["decision"] == "voting" and now < n["closes_at"] and not reviewing(c, key, who)
                      and (t["policy_version"] == 5 or not independent.conflicted(c, n, who)),
                      "This vote is closed or you have a review conflict.")
                check(c.execute("""UPDATE electorate SET choice=? WHERE need=? AND voter=? AND revoked=0
                    AND invalid_case IS NULL""", (data.choice, key, who)).rowcount, "Outside this electorate.", 403)
                event(c, key, who, "vote", now, data.choice)
            elif action == "close":
                raise DomainError("Wait for the published voting deadline.",409)
            elif action == "opt-out":
                opt_out(c,n,who,now)
            else:
                raise DomainError("This action is unavailable.", 403)
        row = get(c, key)
        return {"id": key, "decision": row["decision"], "status": row["status"]}


def allowed_evidence(c, n, who):
    if get_term(c, n["term"])["policy_version"] == 6:
        return who == n["applicant"] or (n["submitted"] is not None and who in reviewers(c, n))
    if n["applicant"] == who or (n["submitted"] is not None and who in reviewers(c, n)):
        return True
    return bool(c.execute("""SELECT 1 FROM cases k JOIN memberships m ON m.circle_id=k.circle_id
        AND m.user_id=k.reviewer JOIN reviewers v ON v.circle_id=k.circle_id AND v.user_id=m.user_id
        WHERE k.link_kind='need' AND k.link_id=? AND k.reviewer=? AND m.active AND m.role='member'
        AND k.stage IN ('assigned','reviewing','decided')
        AND EXISTS(SELECT 1 FROM participants p WHERE p.term=? AND p.user_id=k.reviewer
                   AND p.departed IS NULL AND p.exited IS NULL)
        AND NOT EXISTS(SELECT 1 FROM case_conflicts WHERE case_id=k.id AND user_id=?)""",
                          (n["id"], who, n["term"], who)).fetchone())


def read_evidence(s, who, key):
    with s.db.transaction(True) as c:
        n = get(c, key)
        t = get_term(c, n["term"])
        if t["policy_version"] == 6:
            now = s.now()
            check(who == n["applicant"] or (n["submitted"] is not None and who in reviewers(c, n)
                  and terms.eligible(c, t["id"], who, now)) or independent.readable(c, n, who, now),
                  "Evidence unavailable.", 404)
        else:
            check(allowed_evidence(c, n, who), "Evidence unavailable.", 404)
        return {"items": [dict(body=s.protection.decrypt(r[0]), created_at=r[1]) for r in c.execute(
            "SELECT body,created_at FROM evidence WHERE need=? ORDER BY created_at DESC,rowid DESC LIMIT 50", (key,))]}


def project(c, n, who, now, protection):
    item = {k: n[k] for k in ("id", "category", "period", "summary", "target", "minimum", "own",
            "grant_amount", "deadline", "decision", "verification", "status", "held", "private",
            "urgent", "closes_at", "opt_out_until", "cooldown_until", "prior", "submitted")}
    ballot = c.execute("SELECT * FROM electorate WHERE need=? AND voter=?", (n["id"], who)).fetchone()
    read = allowed_evidence(c, n, who)
    item.update(mine=who == n["applicant"], can_read=read, reason=protection.private_text(n["reason"]) if read else "",
                can_verify=n["status"] == "open" and n["verification"] in ("pending", "more")
                and who in reviewers(c, n) and not reviewing(c, n["id"], who),
                eligible=bool(ballot and not ballot["revoked"] and not ballot["invalid_case"]
                              and not reviewing(c, n["id"], who)), choice=ballot["choice"] if ballot else None,
                can_opt_out=can_opt_out(c, n, who, now), fee_payer="sponsor", member_fee=0,
                opted_out=bool(c.execute("SELECT 1 FROM allowances WHERE need=? AND user_id=?", (n["id"],who)).fetchone()),
                funding_count=c.execute("SELECT count(*) FROM assessments WHERE need=?", (n["id"],)).fetchone()[0],
                breakdown=money.breakdown(c, n, who), **tally(c, n["id"]))
    t = get_term(c, n["term"])
    if t["policy_version"] == 6:
        active = terms.eligible(c, t["id"], who, now)
        if not active or independent.conflicted(c, n, who):
            item.update(can_verify=False, eligible=False)
        if not active:
            item["breakdown"]["can_pledge"] = False
        if item["mine"] and n["grant_amount"]:
            old = fair.latest(c, n["id"])
            response = c.execute("SELECT accepted FROM fair_responses WHERE digest=?",
                                 (old["digest"],)).fetchone() if old else None
            item["confirmation_state"] = ("declined" if response and not response[0] else
                "confirmed" if response else "expired" if n["status"] == "expired" else
                "cancelled" if n["status"] == "cancelled" else "pending" if old else "not offered")
        plan = c.execute("SELECT * FROM fair_plans WHERE need=?", (n["id"],)).fetchone()
        item.update(required_yes=plan["required_yes"] if plan else 0, common_share=plan["common_share"] if plan else 0,
                    binding=plan["binding"] if plan else "", blocker="", offer=None)
        if n["verification"] == "verified" and n["status"] in ("open", "finalized"):
            item["can_verify"] = bool(active and who in reviewers(c, n) and not fair.verifier_valid(c, t, n, now)
                and not c.execute("""SELECT 1 FROM order_signatures a JOIN payment_orders o ON o.id=a.transfer
                WHERE o.need=? AND a.signer=?""", (n["id"], who)).fetchone())
        if n["grant_amount"] and n["status"] in ("open", "finalized"):
            problem = independent.blocker(c, t, n, now)
            if n["decision"] == "approved":
                problem = fair.blocker(c, t, n, now)
            item["blocker"] = problem or ""
            info = item["breakdown"]
            if info["grant"]:
                info["can_finalize"] = False
                if item["mine"] and n["status"] == "open":
                    offer = fair.latest(c, n["id"])
                    dest = fair.destination(c, t, n, now)
                    if (offer and dest and offer["plan"] == fair.instructions(
                            t, n, money._sources(c, n["id"]), dest, offer["deadline"])):
                        item["offer"] = {k: offer[k] for k in ("digest","amount","deadline","suffix","destination_version")}
                        item["offer"].update(confirmed=bool(offer["confirmed"]), destination="bank")
                        info["can_finalize"] = bool(offer["confirmed"] and not problem)
                    elif offer:
                        item["confirmation_state"] = "superseded"
                    if not dest:
                        item["blocker"] = "A verified payment destination is required"
    return item


@contextmanager
def current_view(s, allow_snapshot=False):
    """Use a read snapshot unless work is due. Never upgrade a stale read lock."""
    with s.db.transaction() as c:
        now = s.now()
        if c.execute("SELECT restored FROM environment").fetchone()[0] is not None:
            if not allow_snapshot:
                require_current(c)
            yield c, now
            return
        due = c.execute("""SELECT EXISTS(SELECT 1 FROM terms WHERE state='active' AND ends<=?1)
            OR EXISTS(SELECT 1 FROM terms WHERE state IN ('draft','proposed','ready') AND expires<=?1)
            OR EXISTS(SELECT 1 FROM term_cleanup)
            OR EXISTS(SELECT 1 FROM terms WHERE policy_version=6 AND state IN ('active','ended'))
            OR EXISTS(SELECT 1 FROM payment_orders WHERE need IS NULL AND state IN ('finalized','queued')
                      AND created<=?1-259200)
            OR EXISTS(SELECT 1 FROM needs WHERE status IN ('draft','open') AND deadline<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='finalized' AND deadline<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='open' AND decision='voting' AND closes_at<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='open' AND decision='provisional' AND opt_out_until<=?1)""",
                        (now,)).fetchone()[0]
        if not due:
            yield c, now
            return
    with s.db.transaction(True) as c:
        now = s.now()
        tick(c, now)
        yield c, now


def page(s, who, term_id, page=1):
    with current_view(s) as (c, now):
        t = get_term(c, term_id)
        member = participant(c, t, who)
        check(member, "Agreement unavailable.", 404)
        role = member["role"]
        if t["policy_version"] == 6 and not terms.eligible(c, term_id, who, now):
            role = "member"
        rows = c.execute("""SELECT n.* FROM needs n WHERE n.term=? AND (applicant=? OR (submitted IS NOT NULL
            AND ((private=0 AND verification='verified') OR (?='steward' AND NOT EXISTS(SELECT 1 FROM need_events e
            WHERE e.actor=? AND e.need=n.id AND e.event='recuse')))))
            ORDER BY created_at DESC,rowid DESC LIMIT 21 OFFSET ?""",
                         (term_id, who, role, who, (page-1)*20)).fetchall()
        aid = fair.profile(c, t, who, now) if t["policy_version"] == 6 else None
        return dict(items=[project(c, n, who, now, s.protection) for n in rows[:20]], more=len(rows)>20, aid=aid,
                    cap_until=cap_until(c, t, who, now), now=now)


def add_routes(app, s, auth, sensitive, cookie):
    router = APIRouter(prefix="/api")

    @router.get("/terms/{term}/needs")
    def requests(term: str, offset: int = Query(1, alias="page", ge=1, le=100000), user=Depends(auth)):
        return page(s, user["id"], term, offset)

    @router.post("/terms/{term}/preview")
    def estimate(term: str, data: Preview, user=Depends(auth)):
        return preview(s, user["id"], term, data)

    @router.post("/terms/{term}/needs")
    def create(term: str, data: Application, request: Request, user=Depends(auth)):
        if data.own and not data.draft:
            s.protection.require(user["id"], request.cookies[cookie])
        return open_need(s, user["id"], term, data)

    @router.get("/needs/{key}/evidence")
    def documents(key: str, download: bool = False, user=Depends(auth)):
        result = read_evidence(s, user["id"], key)
        if download:
            return Response("\n\n".join(x["body"] for x in result["items"]), media_type="text/plain",
                            headers={"Content-Disposition": 'attachment; filename="private-evidence.txt"'})
        return result

    def handler(action, model, guard):
        def handle(key: str, data: model, request: Request, user=Depends(guard)):
            if action == "submit":
                with s.db.transaction() as c:
                    n = get(c, key)
                    check(n["applicant"] == user["id"], "Draft unavailable.", 404)
                    if n["own"]:
                        s.protection.require(user["id"], request.cookies[cookie])
            return step(s, user["id"], key, action, data)
        return handle

    for action, model in (("submit", Empty), ("cancel", Empty), ("evidence", Evidence), ("verify", Verification),
                          ("vote", Vote), ("close", Empty), ("opt-out", Empty)):
        guard = sensitive if action in ("verify", "opt-out") else auth
        router.add_api_route("/needs/{key}/"+action, handler(action, model, guard),
                             methods=["POST"], name="support_"+action)

    app.include_router(router)
