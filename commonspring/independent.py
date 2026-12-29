"""Policy 6. Request conflicts, scoped external assignments and payment safeguards."""
import json
from typing import Literal

from fastapi import Depends
from pydantic import Field

from .db import require_current
from .domain import DomainError, uid
from .schemas import Model, Money

DAY = 86400
DUTIES = ("primary", "backup", "appeal", "settlement1", "settlement2")
RELIEF = {"allow_relief", "decline_relief", "incident", "excused", "unsubstantiated"}


class Reason(Model):
    reason: str = Field(min_length=10, max_length=500)


class Decision(Reason):
    result: Literal["approve", "deny"]
    maximum: Money | None = None
    expires: int | None = Field(default=None, strict=True, gt=0, lt=253402300800)
    allow_restricted: bool = Field(default=False, strict=True)


class Availability(Model):
    available: bool = Field(strict=True)


def configure(c, circle, primary, backup, appeal, settlement1, settlement2, now):
    """Out of band local appointment. No platform role grants these rights."""
    require_current(c)
    actors = (primary, backup, appeal, settlement1, settlement2)
    if len(set(actors)) != len(actors) or not c.execute(
            "SELECT 1 FROM circles WHERE id=?", (circle,)).fetchone():
        raise DomainError("Choose one circle and five distinct independent accounts.")
    if c.execute("SELECT 1 FROM independent_staff WHERE circle=?", (circle,)).fetchone():
        raise DomainError("This circle already has appointments.", 409)
    for who in actors:
        if not c.execute("""SELECT 1 FROM users WHERE id=? AND NOT EXISTS
                (SELECT 1 FROM memberships WHERE circle_id=? AND user_id=users.id)""",
                         (who, circle)).fetchone():
            raise DomainError("Every appointee must be outside this circle.")
    c.executemany("INSERT INTO independent_staff(circle,duty,actor,appointed) VALUES(?,?,?,?)",
                  [(circle, duty, actor, now) for duty, actor in zip(DUTIES, actors)])
    c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('local','external staff appointed',?,?)",
              (circle, now))


def _staff(c, circle):
    # Joining later disqualifies an appointee even after a subsequent departure.
    return dict(c.execute("""SELECT duty,actor FROM independent_staff s WHERE circle=? AND available
        AND NOT EXISTS(SELECT 1 FROM memberships WHERE circle_id=s.circle AND user_id=s.actor)""", (circle,)))


def covered(c, t, now, n=None):
    roster = _staff(c, t["circle_id"])
    if n is not None:
        roster = {role: who for role, who in roster.items()
                  if role in DUTIES[:3] and not conflicted(c, n, who)}
    return "appeal" in roster and ("primary" in roster or "backup" in roster)


def settlement_signers(c, t, owner, now):
    if t["policy_version"] != 6:
        return set()
    roster = _staff(c, t["circle_id"])
    return {roster[k] for k in DUTIES[3:] if k in roster} - {owner}


def conflicted(c, n, who):
    """Substantive request conflicts do not include ordinary voter involvement."""
    return who == n["applicant"] or bool(c.execute("""SELECT 1 FROM need_events
        WHERE need=?1 AND actor=?2 AND event='recuse' UNION ALL
        SELECT 1 FROM request_conflicts WHERE need=?1 AND person=?2""", (n["id"], who)).fetchone())


def linked(c, row):
    return bool(c.execute("""SELECT 1 FROM review_links l JOIN terms t ON t.id=l.term
        WHERE l.case_id=? AND t.policy_version=6""", (row["id"],)).fetchone())


