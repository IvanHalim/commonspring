"""Operator-only diagnostics, emergency stop and independent recovery reviews."""
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from typing import Literal

from cryptography.fernet import InvalidToken
from fastapi import Depends
from pydantic import Field

from . import recovery
from .db import require_current
from .domain import DomainError, uid
from .schemas import Model
from .security import hash_token


class Review(Model):
    note: str = Field(min_length=10, max_length=300)


class Emergency(Review):
    action: Literal["pause", "resume"]


class FactorReview(Model):
    target: str = Field(min_length=1, max_length=80)
    identity_check: Literal[True]
    reference: str = Field(pattern=r"^[a-zA-Z0-9_-]{12,80}$")
    review: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


MINIMUM = {"stewards":3, "operators":2, "custodians":2, "reviewers":2, "substitutes":1}


def roles_from_file(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != set(MINIMUM) | {"circle"} or not data["circle"]:
        raise ValueError("Supply one circle and every role group in the appointment file.")
    seen = set()
    for group, required in MINIMUM.items():
        ids = data[group]
        if not isinstance(ids, list) or len(ids)<required:
            raise ValueError(f"Missing appointments for {group}.")
        for account in ids:
            if not isinstance(account, str) or not account.strip() or account in seen:
                raise ValueError("Each operational role requires a separate named account.")
            seen.add(account)
    return data


def appointments(c, roles):
    if not roles:
        return False
    circle = roles["circle"]
    configured = c.execute("SELECT circle FROM pilot_limits").fetchone()[0]
    if configured and configured != circle:
        return False
    for group in MINIMUM:
        for account in roles[group]:
            if not c.execute("SELECT 1 FROM factors WHERE user_id=? AND active", (account,)).fetchone():
                return False
            member = c.execute("SELECT role FROM memberships WHERE circle_id=? AND user_id=? AND active",
                               (circle, account)).fetchone()
            if group == "stewards" and (not member or member[0] != "steward"):
                return False
            if group == "reviewers" and (not member or member[0] != "member" or not c.execute(
                    "SELECT 1 FROM reviewers WHERE circle_id=? AND user_id=?", (circle, account)).fetchone()):
                return False
    return True


def heartbeat(s, now):
    with s.db.transaction(True) as c:
        c.execute("UPDATE recovery_state SET worker_at=? WHERE worker_at IS NULL OR worker_at<=?", (now, now-30))
        c.execute("DELETE FROM factor_fragments WHERE expires<=?", (now,))


def _unresolved(c):
    return c.execute("""SELECT count(*) FROM intents WHERE sent IS NOT NULL
        AND state NOT IN ('failed','confirmed','returned','refunded')""").fetchone()[0]


def health(s, roles):
    from . import money
    with s.db.transaction() as c:
        def count(query, *args):
            return c.execute(query, args).fetchone()[0]
        now = s.now()
        worker = count("SELECT worker_at FROM recovery_state")
        try:
            last = recovery.verified_tip(c)
            healthy = last is not None and 0 <= int(time.time())-last < 3600
        except (OSError, ValueError, KeyError, InvalidToken):
            last, healthy = count("SELECT at FROM recovery_state"), False
        mode = "checkpointed" if last else "snapshot only"
        if count("SELECT restored FROM environment") is not None:
            mode = "reconstructed" if recovery.reconstructed(c) else "quarantined"
        budget = money.sponsor(c)
        return dict(
            worker_at=worker, worker_stale=worker is None or not 0<=now-worker<=120,
            overdue_votes=count("""SELECT count(*) FROM needs WHERE decision='voting'
                                AND status='open' AND closes_at<=?""", now),
            overdue_funding=count("""SELECT count(*) FROM needs WHERE status IN ('draft','open','finalized')
                                  AND deadline<=? AND decision!='archived'""", now),
            overdue_reviews=count("""SELECT count(*) FROM cases WHERE stage IN ('assigned','reviewing','conflict','escalated')
                                  AND due_at<=?""", now)
                            + count("SELECT count(*) FROM exit_requests WHERE status='pending' AND requested<=?", now-72*3600),
            uncertain=_unresolved(c)+count("SELECT count(*) FROM source_claims WHERE state='unknown'"),
            differences=count("SELECT count(*) FROM findings WHERE severity='material' AND state!='resolved'"),
            sponsor_available=budget["available"], sponsor_reserved=budget["reserved"],
            backup_at=last, backup_ok=healthy, recovery_mode=mode,
            unresolved_releases=count("""SELECT count(*) FROM ownership_totals b JOIN terms t ON t.id=b.term
                JOIN participants p ON p.term=b.term AND p.user_id=b.owner
                WHERE (t.ends<=? OR t.state='ended' OR p.exited IS NOT NULL) AND b.committed>0""", now),
            paused=bool(count("SELECT count(*) FROM pauses WHERE scope='account'")),
            appointments_ready=appointments(c, roles))


def _resume_checks(s, c, since, previous_run, pay=None):
    from . import money, batches
    # A failed process can leave child reservations before the single parent
    # dispatch claim. Verify every attempted child under its original identity.
    # Unknown child results and all submitted parents still block resumption.
    verified = 0
    if pay and pay.supports_member_accounts():
        rows = c.execute("""SELECT i.*,x.transfer FROM intents i JOIN term_intents x ON x.intent=i.id
            WHERE i.sent IS NOT NULL AND i.kind='payout' AND x.transfer IS NOT NULL
            AND i.state IN ('uncertain','pending') AND NOT EXISTS (
            SELECT 1 FROM batch_dispatch b WHERE b.transfer=x.transfer)""").fetchall()
        for item in rows:
            if batches.verify_interrupted(pay,c,item,item["transfer"]):
                verified += 1
    if _unresolved(c) != verified or c.execute("SELECT 1 FROM source_claims WHERE state='unknown'").fetchone():
        raise DomainError("Resolve uncertain sources and transfers by their original references.", 409)
    if c.execute("SELECT 1 FROM findings WHERE severity='material' AND state!='resolved'").fetchone():
        raise DomainError("Resolve material statement differences before resuming.", 409)
    if s.db.mode != "simulation":
        latest = c.execute("SELECT * FROM runs WHERE rowid>? ORDER BY rowid DESC LIMIT 1", (previous_run,)).fetchone()
        opened = c.execute("SELECT opened FROM environment").fetchone()[0]
        posted = c.execute("SELECT COALESCE(MAX(recorded),0) FROM movements").fetchone()[0]
        if (not latest or latest["state"] != "matched" or not latest["complete"]
                or latest["start"] > opened or latest["end"] < max(since, s.now()-86400, posted)):
            raise DomainError("Run a full matched comparison after the last movement and pause.", 409)
    # Materialized titles must agree exactly with the immutable source journal.
    if c.execute("""WITH actual AS (
             SELECT term,owner,SUM(amount) balance,SUM(locked) committed FROM ownership_entries GROUP BY term,owner)
        SELECT 1 FROM actual a LEFT JOIN ownership_totals t USING(term,owner)
        WHERE t.balance IS NOT a.balance OR t.committed IS NOT a.committed
        UNION ALL SELECT 1 FROM ownership_totals t LEFT JOIN actual a USING(term,owner)
        WHERE a.term IS NULL LIMIT 1""").fetchone() or any(not money._solvent(c, row[0]) for row in
                c.execute("SELECT DISTINCT term FROM ownership_totals")):
        raise DomainError("Reconcile title postings and reservations before resuming.", 409)
    if money.sponsor(c)["available"] < 0:
        raise DomainError("Resolve the sponsor fee deficit before resuming.", 409)


def emergency(s, who, action, note):
    with s.db.transaction(True) as c:
        now = s.now()
        pause = c.execute("SELECT * FROM pauses WHERE scope='account'").fetchone()
        if action == "pause":
            if pause:
                raise DomainError("The account already has a hold. Keep the original review.", 409)
            c.execute("INSERT INTO pauses VALUES('account','Emergency review','emergency',?)", (now,))
            c.execute("""INSERT INTO emergency_stops(operator,started,reason,previous_run)
                      SELECT ?,?,?,COALESCE(MAX(rowid),0) FROM runs""",
                      (who, now, s.protection.encrypt(note)))
        else:
            require_current(c)
            stop = c.execute("SELECT * FROM emergency_stops WHERE cleared IS NULL").fetchone()
            if not pause or pause["actor"]!="emergency" or not stop or stop["operator"]==who:
                raise DomainError("Another operator must review an active emergency pause.", 409)
            _resume_checks(s, c, stop["started"], stop["previous_run"])
            c.execute("UPDATE emergency_stops SET cleared=?,reviewer=?,resolution=? WHERE id=?",
                      (now, who, s.protection.encrypt(note), stop["id"]))
            c.execute("DELETE FROM pauses WHERE scope='account' AND actor='emergency'")
        c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES(?,?,'account',?)", (who,"emergency "+action,now))
        return {"paused":action=="pause"}


def review_reconstruction(s, recon, who, note):
    recon.operator(who)
    with s.db.transaction(True) as c:
        current = c.execute("SELECT * FROM reconstructions WHERE completed IS NULL").fetchone()
        if not current or c.execute("SELECT restored FROM environment").fetchone()[0] is None:
            raise DomainError("No authenticated reconstruction available.", 409)
        _resume_checks(s, c, current["started"], current["previous_run"], recon.pay)
        recovery.verify_rebuilt(c, current)
        now = s.now()
        c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES(?,?,'reconstruction',?)",
                  (who,"reviewed "+hash_token(note),now))
        first = current["first_operator"]
        if not first or current["first_at"] <= now-3600 or first not in recon.operators:
            c.execute("UPDATE reconstructions SET first_operator=?,first_at=? WHERE completed IS NULL", (who,now))
            return {"status":"awaiting second review"}
        if first == who:
            raise DomainError("A different operator must independently review the evidence.", 403)
        c.execute("UPDATE reconstructions SET second_operator=?,completed=? WHERE completed IS NULL", (who,now))
        c.execute("UPDATE environment SET restored=NULL,cleared=?", (now,))
        c.execute("DELETE FROM pauses WHERE scope='account' AND actor='reconstruction'")
        return {"status":"resumed"}


