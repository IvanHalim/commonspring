"""Procedural corrections for agreement-linked cases, using the existing review pool."""
from datetime import datetime, timedelta, timezone

from . import money, support, terms
from .db import require_current
from .domain import DomainError
from .support import check

KINDS = ("need", "term")
REMEDIES = ("review_again", "invalid_vote", "invalid_veto", "invalid_award")
TARGETS = dict(urgent_hours=4, working_days=2)


def due(start, urgency):
    if urgency == "urgent":
        return start + TARGETS["urgent_hours"] * 3600
    date = datetime.fromtimestamp(start, timezone.utc)
    count = TARGETS["working_days"]
    while count:
        date += timedelta(days=1)
        if date.weekday() < 5:
            count -= 1
    return int(date.timestamp())


def link(c, user, circle, kind, key):
    n = support.get(c, key) if kind == "need" else None
    t = support.get_term(c, n["term"] if n else key)
    check(t["circle_id"] == circle, "Linked record unavailable.", 404)
    live = support.participant(c, t, user)
    if n:
        people = money.parties(c, key) | {n["applicant"]}
        check(user in people or (live and ((not n["private"] and n["verification"] == "verified")
              or user in support.reviewers(c, n))), "Request unavailable.", 404)
        people.update(r[0] for r in c.execute("SELECT voter FROM electorate WHERE need=? AND choice IS NOT NULL", (key,)))
        people.update(r[0] for r in c.execute("""SELECT actor FROM need_events WHERE need=?
            AND event IN ('verify','more','deny','recuse')""", (key,)))
        return people
    check(live or c.execute("""SELECT 1 FROM participants WHERE term=? AND user_id=? UNION ALL
          SELECT 1 FROM term_acceptances WHERE term=? AND user_id=?""", (key, user, key, user)).fetchone()
          or (t["state"] in ("proposed", "draft", "ready") and c.execute(
              "SELECT 1 FROM memberships WHERE circle_id=? AND user_id=? AND active", (circle, user)).fetchone()),
          "Agreement unavailable.", 404)
    return set()


def record(c, row):
    kind, key = row["link_kind"], row["link_id"]
    need = key if kind == "need" else None
    t = support.get_term(c, support.get(c, need)["term"] if need else key)
    c.execute("INSERT INTO review_links(case_id,term,version,need) VALUES(?,?,?,?)",
              (row["id"], t["id"], t["version"], need))
    if need:
        # An assigned reviewer must not acquire a voting interest during a live review.
        # Future votes and gifts check the assignment inside the same write transaction.
        check(support.get(c, need)["submitted"] is not None, "Submit the draft before linking it.")


def procedure(c, row):
    link = c.execute("SELECT * FROM review_links WHERE case_id=?", (row["id"],)).fetchone()
    text = f"Circle agreement version {link['version']}. Assess the linked evidence and procedure. Record what you checked."
    if link["need"]:
        n = support.get(c, link["need"])
        v = support.tally(c, n["id"])
        text += (f" {n['category']} · {n['period']} · {n['verification']} · {n['decision']} · {n['status']}."
                 f" {v['yes']} yes, {v['no']} no, {v['abstain']} abstained. "
                 f"Payment hold {'active' if n['held'] else 'absent'}.")
        exercise = c.execute("SELECT reason FROM exercises WHERE need=? AND invalid_case IS NULL", (n["id"],)).fetchone()
        if exercise:
            text += " Private explanation for the veto — " + exercise[0]
    return text


def hold(c, row, reviewer, action, note, now):
    require_current(c)
    check(row["link_kind"] == "need" and row["stage"] in ("reviewing", "decided"),
          "A linked request in active review is required.")
    check(len(note) >= 10, "Record the risk or the evidence clearing it.")
    key = row["link_id"]
    n = support.get(c, key)
    if action == "hold":
        check(n["status"] in ("open", "finalized"), "Payment is closed or has already been submitted.")
        check(c.execute("INSERT OR IGNORE INTO safety_holds VALUES(?,?,?,?,?,NULL)",
                        (row["id"], key, reviewer, note, now)).rowcount, "A hold was already recorded in this case.")
    else:
        check(c.execute("UPDATE safety_holds SET released=? WHERE case_id=? AND released IS NULL",
                        (now, row["id"])).rowcount, "This case has no unresolved hold.")
    c.execute("UPDATE needs SET held=EXISTS(SELECT 1 FROM safety_holds WHERE need=? AND released IS NULL) WHERE id=?",
              (key, key))
    support.event(c, key, reviewer, action, now, row["id"])
    support.notify(c, n, [n["applicant"]], action+row["id"], now, "The payment safety review changed.")