def _eligible(c, row, checker=False):
    roster = _staff(c, row["circle_id"])
    if checker:
        duties = ("backup", "primary", "appeal")
    else:
        duties = ("primary", "backup") if row["round"] == 1 else ("appeal",)
    excluded = {row["filer"], row["respondent"]}
    if checker:
        excluded.add(row["reviewer"])
    if row["round"] != 1:
        excluded.add(row["first_decider"])
    excluded.update(r[0] for r in c.execute("SELECT user_id FROM case_conflicts WHERE case_id=?", (row["id"],)))
    if row["link_kind"] == "need":
        from .support import get
        n = get(c, row["link_id"])
        # A closed or withdrawn application no longer needs initial authorization.
        # Complaints and appeals about the old decision keep their own scope.
        if (not row["evidence"] and row["round"] == 1
                and n["status"] not in ("open", "finalized")):
            return []
        excluded.update((n["applicant"], n["verifier"]))
        excluded.update(r[0] for r in c.execute("""SELECT s.signer FROM order_signatures s JOIN payment_orders o
            ON o.id=s.transfer WHERE o.need=?""", (n["id"],)))
        excluded.update(who for who in roster.values() if conflicted(c, n, who))
        if row["evidence"]:
            # Never assign a complaint about a grant to a person who authorized it.
            excluded.update(r[0] for r in c.execute("""SELECT d.reviewer FROM review_decisions d
                JOIN review_plans p USING(case_id) WHERE p.need=?""", (n["id"],)))
    return [roster[k] for k in duties if k in roster and roster[k] not in excluded]


def _access(c, key, who, role, action, now):
    expires = now + 7 * DAY if action == "assigned" else None
    c.execute("INSERT INTO review_access(case_id,actor,role,action,at,expires) VALUES(?,?,?,?,?,?)",
              (key, who, role, action, now, expires))


def candidate(c, row, now, checker=False, exclude=None):
    who = next((actor for actor in _eligible(c, row, checker) if actor != exclude), None)
    if who:
        _access(c, row["id"], who, "conflict_check" if checker else "review", "assigned", now)
    return who


def access_until(c, row, who, role):
    r = c.execute("""SELECT expires FROM review_access WHERE case_id=? AND actor=? AND role=?
        AND action='assigned' ORDER BY id DESC LIMIT 1""", (row["id"], who, role)).fetchone()
    return r[0] if r else 0


def has_access(c, row, who, now, checker=False):
    role = "conflict_check" if checker else "review"
    if not who or row["stage"] == "closed" or who not in _eligible(c, row, checker):
        return False
    if checker:
        if not c.execute("""SELECT 1 FROM review_challenges WHERE case_id=? AND state='pending'
                AND checker=?""", (row["id"], who)).fetchone():
            return False
    elif row["reviewer"] != who or row["stage"] not in ("assigned", "reviewing", "decided"):
        return False
    return now < access_until(c, row, who, role)


def readable(c, n, who, now):
    for row in c.execute("""SELECT * FROM cases WHERE link_id=? AND link_kind='need' AND reviewer=?
            AND stage IN ('assigned','reviewing','decided')""", (n["id"], who)):
        if has_access(c, row, who, now):
            require_current(c)
            _access(c, row["id"], who, "review", "evidence", now)
            return True
    return False


def _notify(c, row, now):
    for who in {row["filer"], row["reviewer"], row["respondent"]} - {None}:
        c.execute("""INSERT INTO notifications(id,user_id,circle_id,message,created_at,case_id)
            VALUES(?,?,?,'A private case has an update.',?,?)""",
                  (uid(), who, row["circle_id"], now, row["id"]))


def _case(c, key):
    return c.execute("SELECT * FROM cases WHERE id=?", (key,)).fetchone()


def _assign(c, row, now, exclude=None):
    reviewer = candidate(c, row, now, exclude=exclude)
    # Relief decisions take effect at decision time. Rotating an expired assignment
    # may transfer completion, but cannot authorize another decision in this round.
    stage = "assigned" if reviewer else "escalated"
    if row["stage"] == "decided":
        c.execute("UPDATE cases SET reviewer=? WHERE id=?", (reviewer, row["id"]))
    else:
        c.execute("UPDATE cases SET reviewer=?,stage=?,remedy='' WHERE id=?", (reviewer, stage, row["id"]))
    c.execute("""INSERT INTO case_events(case_id,actor,event,audience,body,round,created_at)
        VALUES (?,?,?,'shared',?,?,?)""", (row["id"], row["filer"], stage,
        "Private review assigned." if reviewer else "Independent review staffing required.", row["round"], now))
    _notify(c, _case(c, row["id"]), now)