def factor_review(s, roles, who, data):
    """Two witnesses each hand a different one-time fragment to the member."""
    if not roles or who not in roles["custodians"] or data.target == who:
        raise DomainError("Requires an independent identity recovery custodian.", 403)
    with s.db.transaction(True) as c:
        require_current(c)
        now = s.now()
        target = data.target
        factor = c.execute("SELECT secret FROM factors WHERE user_id=? AND active", (target,)).fetchone()
        if not factor:
            raise DomainError("An enrolled account is required.", 409)
        fingerprint = hashlib.sha256(factor[0]).hexdigest()
        proof = hash_token(data.reference)
        if c.execute("SELECT 1 FROM factor_reviews WHERE first_proof=? OR second_proof=?", (proof,proof)).fetchone():
            raise DomainError("Record a distinct identity check.", 409)
        fragment = secrets.token_hex(16)
        if not data.review:
            if c.execute("SELECT 1 FROM factor_fragments WHERE target=? AND expires>?", (target,now)).fetchone():
                raise DomainError("An unexpired identity review already exists.", 409)
            request = uid()
            c.execute("""INSERT INTO factor_reviews(id,target,first_reviewer,first_proof,fingerprint,opened)
                         VALUES(?,?,?,?,?,?)""", (request,target,who,proof,fingerprint,now))
            c.execute("INSERT OR REPLACE INTO factor_fragments VALUES(?,?,?,NULL,?)",
                      (target,request,hash_token(fragment),now+1800))
            return {"review":request,"first_fragment":fragment,"expires":now+1800}
        first = c.execute("""SELECT f.first_reviewer,x.first_hash FROM factor_reviews f
                   JOIN factor_fragments x ON x.request=f.id AND x.target=f.target
                   WHERE f.id=? AND f.target=? AND f.completed IS NULL AND f.fingerprint=? AND x.expires>?""",
                          (data.review,target,fingerprint,now)).fetchone()
        if not first or first[0] not in roles["custodians"] or first[0] == who:
            raise DomainError("Another appointed custodian must review the same current request.", 409)
        c.execute("UPDATE factor_reviews SET second_reviewer=?,second_proof=?,completed=? WHERE id=?",
                  (who,proof,now,data.review))
        # Discard all standing authority, retaining MFA and password until the
        # member presents both fragments. No custodian receives the whole code.
        s.protection.invalidate(c,target)
        c.execute("DELETE FROM recovery_codes WHERE user_id=?", (target,))
        c.execute("INSERT OR REPLACE INTO factor_quarantine VALUES(?,?)", (target,data.review))
        c.execute("INSERT INTO factor_fragments VALUES(?,?,?,?,?)",
                  (target,data.review,first[1],hash_token(fragment),now+600))
        return {"review":data.review,"second_fragment":fragment,"expires":now+600}


def add_routes(app,s,pay,recon,sensitive):
    location = os.getenv("COMMONSPRING_ROLES")
    roles = roles_from_file(location) if location else None
    app.state.custodians = frozenset(roles["custodians"]) if roles else frozenset()
    if roles:
        recon.operators = frozenset(roles["operators"])

    @app.get("/api/operations/health")
    def overview(user=Depends(sensitive)):
        recon.operator(user["id"])
        return health(s, roles)

    @app.post("/api/operations/emergency")
    def stop(data: Emergency, user=Depends(sensitive)):
        recon.operator(user["id"])
        return emergency(s, user["id"], data.action, data.note)

    @app.post("/api/operations/recover")
    def recover(data: Review, user=Depends(sensitive)):
        return review_reconstruction(s, recon, user["id"], data.note)

    @app.post("/api/operations/identity-review")
    def lost(data: FactorReview, user=Depends(sensitive)):
        return factor_review(s, roles, user["id"], data)