def validate(c, row, remedy):
    if remedy not in REMEDIES:
        return
    check(row["link_kind"] == ("term" if remedy == "invalid_award" else "need"), "Choose the correct linked record.")
    check(row["evidence"].strip(), "Private procedural evidence is required.")
    key, who = row["link_id"], row["respondent"] or row["filer"]
    if remedy == "invalid_award":
        check(c.execute("""SELECT 1 FROM tokens WHERE user_id=? AND source=? AND flagged=1
              AND invalidated IS NULL""", (who, key)).fetchone(), "There is no source discrepancy to correct.")
        return
    n = support.get(c, key)
    if remedy == "review_again":
        check(n["decision"] == "rejected" or n["verification"] == "denied",
              "Fresh review requires a rejected or denied application.")
    if remedy == "invalid_veto":
        ex = c.execute("""SELECT e.voter,t.invalidated FROM exercises e JOIN commitments m
            ON m.term=e.term AND m.user_id=e.voter JOIN tokens t ON t.id=m.token
            WHERE e.need=? AND e.invalid_case IS NULL""", (key,)).fetchone()
        check(ex and (ex["invalidated"] is not None or
                      (row["category"] == "misuse" and row["filer"] == ex["voter"])),
              "Only proven invalid eligibility or the holder's own compromised-account report can qualify.")
    if remedy == "invalid_vote":
        check(row["category"] == "misuse" and n["decision"] != "vetoed"
              and n["status"] in ("open", "insufficient") and c.execute("""SELECT 1 FROM electorate
              WHERE need=? AND voter=? AND choice IS NOT NULL AND invalid_case IS NULL""",
              (key, row["filer"])).fetchone(), "Only an unsettled ballot reported by its voter can be invalidated.")


def complete(c, row, reviewer, note, now):
    require_current(c)
    check(len(note) >= 10, "Record the evidence and outcome of the review.")
    check(not c.execute("SELECT 1 FROM safety_holds WHERE case_id=? AND released IS NULL",
                        (row["id"],)).fetchone(), "Resolve this case's payment hold before closure.")
    key, case, remedy = row["link_id"], row["id"], row["remedy"]
    if remedy not in REMEDIES:
        return
    validate(c, row, remedy)
    if remedy == "invalid_award":
        terms.correct_award(c, key, row["respondent"] or row["filer"], now, case)
    else:
        n = support.get(c, key)
        if remedy == "invalid_veto":
            voter = c.execute("SELECT voter FROM exercises WHERE need=?", (key,)).fetchone()[0]
            terms.correct_use(c, n["term"], voter, key, now, case)
            c.execute("UPDATE exercises SET invalid_case=? WHERE need=?", (case, key))
        elif remedy == "invalid_vote":
            c.execute("UPDATE electorate SET invalid_case=? WHERE need=? AND voter=?", (case, key, row["filer"]))
        # No previous ballot, signature or allocation authorizes a changed payment.
        # A completed hybrid payout retains its exact original sources.
        if n["status"] == "open":
            support.expire(c, n, now, "cancelled")
        if n["status"] not in ("paid", "submitted", "uncertain", "finalized", "reversed"):
            c.execute("UPDATE needs SET decision='invalid',cooldown_until=NULL WHERE id=?", (key,))
        support.event(c, key, reviewer, remedy, now, case)
        support.notify(c, n, [n["applicant"]], remedy+case, now, "A procedural review was recorded. New funding needs fresh approval.")
    c.execute("UPDATE review_links SET corrected=?,authority=?,reason=? WHERE case_id=?", (now, reviewer, note, case))