def refer(c, t, user, title, now, urgent=False, *, need=None):
    """Open a private, appealable referral. title is generic. Evidence stays at its source."""
    from . import review
    require_current(c)
    if t["policy_version"] != 6:
        raise DomainError("External assignment requires an accepted policy 6 period.", 409)
    key = uid()
    urgency = "urgent" if urgent else "standard"
    c.execute("""INSERT INTO cases(id,circle_id,filer,category,allegation,concern,requested,link_kind,
        link_id,evidence,urgency,stage,round,created_at,phase_at,due_at)
        VALUES(?,?,?,'assistance',?,'','Independent review',?,?,'',?,'escalated',1,?,?,?)""",
        (key, t["circle_id"], user, title, "need" if need else "term", need or t["id"],
         urgency, now, now, review.due(now, urgency)))
    row = _case(c, key)
    review.record(c, row)
    _assign(c, row, now)
    return key


def _plan(c, key):
    return c.execute("""SELECT p.*,k.stage,k.round,d.result,d.reviewer,d.expires,d.maximum,
            d.allow_restricted,d.evidence_id FROM review_plans p JOIN cases k ON k.id=p.case_id
            LEFT JOIN review_decisions d ON d.case_id=p.case_id AND d.round=k.round
            WHERE p.need=? ORDER BY p.rowid DESC LIMIT 1""", (key,)).fetchone()


def _require_review(c, t, n, reason, now):
    prior = _plan(c, n["id"])
    if prior and prior["stage"] != "closed":
        return prior["case_id"]
    key = refer(c, t, n["applicant"], "Independent review before disbursement.", now,
                urgent=bool(n["urgent"]), need=n["id"])
    c.execute("INSERT INTO review_plans VALUES(?,?,?,?)", (key, n["id"], reason, now))
    return key


def opened(c, t, n, now, capacity):
    """Record the actual funded base once. Never recalculate it from later top-ups."""
    if t["policy_version"] != 6 or not n["grant_amount"]:
        return
    triggers, links = [], []
    key = n["id"]
    from .participation import schedule
    controls = schedule(c, t)
    threshold, days = controls["review_pct"], controls["repeat_days"]
    if n["grant_amount"] * 100 >= capacity * threshold:
        triggers.append(f"At least {threshold}% of confirmed remaining commitments")
    if n["urgent"]:
        triggers.append("Emergency exception requested")
    if c.execute("""SELECT 1 FROM needs WHERE term=? AND applicant=? AND id!=?
            AND submitted>? AND grant_amount>0""", (t["id"], n["applicant"], key, now - days*DAY)).fetchone():
        triggers.append(f"Another request for this beneficiary within {days} days")
    for other in c.execute("""SELECT DISTINCT n.id,n.applicant,n.subject,n.period,n.category FROM needs n
            WHERE n.term=? AND n.id!=? AND n.submitted IS NOT NULL AND n.grant_amount>0
            AND (n.applicant=? OR n.subject=? OR (n.category=? AND n.period=?)
              OR EXISTS (SELECT 1 FROM allocations a WHERE a.need=n.id AND a.owner=?
                   AND a.kind='grant' AND a.state='paid')) ORDER BY n.submitted DESC LIMIT 50""",
            (t["id"], key, n["applicant"], n["subject"], n["category"], n["period"], n["applicant"])):
        if other["subject"] == n["subject"]:
            label = "Revision of an earlier expense"
        elif other["applicant"] == n["applicant"]:
            label = "Same beneficiary"
        elif (other["period"], other["category"]) == (n["period"], n["category"]):
            label = "Same category and period"
        else:
            label = "Earlier grant funded by this applicant"
        links.append(f"{label} · {other['id']}")
    c.execute("INSERT INTO review_snapshots VALUES(?,?,?,?,?)",
              (key, capacity, now, json.dumps(triggers), json.dumps(links)))
    if triggers:
        _require_review(c, t, n, triggers[0], now)


def review_plan(c, row):
    plan = c.execute("""SELECT p.reason,p.need,n.urgent,n.deadline,n.grant_amount,s.capacity,s.triggers,s.links,
            d.result FROM review_plans p JOIN review_snapshots s ON s.need=p.need JOIN needs n ON n.id=p.need
            LEFT JOIN review_decisions d ON d.case_id=p.case_id AND d.round=? WHERE p.case_id=?""",
            (row["round"], row["id"])).fetchone()
    if plan:
        triggers = json.loads(plan["triggers"])
        if plan["reason"] not in triggers:
            triggers.append(plan["reason"])
        return dict(need=plan["need"], requested=plan["grant_amount"], capacity=plan["capacity"],
                    emergency=bool(plan["urgent"]), deadline=plan["deadline"], triggers=triggers,
                    links=json.loads(plan["links"]), decision=plan["result"] or "pending")


