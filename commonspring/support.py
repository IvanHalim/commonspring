"""Agreement support. Each command reads its policy and authority under a write lock."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import Field

from . import terms, money
from .db import require_current
from .domain import DomainError, uid
from .schemas import Model, Money, NonnegativeMoney, Vote, Empty

DAY = 86400
# Policy v4 rolling preset. New presets require a new policy version.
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
        WHERE m.circle_id=? AND p.term=? AND p.user_id=? AND m.active AND p.departed IS NULL""",
                     (t["circle_id"], t["id"], who)).fetchone()


def event(c, key, actor, name, now, details=""):
    c.execute("INSERT INTO need_events(need,actor,event,details,created_at) VALUES(?,?,?,?,?)",
              (key, actor, name, details, now))


def notify(c, n, users, name, now, message):
    for user in set(users):
        if c.execute("INSERT OR IGNORE INTO support_notices VALUES(?,?,?)", (n["id"], user, name)).rowcount:
            c.execute("""INSERT INTO notifications(id,user_id,circle_id,message,created_at)
                SELECT ?,?,circle_id,?,? FROM terms WHERE id=?""", (uid(), user, message, now, n["term"]))


def reviewers(c, n):
    return {r[0] for r in c.execute("""SELECT p.user_id FROM participants p JOIN terms t ON t.id=p.term
        JOIN memberships m ON m.user_id=p.user_id AND m.circle_id=t.circle_id
        WHERE p.term=? AND m.active AND p.departed IS NULL AND m.role='steward' AND m.user_id!=?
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


def window(t, n):
    if not t["veto"]:
        return 0
    return 3600 * (t["urgent_hours"] if n["urgent"] and t["urgent"] else t["veto_hours"])


def check_deadline(t, n, now):
    check(now < n["deadline"] <= t["ends"], "Choose a future funding deadline within this period.")
    if n["grant_amount"]:
        check(now + 3600*t["voting_hours"] + window(t, n) < n["deadline"],
              "The full ballot and veto windows must fit before funding closes. Use private review for late emergencies.")


def evidence(s, c, n, body, now):
    c.execute("INSERT INTO evidence VALUES(?,?,?,?)", (uid(), n["id"], s.protection.encrypt(body), now))
    event(c, n["id"], n["applicant"], "evidence", now)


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
        check(terms.eligible(c, term_id, who, now), "An active participant must apply.", 403)
        s._limit(c, "needs", "applicant", who, now, 20)
        check(data.minimum <= data.target and data.own + data.grant_amount <= data.target,
              "Check the requested total, minimum and funding sources.", 400)
        check(data.grant_amount <= t["grant_cap"], "The grant exceeds the accepted limit.")
        if t["arrangement"] == "shared":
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
            check(not n["grant_amount"] or not c.execute("""SELECT 1 FROM needs WHERE subject=? AND decision='vetoed'""",
                  (n["subject"],)).fetchone(), "The shared component was vetoed for this need. File a procedural dispute.")
            cooldown = c.execute("SELECT MAX(cooldown_until) FROM needs WHERE subject=? AND decision='rejected'",
                                 (n["subject"],)).fetchone()[0]
            if cooldown and cooldown > now:
                raise DomainError(f"Unchanged request eligible {utc(cooldown)}. Submit new evidence in a private appeal.", 409)
            check(previous["status"] != "paid", "Already funded for this expense. Use private review for a classification error.")
        until = cap_until(c, t, who, now)
        if until and not n["urgent"]:
            raise DomainError(f"Ordinary support available {utc(until)}. A new emergency may request private review.", 429)
    c.execute("UPDATE needs SET status='open',prior=?,submitted=?,ordinary=? WHERE id=?",
              (prior, now, int(not n["private"] and not n["urgent"]), key))
    if n["grant_amount"]:
        c.execute("""INSERT INTO electorate(need,voter) SELECT ?,p.user_id FROM participants p
            JOIN memberships m ON m.user_id=p.user_id AND m.circle_id=?
            WHERE p.term=? AND p.departed IS NULL AND m.active AND p.user_id!=?""",
                  (key, t["circle_id"], n["term"], n["applicant"]))
        check(tally(c, key)["electorate"] >= 2, "At least two independent voters are needed.")
    if n["own"]:
        money.reserve_own(c, get(c, key), now)
    event(c, key, who, "submitted", now)
    notify(c, n, reviewers(c, n), "verify", now, "A request needs private evidence review.")


def tally(c, key):
    counts = dict(yes=0, no=0, abstain=0, electorate=0)
    for choice, count in c.execute("""SELECT CASE WHEN invalid_case IS NULL THEN choice END,count(*)
        FROM electorate WHERE need=? GROUP BY 1""", (key,)):
        if choice:
            counts[choice] = count
        counts["electorate"] += count
    return counts


def verify(c, t, n, who, data, now):
    key = n["id"]
    check(who in reviewers(c, n) and not reviewing(c, key, who), "An independent steward must review.", 403)
    check(n["verification"] in ("pending", "more"), "Verification is already final.")
    event(c, key, who, data.result, now, data.reason)
    if data.result == "recuse":
        c.execute("UPDATE electorate SET revoked=1 WHERE need=? AND voter=?", (key, who))
        return
    if data.result == "verify":
        check_deadline(t, n, now)
        if n["grant_amount"]:
            c.execute("UPDATE needs SET decision='voting',closes_at=? WHERE id=?", (now+3600*t["voting_hours"], key))
        c.execute("UPDATE needs SET verification='verified',reason=?,verifier=? WHERE id=?", (data.reason, who, key))
        if not n["private"]:
            recipients = [r[0] for r in c.execute("""SELECT p.user_id FROM participants p JOIN memberships m
                ON m.user_id=p.user_id WHERE p.term=? AND m.circle_id=? AND m.active AND p.departed IS NULL""",
                                                   (n["term"], t["circle_id"]))]
            notify(c, n, recipients, "published", now, "A verified support request is open.")
    elif data.result == "more":
        c.execute("UPDATE needs SET verification='more',reason=?,verifier=? WHERE id=?", (data.reason, who, key))
    else:
        c.execute("UPDATE needs SET verification='denied',status='denied',reason=?,verifier=? WHERE id=?",
                  (data.reason, who, key))
        money.release(c, n, now)
    notify(c, n, [n["applicant"]], data.result, now, "Your private verification status changed.")


def lose_component(c, n, now):
    can_continue = n["minimum"] <= n["target"] - n["grant_amount"]
    money.release(c, n, now, shared_only=can_continue)
    if not can_continue:
        c.execute("UPDATE needs SET status='insufficient' WHERE id=?", (n["id"],))


def close_vote(c, t, n, now):
    key = n["id"]
    v = tally(c, key)
    decisive = v["yes"] + v["no"]
    present = decisive + v["abstain"]
    check(n["decision"] == "voting" and (present == v["electorate"] or now >= n["closes_at"]),
          "Wait for all ballots or the deadline.")
    cooldown = veto_until = None
    if present*100 < t["quorum_pct"]*v["electorate"] or not decisive:
        result = "no_quorum"
    elif v["yes"]*100 < t["approval_pct"]*decisive:
        result = "rejected"
        cooldown = now + t["cooldown"]*DAY
    elif now + window(t, n) >= n["deadline"]:
        result = "expired"
    elif not money.reserve_grant(c, n, now):
        result = "unfunded"
    elif t["veto"]:
        result = "provisional"
        veto_until = now + window(t, n)
    else:
        result = "approved"
    c.execute("UPDATE needs SET decision=?,cooldown_until=?,veto_until=? WHERE id=?",
              (result, cooldown, veto_until, key))
    if result == "expired":
        expire(c, n, now)
    elif result not in ("approved", "provisional"):
        lose_component(c, n, now)
    if result != "expired":
        event(c, key, None, result, now)
    notify(c, n, [n["applicant"]], result, now, "Shared grant outcome — " + result.replace("_", " ") + ".")
    if veto_until:
        eligible = [r[0] for r in c.execute("SELECT voter FROM electorate WHERE need=? AND choice='no'", (key,))
                    if terms.can_consume(c, n["term"], r[0], now)]
        notify(c, n, eligible, "window", now, "A provisional grant is inside its agreed veto window.")


def can_veto(c, n, who, now):
    return (n["status"] == "open" and n["decision"] == "provisional" and now < n["veto_until"]
            and who != n["applicant"] and not reviewing(c, n["id"], who)
            and bool(c.execute("""SELECT 1 FROM electorate WHERE need=? AND voter=? AND choice='no'
                AND revoked=0 AND invalid_case IS NULL""", (n["id"], who)).fetchone())
            and terms.can_consume(c, n["term"], who, now))


def expire(c, n, now, status="expired"):
    money.release(c, n, now)
    c.execute("""UPDATE needs SET status=?,decision=CASE WHEN decision IN ('voting','pending','provisional')
        THEN 'expired' ELSE decision END WHERE id=?""", (status, n["id"]))
    event(c, n["id"], None, status, now)


def depart(c, circle, who, now):
    for n in c.execute("""SELECT n.* FROM needs n JOIN terms t ON n.term=t.id WHERE t.circle_id=?
                          AND n.applicant=? AND n.status IN ('draft','open')""", (circle, who)).fetchall():
        require_current(c)
        expire(c, n, now, "cancelled")


def advance(c, t, n, now):
    if n["status"] not in ("open", "draft"):
        return
    if now >= n["deadline"] or t["state"] != "active" or now >= t["ends"]:
        expire(c, n, now)
    elif n["decision"] == "voting" and now >= n["closes_at"]:
        close_vote(c, t, n, now)
    elif n["decision"] == "provisional" and now >= n["veto_until"]:
        c.execute("UPDATE needs SET decision='approved' WHERE id=?", (n["id"],))
        event(c, n["id"], None, "approved", now)


def tick(c, now):
    require_current(c)
    terms.tick(c, now)
    money.tick(c, now)
    rows = c.execute("""SELECT * FROM needs WHERE id IN (
        SELECT id FROM needs WHERE status IN ('draft','open') AND deadline<=? UNION ALL
        SELECT id FROM needs WHERE decision='voting' AND status='open' AND closes_at<=? UNION ALL
        SELECT id FROM needs WHERE decision='provisional' AND status='open' AND veto_until<=? UNION ALL
        SELECT n.id FROM term_cleanup t CROSS JOIN needs n ON n.term=t.term WHERE n.status IN ('open','draft')
        LIMIT 100)""", (now, now, now)).fetchall()
    for n in rows:
        advance(c, get_term(c, n["term"]), n, now)
    c.execute("""DELETE FROM term_cleanup WHERE term IN (SELECT term FROM term_cleanup t WHERE NOT EXISTS
                 (SELECT 1 FROM needs WHERE term=t.term AND status IN ('open','draft','finalized')) LIMIT 100)""")


def step(s, who, key, action, data=None):
    with s.db.transaction(True) as c:
        now = s.now()
        tick(c, now)
        n = get(c, key)
        t = get_term(c, n["term"])
        check(terms.eligible(c, t["id"], who, now), "Active participation required.", 403)
        s._limit(c, "need_events", "actor", who, now, 120)
        mine = n["applicant"] == who
        check(mine or (not n["private"] and n["verification"] == "verified") or
              (n["submitted"] is not None and who in reviewers(c, n)), "Request unavailable.", 404)
        if action == "veto" and c.execute("""SELECT 1 FROM exercises WHERE need=? AND voter=?
                AND invalid_case IS NULL""", (key, who)).fetchone():
            return {"id": key, "decision": "vetoed", "status": n["status"]}
        if action == "submit" and mine:
            submit(c, t, n, now)
        elif action == "cancel" and mine and n["status"] in ("draft", "open"):
            expire(c, n, now, "cancelled")
        elif action == "evidence" and mine:
            evidence(s, c, n, data.body, now)
            if n["verification"] == "more":
                c.execute("UPDATE needs SET verification='pending' WHERE id=?", (key,))
            notify(c, n, reviewers(c, n) if n["status"] == "open" else [], "update", now,
                   "There is additional evidence on a private request.")
        else:
            check(n["status"] == "open" and now < n["deadline"], "This request is no longer open.")
            if action == "verify":
                verify(c, t, n, who, data, now)
            elif action == "vote":
                check(n["decision"] == "voting" and now < n["closes_at"] and not reviewing(c, key, who),
                      "This vote is closed or you have a review conflict.")
                check(c.execute("""UPDATE electorate SET choice=? WHERE need=? AND voter=? AND revoked=0
                    AND invalid_case IS NULL""", (data.choice, key, who)).rowcount, "Outside this electorate.", 403)
                event(c, key, who, "vote", now, data.choice)
            elif action == "close":
                if n["decision"] == "voting":
                    close_vote(c, t, n, now)
                else:
                    check(n["closes_at"] and now >= n["closes_at"], "No open grant vote.")
            elif action == "veto":
                check(t["veto"] and n["grant_amount"] and can_veto(c, n, who, now),
                      "This grant has no eligible veto for your account.", 403)
                terms.consume(c, t["id"], who, key, now)
                c.execute("INSERT INTO exercises VALUES(?,?,?,?,?,NULL)", (key, t["id"], who, now, data.reason))
                c.execute("UPDATE needs SET decision='vetoed' WHERE id=?", (key,))
                lose_component(c, n, now)
                event(c, key, who, "vetoed", now)
                notify(c, n, [n["applicant"]], "veto", now, "A veto blocked the shared grant for this expense.")
            else:
                raise DomainError("This action is unavailable.", 403)
        row = get(c, key)
        return {"id": key, "decision": row["decision"], "status": row["status"]}


def allowed_evidence(c, n, who):
    if n["applicant"] == who or (n["submitted"] is not None and who in reviewers(c, n)):
        return True
    return bool(c.execute("""SELECT 1 FROM cases k JOIN memberships m ON m.circle_id=k.circle_id
        AND m.user_id=k.reviewer JOIN reviewers v ON v.circle_id=k.circle_id AND v.user_id=m.user_id
        WHERE k.link_kind='need' AND k.link_id=? AND k.reviewer=? AND m.active AND m.role='member'
        AND k.stage IN ('assigned','reviewing','decided')
        AND NOT EXISTS(SELECT 1 FROM case_conflicts WHERE case_id=k.id AND user_id=?)""",
                          (n["id"], who, who)).fetchone())


def read_evidence(s, who, key):
    with s.db.transaction() as c:
        n = get(c, key)
        check(allowed_evidence(c, n, who), "Evidence unavailable.", 404)
        return {"items": [dict(body=s.protection.decrypt(r[0]), created_at=r[1]) for r in c.execute(
            "SELECT body,created_at FROM evidence WHERE need=? ORDER BY created_at DESC,rowid DESC LIMIT 50", (key,))]}


def project(c, n, who, now):
    item = {k: n[k] for k in ("id", "category", "period", "summary", "target", "minimum", "own",
            "grant_amount", "deadline", "decision", "verification", "status", "held", "private",
            "urgent", "closes_at", "veto_until", "cooldown_until", "prior", "submitted")}
    ballot = c.execute("SELECT * FROM electorate WHERE need=? AND voter=?", (n["id"], who)).fetchone()
    read = allowed_evidence(c, n, who)
    item.update(mine=who == n["applicant"], can_read=read, reason=n["reason"] if read else "",
                can_verify=n["status"] == "open" and n["verification"] in ("pending", "more")
                and who in reviewers(c, n) and not reviewing(c, n["id"], who),
                eligible=bool(ballot and not ballot["revoked"] and not ballot["invalid_case"]
                              and not reviewing(c, n["id"], who)), choice=ballot["choice"] if ballot else None,
                can_veto=can_veto(c, n, who, now), breakdown=money.breakdown(c, n, who), **tally(c, n["id"]))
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
            OR EXISTS(SELECT 1 FROM needs WHERE status IN ('draft','open') AND deadline<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='finalized' AND deadline<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='open' AND decision='voting' AND closes_at<=?1)
            OR EXISTS(SELECT 1 FROM needs WHERE status='open' AND decision='provisional' AND veto_until<=?1)""",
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
        rows = c.execute("""SELECT n.* FROM needs n WHERE n.term=? AND (applicant=? OR (submitted IS NOT NULL
            AND ((private=0 AND verification='verified') OR (?='steward' AND NOT EXISTS(SELECT 1 FROM need_events e
            WHERE e.actor=? AND e.need=n.id AND e.event='recuse')))))
            ORDER BY created_at DESC,rowid DESC LIMIT 21 OFFSET ?""",
                         (term_id, who, member["role"], who, (page-1)*20)).fetchall()
        return dict(items=[project(c, n, who, now) for n in rows[:20]], more=len(rows)>20,
                    cap_until=cap_until(c, t, who, now), now=now)


def add_routes(app, s, auth, sensitive, cookie):
    router = APIRouter(prefix="/api")

    @router.get("/terms/{term}/needs")
    def requests(term: str, offset: int = Query(1, alias="page", ge=1, le=100000), user=Depends(auth)):
        return page(s, user["id"], term, offset)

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
                          ("vote", Vote), ("close", Empty), ("veto", Reason)):
        guard = sensitive if action in ("verify", "veto") else auth
        router.add_api_route("/needs/{key}/"+action, handler(action, model, guard),
                             methods=["POST"], name="support_"+action)

    app.include_router(router)