def _evidence(c, key):
    return c.execute("SELECT MAX(rowid) FROM evidence WHERE need=?", (key,)).fetchone()[0]


def _authorized(c, n, plan, now):
    if not plan or plan["result"] != "approve" or plan["stage"] != "closed":
        return False
    if _lost_independence(c, n, plan):
        return False
    if n["urgent"] and (not plan["expires"] or now >= plan["expires"]):
        return False
    return plan["evidence_id"] == _evidence(c, n["id"])


def _lost_independence(c, n, plan):
    reviewer = plan["reviewer"]
    return conflicted(c, n, reviewer) or c.execute("""SELECT 1 FROM memberships m JOIN terms t
        ON t.circle_id=m.circle_id WHERE t.id=? AND m.user_id=?""", (n["term"], reviewer)).fetchone()


def emergency(c, n, now):
    if not n["urgent"]:
        return 0
    from . import participation, support
    plan = _plan(c, n["id"])
    if not _authorized(c, n, plan, now):
        return 0
    t = support.get_term(c, n["term"])
    if (not participation.present(c, t, n["applicant"], now)
            or (participation.restricted(c, t, n["applicant"]) and not plan["allow_restricted"])):
        return 0
    return plan["maximum"] or 0


def decide(s, who, need_id, data):
    """A fresh, reasoned human decision. A ballot, notification or timeout cannot approve."""
    from . import support
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        n = support.get(c, need_id)
        plan = _plan(c, need_id)
        support.check(plan, "No independent assignment.", 404)
        key = plan["case_id"]
        row = _case(c, key)
        support.check(has_access(c, row, who, now), "Independent assignment unavailable.", 403)
        support.check(row["stage"] in ("assigned", "reviewing"), "Resolve the conflict challenge first.")
        support.check(not c.execute("SELECT 1 FROM safety_holds WHERE case_id=? AND released IS NULL",
                        (key,)).fetchone(), "Resolve this case's payment hold first.")
        support.check(len(data.reason.strip()) >= 10, "Record the evidence and decision.", 400)
        maximum = expires = None
        if n["urgent"] and data.result == "approve":
            support.check(data.maximum and data.expires and data.expires > now,
                          "Authorize a positive emergency maximum and a future expiry.", 400)
            maximum, expires = min(n["grant_amount"], data.maximum), min(n["deadline"], data.expires)
            support.check(expires > now, "This request has expired.")
        enforce_deadline(c, row, now)
        note = s.protection.encrypt(data.reason)
        c.execute("INSERT INTO review_decisions VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (key, row["round"], who, data.result, note, now, maximum, expires,
                   int(n["urgent"] and data.result == "approve" and data.allow_restricted), _evidence(c, need_id)))
        c.execute("""UPDATE cases SET stage='closed',remedy=?,
            first_decider=CASE WHEN round=1 THEN ? ELSE first_decider END WHERE id=?""", (data.result, who, key))
        s._event(c, row, who, "initial_decision" if row["round"] == 1 else "appeal_decision", data.reason)
        support.event(c, need_id, who, "independent " + data.result, now, key)
        s._case_notify(c, row)
        return dict(id=key, result=data.result, maximum=maximum, expires=expires)


def bound(c, n, now, basis):
    from . import participation, terms
    days = participation.schedule(c, terms._term(c, n["term"]))["review_days"]
    until = min(n["deadline"], now + days*DAY)
    c.execute("INSERT OR IGNORE INTO fair_blocks VALUES(?,?,?,?)", (n["id"], basis, now, until))
    return c.execute("SELECT MIN(deadline) FROM fair_blocks WHERE need=?", (n["id"],)).fetchone()[0]


def scope_hold(c, row, n, now):
    if not linked(c, row):
        return
    transfer = c.execute("""SELECT id FROM payment_orders WHERE need=? AND state IN
                         ('finalized','queued')""", (n["id"],)).fetchone()
    amount = c.execute("""SELECT SUM(amount) FROM allocations WHERE need=? AND state IN
                       ('reserved','finalized')""", (n["id"],)).fetchone()[0]
    if not amount:
        raise DomainError("A scoped payment hold requires existing reserved funds.", 409)
    review_triggered(c, n, now)
    expires = bound(c, n, now, "reviewer hold")
    c.execute("INSERT INTO hold_scope VALUES(?,?,?,?,?,?)", (row["id"], n["applicant"], amount,
              transfer[0] if transfer else None, min(expires, now + DAY), expires))


def _conflict(c, n, person, authority, basis, now, case=None):
    from . import support
    if not c.execute("INSERT OR IGNORE INTO request_conflicts VALUES(?,?,?,?,?,?)",
                     (n["id"], person, authority, basis, now, case)).rowcount:
        return
    # Preparing source holds precedes the actual parent dispatch claim.
    pending = n["status"] in ("open", "finalized") or (n["status"] == "uncertain" and
        c.execute("""SELECT 1 FROM payment_orders o WHERE o.need=? AND o.state='uncertain'
            AND NOT EXISTS(SELECT 1 FROM batch_dispatch WHERE transfer=o.id)""", (n["id"],)).fetchone())
    if pending:
        c.execute("UPDATE electorate SET revoked=1 WHERE need=? AND voter=?", (n["id"], person))
    support.event(c, n["id"], person, "recuse", now, basis)
    if pending and n["grant_amount"]:
        t = support.get_term(c, n["term"])
        _require_review(c, t, n, "Declared or upheld material conflict", now)


def declare(s, who, need_id, reason):
    from . import support
    with s.db.transaction(True) as c:
        require_current(c)
        n = support.get(c, need_id)
        t = support.get_term(c, n["term"])
        support.check(t["policy_version"] == 6 and n["submitted"] is not None
                      and who != n["applicant"] and support.participant(c, t, who)
                      and (who in support.reviewers(c, n) or
                           (n["verification"] == "verified" and not n["private"])),
                      "Request unavailable.", 404)
        support.check(len(reason.strip()) >= 10, "Record the conflict privately.", 400)
        _conflict(c, n, who, who, s.protection.encrypt(reason), s.now())
        return dict(id=need_id, conflicted=True)


def _triage(c, key):
    return c.execute("""SELECT 1 FROM cases k WHERE k.link_kind='need' AND k.link_id=?
        AND NOT EXISTS(SELECT 1 FROM review_plans p WHERE p.case_id=k.id)
        AND k.stage!='closed' AND (k.stage IN ('assigned','escalated','conflict')
        OR NOT EXISTS(SELECT 1 FROM case_events e WHERE e.case_id=k.id AND e.round=k.round
            AND e.event IN ('triaged','initial_decision','appeal_decision','hold','release'))
        OR EXISTS(SELECT 1 FROM case_events e WHERE e.case_id=k.id AND e.round=k.round AND e.event='statement'
            AND e.actor IN (k.filer,k.respondent) AND NOT EXISTS(SELECT 1 FROM case_events a
              WHERE a.case_id=e.case_id AND a.id>e.id AND a.event IN
              ('triaged','initial_decision','appeal_decision','hold','release'))))""", (key,)).fetchone()


def blocker(c, t, n, now):
    if t["policy_version"] != 6:
        return None
    if n["held"]:
        return "A scoped independent payment hold requires resolution."
    if not n["grant_amount"]:
        return None
    if not covered(c, t, now, n):
        return "Independent review or separate appeal coverage is unavailable."
    if _triage(c, n["id"]):
        return "An independent reviewer must triage the current evidence."
    plan = _plan(c, n["id"])
    if not c.execute("SELECT 1 FROM review_snapshots WHERE need=?", (n["id"],)).fetchone():
        return "Missing independent review snapshot."
    if plan and not _authorized(c, n, plan, now):
        return "Independent authorization is pending, denied or no longer valid."
    if n["urgent"] and not emergency(c, n, now):
        return "A current emergency exception is required."
    if _fresh(c, n, plan):
        return "New material evidence requires independent review."
    return None


def _fresh(c, n, plan):
    if n["verification"] != "verified":
        return False
    if plan:
        return plan["stage"] == "closed" and plan["evidence_id"] != _evidence(c, n["id"])
    return c.execute("""SELECT 1 FROM need_events WHERE need=?1 AND event='evidence' AND id>
        (SELECT MAX(id) FROM need_events WHERE need=?1 AND event='verify')""", (n["id"],)).fetchone()


def _refresh(c, now):
    for key, in c.execute("""SELECT k.id FROM cases k JOIN review_plans p ON p.case_id=k.id
            JOIN needs n ON n.id=p.need WHERE k.stage!='closed' AND k.round=1
            AND n.status NOT IN ('open','finalized')""").fetchall():
        c.execute("UPDATE review_challenges SET state='recused' WHERE case_id=? AND state='pending'", (key,))
        c.execute("UPDATE cases SET reviewer=NULL,stage='closed' WHERE id=?", (key,))
        row = _case(c, key)
        c.execute("""INSERT INTO case_events(case_id,actor,event,audience,body,round,created_at)
            VALUES(?,?,'review_ended','shared','The original payment is no longer open.',1,?)""",
                  (key, row["filer"], now))
        _notify(c, row, now)
    for row in c.execute("""SELECT k.* FROM cases k JOIN review_links l ON l.case_id=k.id
                       JOIN terms t ON t.id=l.term WHERE t.policy_version=6 AND k.stage!='closed'""").fetchall():
        check = c.execute("SELECT * FROM review_challenges WHERE case_id=? AND state='pending'",
                          (row["id"],)).fetchone()
        if check:
            if not has_access(c, row, check["checker"], now, checker=True):
                who = candidate(c, row, now, checker=True, exclude=check["checker"])
                if check["checker"] or who:
                    c.execute("UPDATE review_challenges SET checker=? WHERE id=?", (who, check["id"]))
                    c.execute("UPDATE cases SET stage=? WHERE id=?",
                              ("conflict" if who else "escalated", row["id"]))
            continue
        if has_access(c, row, row["reviewer"], now):
            continue
        if row["reviewer"] or _eligible(c, row):
            _assign(c, row, now, exclude=row["reviewer"])


def tick(c, now):
    from . import support, fair
    _refresh(c, now)
    for n in c.execute("""SELECT n.* FROM needs n JOIN terms t ON t.id=n.term
            WHERE t.policy_version=6 AND n.status IN ('open','finalized')
            AND (n.grant_amount>0 OR n.held)""").fetchall():
        t = support.get_term(c, n["term"])
        p = _plan(c, n["id"])
        if n["grant_amount"] and _fresh(c, n, p):
            _require_review(c, t, n, "New material evidence", now)
        elif p and p["result"] == "approve" and _lost_independence(c, n, p):
            _require_review(c, t, n, "A replacement independent reviewer is required", now)
        issue = blocker(c, t, n, now)
        if issue and (n["held"] or _triage(c, n["id"]) or n["decision"] in ("approved", "provisional")
                      or not covered(c, t, now, n)):
            if now >= bound(c, n, now, issue):
                fair.cancel(c, n, now, issue)
    _release_closed(c, now)


def _release_closed(c, now):
    """A cancelled payment cannot have a live payment hold. Keep the case itself."""
    for key, in c.execute("""SELECT DISTINCT h.need FROM safety_holds h JOIN hold_scope s USING(case_id)
        JOIN needs n ON n.id=h.need WHERE h.released IS NULL AND n.status IN
        ('cancelled','expired','denied','insufficient','failed')""").fetchall():
        c.execute("UPDATE safety_holds SET released=? WHERE need=? AND released IS NULL", (now, key))
        c.execute("UPDATE needs SET held=0 WHERE id=?", (key,))


def availability(s, who, available):
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        tick(c, now)
        if not c.execute("UPDATE independent_staff SET available=? WHERE actor=?", (available, who)).rowcount:
            raise DomainError("No independent appointment.", 403)
        c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES(?,?,?,?)",
                  (who, "external staff availability", "available" if available else "away", now))
        tick(c, now)
        return dict(available=available)


def add_routes(app, s, auth, sensitive):
    @app.post("/api/needs/{key}/independent")
    def decision(key: str, data: Decision, user=Depends(sensitive)):
        return decide(s, user["id"], key, data)

    @app.post("/api/needs/{key}/conflict")
    def conflict(key: str, data: Reason, user=Depends(sensitive)):
        return declare(s, user["id"], key, data.reason)

    @app.post("/api/independent/availability")
    def change(data: Availability, user=Depends(sensitive)):
        return availability(s, user["id"], data.available)


def review_triggered(c, n, now):
    """Call after a material change or a substantive declaration."""
    from . import support
    if n["status"] not in ("open", "finalized") or not n["grant_amount"]:
        return
    t = support.get_term(c, n["term"])
    if t["policy_version"] == 6:
        _require_review(c, t, n, "Material information requires independent review", now)
        if n["verification"] == "verified":
            bound(c, n, now, "new information")


def detail(c, row, who, role, result, protection, now):
    result["decision_due"] = row["phase_at"] + 7*DAY
    if role in ("review", "conflict_check"):
        require_current(c)
        result["access_until"] = access_until(c, row, who, role)
        _access(c, row["id"], who, role, "case", now)
        if role == "conflict_check":
            return
    if row["link_kind"] == "need":
        deadline = c.execute("""SELECT n.deadline,MIN(d.deadline) AS cancel_by FROM needs n
            LEFT JOIN fair_blocks d ON d.need=n.id WHERE n.id=? GROUP BY n.id""", (row["link_id"],)).fetchone()
        if deadline:
            result["decision_due"] = min(result["decision_due"], deadline["cancel_by"] or deadline["deadline"])
        scope = c.execute("""SELECT h.amount,h.review_at,h.expires,h.transfer,s.released
            FROM hold_scope h JOIN safety_holds s USING(case_id) WHERE h.case_id=?""", (row["id"],)).fetchone()
        if scope and role == "review":
            result["hold_scope"] = dict(scope)
    if role == "review":
        result["review_plan"] = review_plan(c, row)
        if row["link_kind"] == "term":
            from . import participation
            result["participation"] = participation.detail(c, row["id"], protection, now)
            if result["participation"] and result["participation"].get("review_at"):
                result["decision_due"] = min(result["decision_due"], result["participation"]["review_at"])
    elif role == "filer":
        decision = c.execute("""SELECT result,maximum,expires,allow_restricted FROM review_decisions
            WHERE case_id=? ORDER BY round DESC LIMIT 1""", (row["id"],)).fetchone()
        if decision:
            result["authorization"] = dict(decision)


def reported(c, row, now):
    """Filing queues triage but never issues a hold or resets an earlier deadline."""
    if row["link_kind"] != "need" or not linked(c, row):
        return
    from .support import get
    n = get(c, row["link_id"])
    if n["grant_amount"] and n["status"] in ("open", "finalized"):
        bound(c, n, now, "private report")


def disqualify(c, row, actor, authority, basis, now):
    if row["link_kind"] == "need" and linked(c, row):
        from .support import get
        _conflict(c, get(c, row["link_id"]), actor, authority, basis, now, row["id"])


def remedy(c, row, who, action, note, now):
    require_current(c)
    if not linked(c, row):
        raise DomainError("This remedy requires a policy 6 case.", 409)
    if review_plan(c, row):
        raise DomainError("Record the separate payment review, including any emergency maximum.", 409)
    if action == "material_conflict":
        if row["link_kind"] != "need" or not row["respondent"] or not row["evidence"]:
            raise DomainError("A named authorizing actor and private request evidence are required.", 409)
        from .support import get
        n = get(c, row["link_id"])
        if n["applicant"] == row["respondent"]:
            raise DomainError("A beneficiary already cannot authorize their own grant.", 409)
        _conflict(c, n, row["respondent"], who, note, now, row["id"])
    elif row["link_kind"] == "term":
        from . import participation
        participation.decide(c, row["id"], row["round"], who, action, note, now)
    elif action in RELIEF:
        raise DomainError("This remedy requires a matching relief or contribution case.", 409)


def enforce_deadline(c, row, now):
    # A late decision is still evidence. It cannot revive an expired payment.
    if row["link_kind"] != "need":
        return
    from . import support, fair
    n = support.get(c, row["link_id"])
    if n["status"] in ("open", "finalized"):
        deadline = c.execute("SELECT MIN(deadline) FROM fair_blocks WHERE need=?", (n["id"],)).fetchone()[0]
        if deadline and now >= deadline:
            issue = blocker(c, support.get_term(c, n["term"]), n, now)
            if issue:
                fair.cancel(c, n, now, issue)


def log_escalation(c, row, actor, role, now):
    if role == "review" and linked(c, row):
        require_current(c)
        _access(c, row["id"], actor, role, "escalation", now)
