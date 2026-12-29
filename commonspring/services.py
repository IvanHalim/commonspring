"""Business rules live here, outside HTTP and the interface.

All mutations take a SQLite BEGIN IMMEDIATE lock before checking balances,
membership, request state or uniqueness. No balance is stored separately.
"""

import json
import math
import sqlite3
import time
from datetime import datetime, timezone

from .security import hash_password, hash_token, random_token, verify_password


from .domain import DomainError, uid
from . import agreements
from .authority import Authority
from .community import Community
from .cases import Cases


from .governance import Governance
from .payments import provider_funds,totals
from .protection import Protection


class Service(Authority, Community, Cases, Governance):
    def __init__(self, db, clock=None):
        self.db = db
        self.clock = clock or time.time
        self.protection = Protection(self)
        self.dummy_password = hash_password("unused-timing-equalizer")

    def now(self):
        return int(self.clock())

    @staticmethod
    def public_user(row):
        return {key: row[key] for key in ("id", "name", "email")}

    def register(self, data):
        password = hash_password(data.password)
        user_id = uid()
        try:
            with self.db.transaction(write=True) as conn:
                conn.execute("INSERT INTO users VALUES (?,?,?,?,?)", (
                    user_id, data.name, data.email.lower(), password, self.now()))
        except sqlite3.IntegrityError as exc:
            raise DomainError("That address is already registered.", 409) from exc
        return {"id": user_id, "name": data.name, "email": data.email.lower()}

    def login(self, email, password, *, evidence=False):
        email = email.strip().lower()
        now = self.now()
        with self.db.transaction() as conn:
            attempt = conn.execute("SELECT * FROM login_attempts WHERE email=?", (email,)).fetchone()
            if attempt and attempt["window_start"] > now - 900 and attempt["failures"] >= 8:
                raise DomainError("Too many attempts. Try again after 15 minutes.", 429)
            row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        valid = verify_password(password, row["password_hash"] if row else self.dummy_password)
        with self.db.transaction(write=True) as conn:
            if valid and row:
                conn.execute("DELETE FROM login_attempts WHERE email=?", (email,))
            else:
                conn.execute("""INSERT INTO login_attempts VALUES (?,1,?)
                    ON CONFLICT(email) DO UPDATE SET
                    failures=CASE WHEN window_start<=? THEN 1 ELSE failures+1 END,
                    window_start=CASE WHEN window_start<=? THEN excluded.window_start ELSE window_start END""",
                    (email, now, now - 900, now - 900))
        if not valid or not row:
            raise DomainError("The email or password is incorrect.", 401)
        return (self.public_user(row),row["password_hash"]) if evidence else self.public_user(row)

    def create_session(self, user_id, verified=False, check_factor=False, credential=None):
        token, csrf = random_token(), random_token()
        with self.db.transaction(write=True) as conn:
            if isinstance(credential, tuple):
                credential, proof = credential
                self.protection.check_factor(conn,user_id,proof)
            if credential and conn.execute("SELECT password_hash FROM users WHERE id=?",(user_id,)).fetchone()[0]!=credential:
                raise DomainError("Credentials changed. Sign in again.",401)
            if check_factor and bool(conn.execute("SELECT 1 FROM factors WHERE user_id=? AND active",(user_id,)).fetchone())!=verified:
                raise DomainError("Account protection changed. Sign in again.",401)
            conn.execute("DELETE FROM sessions WHERE expires_at<=?", (self.now(),))
            conn.execute("INSERT INTO sessions VALUES (?,?,?,?)", (
                hash_token(token), user_id, csrf, self.now() + 12 * 3600))
            conn.execute("INSERT INTO session_proof VALUES(?,?,?,?)", (hash_token(token),uid(),self.now(),self.now() if verified else None))
        return token, csrf

    def session(self, token):
        if not token:
            return None
        with self.db.transaction() as conn:
            row = conn.execute("""SELECT users.*,sessions.csrf_token FROM sessions
                JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires_at>?""",
                (hash_token(token), self.now())).fetchone()
            if row:
                return {"user": self.public_user(row), "csrf_token": row["csrf_token"]}
        return None

    def logout(self, token):
        with self.db.transaction(write=True) as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (hash_token(token),))

    def _access(self, conn, user_id, circle_id, steward=False):
        row = conn.execute("""SELECT c.*,m.role FROM circles c JOIN memberships m
            ON c.id=m.circle_id WHERE c.id=? AND m.user_id=? AND m.active=1""",
            (circle_id, user_id)).fetchone()
        if not row:
            raise DomainError("Circle not found or membership is inactive.", 404)
        if steward and row["role"] != "steward":
            raise DomainError("A circle steward must perform this action.", 403)
        return row

    def _request(self, conn, user_id, request_id, steward=False):
        req = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
        if not req:
            raise DomainError("Request not found.", 404)
        circle = self._access(conn, user_id, req["circle_id"], steward)
        return req, circle

    def _audit(self, conn, circle_id, actor, event, target=None, details=None):
        conn.execute("INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)", (
            uid(), circle_id, actor, event, target, json.dumps(details or {}, sort_keys=True), self.now()))

    def _notify(self, conn, circle_id, message, request_id=None, only=None):
        members = conn.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active=1", (circle_id,))
        for member in members:
            if only is None or member["user_id"] in only:
                conn.execute("INSERT INTO notifications(id,user_id,circle_id,request_id,message,created_at,read_at) VALUES (?,?,?,?,?,?,NULL)", (
                    uid(), member["user_id"], circle_id, request_id, message, self.now()))

    @staticmethod
    def _funds(conn, circle, summary=False):
        if conn.execute("SELECT mode FROM environment").fetchone()[0] != "simulation":
            return provider_funds(conn,circle,summary)
        if summary:
            balance,inflow,payouts,fees,reversals=totals(conn,circle["id"])
        else:
            balance = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=?", (circle["id"],)).fetchone()[0]
            inflow = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='contribution'", (circle["id"],)).fetchone()[0]
            payouts = -conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='payout'", (circle["id"],)).fetchone()[0]
            reversals = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='reversal'", (circle["id"],)).fetchone()[0]
        reserved = conn.execute("SELECT COALESCE(SUM(amount),0) FROM requests WHERE circle_id=? AND status='approved'", (circle["id"],)).fetchone()[0]
        return {"balance": balance, "committed": reserved,
                "reserve_target": circle["reserve_floor"],
                "protected_reserve": min(circle["reserve_floor"], max(0, balance - reserved)),
                "available": max(0, balance - reserved - circle["reserve_floor"]),
                "contributions": inflow, "payouts": payouts, "corrections": reversals,
                "reconciled": balance == inflow - payouts + reversals and balance >= reserved >= 0}

    @staticmethod
    def essential_backlog(c):
        return c.execute("""SELECT (SELECT COUNT(*) FROM inbox WHERE state='queued')+
            (SELECT COUNT(*) FROM intents WHERE state IN ('queued','uncertain','settling','return_pending'))""").fetchone()[0]

    def circles(self, user_id):
        with self.db.transaction() as conn:
            rows = conn.execute("""SELECT c.id,c.name,c.description,m.role FROM circles c
                JOIN memberships m ON c.id=m.circle_id WHERE m.user_id=? AND m.active=1
                ORDER BY c.created_at,c.id""", (user_id,))
            return [dict(row) for row in rows]

    def create_circle(self, user_id, data):
        circle_id = uid()
        with self.db.transaction(write=True) as conn:
            from .limits import exclude_founding
            exclude_founding(conn)
            conn.execute("INSERT INTO circles VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                circle_id, data.name, data.description, data.monthly_contribution,
                data.reserve_floor, data.request_cap, data.quorum_pct, data.approval_pct,
                data.voting_hours, data.member_cap, self.now()))
            conn.execute("INSERT INTO memberships VALUES (?,?,'steward',1,?,?)", (
                circle_id, user_id, self.now(), self.now()))
            circle = self._access(conn, user_id, circle_id)
            conn.execute("INSERT INTO case_contacts VALUES (?,?,?)", (circle_id,user_id,uid()))
            agreements.snapshot(conn, circle, data.version,self.db.mode)
            agreements.record(conn, circle_id, user_id, self.now())
            conn.execute("INSERT INTO governance VALUES (?,0)", (circle_id,))
            self._audit(conn, circle_id, user_id, "circle.created", circle_id)
        return {"id": circle_id}

    def create_invite(self, user_id, circle_id):
        token = random_token()
        expires = self.now() + 7 * 86400
        with self.db.transaction(write=True) as conn:
            self._access(conn, user_id, circle_id, True)
            conn.execute("INSERT INTO invites VALUES (?,?,?,?,NULL)", (
                hash_token(token), circle_id, user_id, expires))
            self._audit(conn, circle_id, user_id, "invite.created")
        return {"token": token, "expires_at": expires}

    def invite_preview(self, token):
        with self.db.transaction() as conn:
            row = conn.execute("""SELECT c.* FROM circles c JOIN invites i ON c.id=i.circle_id
                WHERE i.token_hash=? AND i.used_by IS NULL AND i.expires_at>?""",
                (hash_token(token), self.now())).fetchone()
            if not row:
                raise DomainError("This invitation is invalid, expired, or already used.", 404)
            return dict(row, agreement=self._agreement(conn, row["id"], agreements.current(conn,row["id"])))

    def join(self, user_id, token, version):
        with self.db.transaction(write=True) as conn:
            invite = conn.execute("SELECT * FROM invites WHERE token_hash=? AND used_by IS NULL AND expires_at>?", (
                hash_token(token), self.now())).fetchone()
            if not invite:
                raise DomainError("This invitation is invalid, expired, or already used.", 404)
            circle = conn.execute("SELECT * FROM circles WHERE id=?", (invite["circle_id"],)).fetchone()
            if version != agreements.current(conn,circle["id"]):
                raise DomainError("Review the current agreement before joining.",409)
            current = conn.execute("SELECT active FROM memberships WHERE circle_id=? AND user_id=?", (circle["id"], user_id)).fetchone()
            if conn.execute("SELECT 1 FROM restrictions WHERE circle_id=? AND user_id=?", (circle["id"], user_id)).fetchone():
                raise DomainError("Use your private case to appeal the restriction.", 403)
            if current and current["active"]:
                raise DomainError("You already belong to this circle.", 409)
            count = conn.execute("SELECT COUNT(*) FROM memberships m WHERE circle_id=? AND (active=1 OR EXISTS (SELECT 1 FROM restrictions r WHERE r.circle_id=m.circle_id AND r.user_id=m.user_id))", (circle["id"],)).fetchone()[0]
            if count >= circle["member_cap"]:
                raise DomainError("This circle has reached its member limit.", 409)
            if conn.execute("PRAGMA user_version").fetchone()[0] >= 5:
                from .limits import check_roster
                check_roster(conn,count+1)
            # Rejoining starts a new membership period and never restores stewardship.
            conn.execute("""INSERT INTO memberships VALUES (?,?,'member',1,?,?)
                ON CONFLICT(circle_id,user_id) DO UPDATE SET active=1,role='member',
                joined_at=excluded.joined_at,accepted_at=excluded.accepted_at""",
                (circle["id"], user_id, self.now(), self.now()))
            conn.execute("INSERT OR IGNORE INTO case_contacts VALUES (?,?,?)", (circle["id"],user_id,uid()))
            agreements.record(conn, circle["id"], user_id, self.now())
            conn.execute("UPDATE invites SET used_by=? WHERE token_hash=?", (user_id, hash_token(token)))
            self._audit(conn, circle["id"], user_id, "member.joined")
            return {"id": circle["id"]}

    def leave(self, user_id, circle_id):
        with self.db.transaction(write=True) as conn:
            circle = self._access(conn, user_id, circle_id)
            members = conn.execute("SELECT user_id,role FROM memberships WHERE circle_id=? AND active=1", (circle_id,)).fetchall()
            current = conn.execute("""SELECT t.policy_version FROM terms t JOIN participants p ON t.id=p.term
                WHERE t.circle_id=? AND p.user_id=? AND t.state IN ('active','ended')
                ORDER BY t.version DESC LIMIT 1""", (circle_id,user_id)).fetchone()
            if (circle["role"] == "steward" and len(members) > 1
                    and sum(m["role"] == "steward" for m in members) < 2
                    and (not current or current[0] != 6)):
                raise DomainError("Appoint another steward before leaving so the remaining members can manage the circle.", 409)
            from . import terms, support
            now = self.now()
            terms.membership_left(conn, circle_id, user_id, now)
            support.depart(conn, circle_id, user_id, now)
            close_membership(conn, circle_id, user_id, now, service=self)
        return {"ok": True}

    def contribute(self, user_id, circle_id, amount, reference):
        if self.db.mode!="simulation":
            raise DomainError("Manual contributions require a simulation database.",409)
        if type(amount) is not int or not 0 < amount <= 1_000_000_000_000:
            raise DomainError("Contribution must be a positive whole rupiah amount.")
        with self.db.transaction(write=True) as conn:
            from .limits import exclude_founding
            exclude_founding(conn)
            self._access(conn, user_id, circle_id)
            old = conn.execute("SELECT * FROM ledger WHERE circle_id=? AND actor_id=? AND reference=?", (circle_id, user_id, reference)).fetchone()
            if old:
                if old["kind"] != "contribution" or old["amount"] != amount:
                    raise DomainError("That contribution reference was used for different details.", 409)
                return {"id": old["id"], "replayed": True}
            entry_id = uid()
            conn.execute("INSERT INTO ledger VALUES (?,?,?,?,NULL,'contribution',?,?,NULL,'',?)", (
                entry_id, circle_id, user_id, user_id, amount, reference, self.now()))
            self._audit(conn, circle_id, user_id, "contribution.recorded", entry_id, {"amount": amount})
        return {"id": entry_id, "replayed": False}

    def create_request(self, user_id, circle_id, data):
        with self.db.transaction(write=True) as conn:
            from .limits import exclude_founding
            exclude_founding(conn)
            circle = self._access(conn, user_id, circle_id)
            policy = self.policy(conn,circle_id)
            if policy["version"] and not conn.execute("SELECT 1 FROM policy_consents WHERE circle_id=? AND member=? AND version=?", (circle_id,user_id,policy["version"])).fetchone():
                raise DomainError("Review and accept the prospective rules before starting a new request.",409)
            if data.amount > policy["request_cap"]:
                raise DomainError("The requested amount exceeds the circle's assistance cap.")
            voters = conn.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active=1 AND user_id!=?", (circle_id, user_id)).fetchall()
            if len(voters) < 2:
                raise DomainError("At least three active members are needed to submit an assistance request.", 409)
            active = conn.execute("SELECT id FROM requests WHERE circle_id=? AND applicant_id=? AND status IN ('voting','approved','unfunded')", (circle_id, user_id)).fetchone()
            if active:
                raise DomainError("Resolve or withdraw your existing open request first.", 409)
            if data.reconsideration_of:
                prior, _ = self._request(conn, user_id, data.reconsideration_of)
                if prior["circle_id"] != circle_id or prior["applicant_id"] != user_id:
                    raise DomainError("Only your own request in this circle can be reconsidered.", 403)
                if prior["status"] not in ("rejected", "expired") or prior["reconsideration_of"]:
                    raise DomainError("Reconsideration is available once for an original rejected or expired request.", 409)
                if conn.execute("SELECT 1 FROM requests WHERE reconsideration_of=?", (prior["id"],)).fetchone():
                    raise DomainError("A reconsideration already exists for this request.", 409)
            request_id = uid()
            conn.execute("""INSERT INTO requests
                (id,circle_id,applicant_id,title,category,summary,private_details,share_name,
                 amount,status,created_at,closes_at,quorum_pct,approval_pct,reserve_floor,reconsideration_of)
                VALUES (?,?,?,?,?,?,?,?,?,'voting',?,?,?,?,?,?)""", (
                request_id, circle_id, user_id, data.title, data.category, data.summary,
                data.private_details, int(data.share_name), data.amount, self.now(),
                self.now() + circle["voting_hours"] * 3600, circle["quorum_pct"],
                circle["approval_pct"], circle["reserve_floor"], data.reconsideration_of))
            conn.execute("INSERT INTO request_policy VALUES(?,?)",(request_id,policy["version"]))
            version = agreements.current(conn,circle_id) if agreements.accepted(conn, circle_id, user_id) else 1
            conn.execute("INSERT INTO request_agreements VALUES (?,?,?)", (request_id, circle_id, version))
            conn.executemany("INSERT INTO eligible_voters (request_id,user_id) VALUES (?,?)", [(request_id, v["user_id"]) for v in voters])
            self._audit(conn, circle_id, user_id, "request.submitted", request_id, {"amount": data.amount})
            self._notify(conn, circle_id, "A new assistance request is ready for your review.", request_id)
        return {"id": request_id}

    @staticmethod
    def _tally(conn, request):
        eligible = conn.execute("SELECT COUNT(*) FROM eligible_voters WHERE request_id=?", (request["id"],)).fetchone()[0]
        counts = {"yes": 0, "no": 0, "abstain": 0}
        for row in conn.execute("SELECT choice,COUNT(*) AS n FROM votes WHERE request_id=? GROUP BY choice", (request["id"],)):
            counts[row["choice"]] = row["n"]
        total = sum(counts.values())
        decisive = counts["yes"] + counts["no"]
        counts.update({"eligible": eligible, "cast": total,
                       "quorum_required": math.ceil(eligible * request["quorum_pct"] / 100),
                       "approval_percent": round(100 * counts["yes"] / decisive, 1) if decisive else 0})
        return counts

    def vote(self, user_id, request_id, choice):
        if choice not in ("yes", "no", "abstain"):
            raise DomainError("Invalid ballot.")
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            if req["status"] != "voting" or self.now() >= req["closes_at"]:
                raise DomainError("Voting has closed.", 409)
            if not conn.execute("SELECT 1 FROM eligible_voters WHERE request_id=? AND user_id=? AND revoked=0", (request_id, user_id)).fetchone():
                raise DomainError("You are not on this request's voting roster. Applicants cannot vote on their own requests.", 403)
            conn.execute("""INSERT INTO votes VALUES (?,?,?,?) ON CONFLICT(request_id,user_id)
                DO UPDATE SET choice=excluded.choice,cast_at=excluded.cast_at""", (request_id, user_id, choice, self.now()))
            self._audit(conn, circle["id"], user_id, "vote.cast", request_id)
        return {"ok": True}

    def finalize(self, user_id, request_id):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            if req["status"] != "voting":
                return {"status": req["status"], "replayed": True}
            tally = self._tally(conn, req)
            if self.now() < req["closes_at"] and tally["cast"] < tally["eligible"]:
                raise DomainError("Wait until the deadline or until every eligible member has voted.", 409)
            decisive = tally["yes"] + tally["no"]
            if tally["cast"] < tally["quorum_required"]:
                status, reason = "expired", "The voting deadline passed without quorum."
            elif decisive == 0 or tally["yes"] * 100 < req["approval_pct"] * decisive:
                status, reason = "rejected", "The agreed approval threshold was not reached."
            elif self._funds(conn, circle)["available"] < req["amount"]:
                status, reason = "unfunded", "The vote passed, but the available fund cannot cover this request while preserving its reserve."
            else:
                status, reason = "approved", "The vote passed. Funds are reserved for this request."
            conn.execute("UPDATE requests SET status=?,decision_reason=?,decided_at=? WHERE id=?", (status, reason, self.now(), request_id))
            self._audit(conn, circle["id"], user_id, "request.decided", request_id, {"status": status, "tally": tally})
            self._notify(conn, circle["id"], f"An assistance request was decided: {status}.", request_id)
            return {"status": status, "replayed": False}

    def reserve_funds(self, user_id, request_id):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id, True)
            if req["status"] == "approved":
                return {"status": "approved", "replayed": True}
            if req["status"] != "unfunded":
                raise DomainError("Only a passed, unfunded request can be funded.", 409)
            if self._funds(conn, circle)["available"] < req["amount"]:
                raise DomainError("There are still insufficient available funds.", 409)
            conn.execute("UPDATE requests SET status='approved',decision_reason='The vote passed; funds are now reserved.' WHERE id=?", (request_id,))
            self._audit(conn, circle["id"], user_id, "request.funded", request_id)
            self._notify(conn, circle["id"], "Funds were reserved for a previously unfunded request.", request_id)
            return {"status": "approved", "replayed": False}

    @staticmethod
    def in_flight(conn,key):
        return conn.execute("SELECT 1 FROM intents WHERE request_id=? AND sent IS NOT NULL AND state NOT IN ('failed','stale')",(key,)).fetchone()

    def withdraw(self, user_id, request_id):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            if self.in_flight(conn,request_id):
                raise DomainError("A submitted payout is being verified. Its funds remain reserved.",409)
            if req["applicant_id"] != user_id:
                raise DomainError("Only the applicant can withdraw this request.", 403)
            if req["status"] not in ("voting", "approved", "unfunded"):
                raise DomainError("This request can no longer be withdrawn.", 409)
            conn.execute("UPDATE requests SET status='withdrawn',decision_reason='Withdrawn by the applicant.',decided_at=? WHERE id=?", (self.now(), request_id))
            conn.execute("UPDATE actions SET state='stale' WHERE kind='payout' AND target=? AND state='pending'", (request_id,))
            self._audit(conn, circle["id"], user_id, "request.withdrawn", request_id)
            self._notify(conn, circle["id"], "An assistance request was withdrawn; any reservation was released.", request_id)
        return {"ok": True}

    def comment(self, user_id, request_id, body, audience):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            is_private_viewer = circle["role"] == "steward" or req["applicant_id"] == user_id
            if audience == "private" and not is_private_viewer:
                raise DomainError("Private clarification is limited to the applicant and stewards.", 403)
            self._limit(conn, "comments", "author_id", user_id, self.now(), 30)
            comment_id = uid()
            conn.execute("INSERT INTO comments VALUES (?,?,?,?,?,?)", (comment_id, request_id, user_id, body, audience, self.now()))
            only = None
            if audience == "private":
                only = {req["applicant_id"]}
                only.update(r["user_id"] for r in conn.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active=1 AND role='steward'", (circle["id"],)))
            self._notify(conn, circle["id"], "A private clarification was added." if audience == "private" else "A circle discussion received a new comment.", request_id, only)
            return {"id": comment_id}

    def reminders(self, user_id, circle_id):
        with self.db.transaction(write=True) as conn:
            self._access(conn, user_id, circle_id, True)
            prior = conn.execute("SELECT MAX(created_at) FROM audit_events WHERE circle_id=? AND event='reminders.sent'", (circle_id,)).fetchone()[0]
            if prior is not None and self.now() - prior < 86400:
                raise DomainError("Contribution reminders can be sent once per 24 hours.", 429)
            self._notify(conn, circle_id, "A gentle reminder to review your monthly contribution. Speak with a steward if circumstances have changed.")
            self._audit(conn, circle_id, user_id, "reminders.sent")
        return {"ok": True}

    def notifications(self, user_id):
        with self.db.transaction() as conn:
            rows = conn.execute("""SELECT n.*,d.state AS delivery_state FROM notifications n
                LEFT JOIN deliveries d ON d.id=n.id LEFT JOIN memberships m ON
                m.circle_id=n.circle_id AND m.user_id=n.user_id
                LEFT JOIN cases c ON c.id=n.case_id LEFT JOIN requests r ON r.id=n.request_id
                WHERE n.user_id=? AND (
                (n.term_id IS NOT NULL AND EXISTS (SELECT 1 FROM participants p
                      WHERE p.term=n.term_id AND p.user_id=n.user_id))
                OR (n.case_id IS NULL AND m.active=1 AND (n.message!='A private clarification was added.'
                    OR m.role='steward' OR r.applicant_id=m.user_id)
                    AND (n.operation IS NULL OR (n.operation='correction' AND m.role='steward')
                         OR (n.operation='reconsideration' AND r.applicant_id=m.user_id)))
                OR (n.case_id IS NOT NULL AND (n.user_id IN (c.filer,c.respondent) OR
                    ((m.active=1 AND m.role='member' OR EXISTS
                         (SELECT 1 FROM independent_staff s WHERE s.actor=n.user_id AND s.circle=n.circle_id AND s.available))
                      AND (c.reviewer=n.user_id OR EXISTS
                        (SELECT 1 FROM review_challenges x WHERE x.case_id=c.id AND x.checker=n.user_id AND x.state='pending'))))))
                ORDER BY n.created_at DESC,n.rowid DESC LIMIT 100""", (user_id,))
            items = []
            for r in rows:
                if r["case_id"]:
                    try:
                        self._case_role(conn, self._case(conn, r["case_id"]), user_id)
                    except DomainError:
                        continue
                items.append(dict(r))
            return items

    def read_notifications(self, user_id):
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL", (self.now(), user_id))
        return {"ok": True}

    def _request_view(self, conn, user_id, req, circle):
        item = dict(req)
        item["agreement_version"] = conn.execute("SELECT version FROM request_agreements WHERE request_id=?", (req["id"],)).fetchone()[0]
        private = circle["role"] == "steward" or req["applicant_id"] == user_id
        item["is_applicant"] = req["applicant_id"] == user_id
        item["can_see_private"] = private
        name = conn.execute("SELECT name FROM users WHERE id=?", (req["applicant_id"],)).fetchone()[0]
        item["applicant_name"] = name if private or req["share_name"] else "Circle member"
        if not private:
            item.pop("private_details")
            item.pop("applicant_id")
        item["tally"] = self._tally(conn, req)
        eligible = bool(conn.execute("SELECT 1 FROM eligible_voters WHERE request_id=? AND user_id=? AND revoked=0", (req["id"], user_id)).fetchone())
        item["can_vote"] = eligible and req["status"] == "voting" and self.now() < req["closes_at"]
        item["can_finalize"] = req["status"] == "voting" and (self.now() >= req["closes_at"] or item["tally"]["cast"] == item["tally"]["eligible"])
        ballot = conn.execute("SELECT choice FROM votes WHERE request_id=? AND user_id=?", (req["id"], user_id)).fetchone()
        policy = conn.execute("SELECT version FROM request_policy WHERE request_id=?",(req["id"],)).fetchone()
        item["policy_version"] = policy[0] if policy else 0
        item["my_vote"] = ballot[0] if ballot else None
        item["has_reconsideration"] = bool(conn.execute("SELECT 1 FROM requests WHERE reconsideration_of=?", (req["id"],)).fetchone())
        return item

    def request_detail(self, user_id, request_id):
        with self.db.transaction() as conn:
            req, circle = self._request(conn, user_id, request_id)
            item = self._request_view(conn, user_id, req, circle)
            comments = conn.execute("""SELECT c.*,u.name AS author_name FROM comments c
                JOIN users u ON u.id=c.author_id WHERE request_id=? AND COALESCE(
                    (SELECT event FROM discussion_moderation d WHERE d.comment_id=c.id ORDER BY d.id DESC LIMIT 1),'restore')!='hide'
                    ORDER BY c.created_at,c.rowid""", (request_id,))
            item["comments"] = []
            for comment in comments:
                if comment["audience"] == "private" and not item["can_see_private"]:
                    continue
                c = dict(comment)
                # A pseudonymous applicant must not be revealed by their own comments.
                if c["author_id"] == req["applicant_id"] and not item["can_see_private"] and not req["share_name"]:
                    c["author_name"] = "Applicant"
                c.pop("author_id")
                item["comments"].append(c)
            return item

    def _ledger_view(self, conn, user_id, circle, limit=50, offset=0):
        if conn.execute("SELECT mode FROM environment").fetchone()[0]!="simulation":
            return [dict(r) for r in conn.execute("""SELECT m.id,m.occurred AS created_at,m.kind,m.gross-m.fee AS amount,
                m.gross,m.fee,m.parent AS reversal_of,i.request_id,i.owner=? AS is_mine,'Member' AS subject_name,
                '' AS reason FROM movements m JOIN intents i ON i.id=m.intent WHERE i.circle_id=?
                AND NOT EXISTS(SELECT 1 FROM term_intents ti WHERE ti.intent=i.id)
                ORDER BY m.occurred DESC,m.rowid DESC LIMIT ? OFFSET ?""",(user_id,circle["id"],limit,offset))]

        rows = conn.execute("""SELECT l.*,u.name AS subject_name,
            CASE WHEN EXISTS(SELECT 1 FROM historical_ledger h WHERE h.id=l.id) THEN 'legacy simulation' ELSE 'simulation' END AS source,
            (SELECT id FROM ledger r WHERE r.reversal_of=l.id) AS reversed_by
            FROM ledger l JOIN users u ON u.id=l.subject_id
            WHERE circle_id=? ORDER BY l.created_at DESC,l.rowid DESC LIMIT ? OFFSET ?""", (circle["id"],limit,offset))
        result = []
        for row in rows:
            item = dict(row)
            if circle["role"] != "steward" and item["subject_id"] != user_id:
                item["subject_name"] = "Circle member"
                # Correction reasons can contain personal information; the amounts stay visible.
                item["reason"] = "Correction recorded" if item["kind"] == "reversal" else ""
            item["is_mine"] = item["subject_id"] == user_id
            item.pop("subject_id")
            item.pop("actor_id")
            item.pop("reference")
            result.append(item)
        return result

    def ledger(self, user_id, circle_id, limit=-1, offset=0):
        with self.db.transaction() as conn:
            circle = self._access(conn, user_id, circle_id)
            return self._ledger_view(conn, user_id, circle,limit,offset)

    def circle_detail(self, user_id, circle_id):
        with self.db.transaction() as conn:
            circle = self._access(conn, user_id, circle_id)
            data = dict(circle)
            data["agreement"] = self._agreement(conn, circle_id, agreements.current(conn,circle_id))
            data["accepted_current"] = agreements.accepted(conn, circle_id, user_id)
            data["governance"] = self._governance_view(conn, circle_id, user_id)
            data["reviewer"] = bool(conn.execute("SELECT 1 FROM reviewers WHERE circle_id=? AND user_id=?", (circle_id, user_id)).fetchone())
            data["announcements"] = self._posts(conn, circle_id, user_id, 0, 3, "announcement")
            data["funds"] = self._funds(conn, circle,True)
            data["members"] = [dict(row) for row in conn.execute("""SELECT u.id,u.name,m.role,m.joined_at
                FROM memberships m JOIN users u ON u.id=m.user_id
                WHERE m.circle_id=? AND m.active=1 ORDER BY m.joined_at,u.name""", (circle_id,))]
            requests = conn.execute("SELECT * FROM requests WHERE circle_id=? ORDER BY created_at DESC,rowid DESC LIMIT 30", (circle_id,)).fetchall()
            data["requests"] = [self._request_view(conn, user_id, req, circle) for req in requests]
            data["ledger"] = self._ledger_view(conn, user_id, circle)
            data["audit"] = []
            for event in conn.execute("SELECT * FROM audit_events WHERE circle_id=? AND event NOT LIKE 'term.%' ORDER BY created_at DESC,rowid DESC LIMIT 100", (circle_id,)):
                item = dict(event)
                item.pop("actor_id")
                item["details"] = json.loads(item["details"])
                data["audit"].append(item)
            month = datetime.fromtimestamp(self.now(), timezone.utc).strftime("%Y-%m")
            data["my_monthly_contribution"] = conn.execute("SELECT COALESCE(SUM(remaining),0) FROM source_contributions WHERE NOT EXISTS (SELECT 1 FROM term_receipts r WHERE r.id=source_contributions.id) AND member=? AND circle_id=? AND period=?",(user_id,circle_id,month)).fetchone()[0]
            data["pilot"] = bool(conn.execute("PRAGMA user_version").fetchone()[0] >= 5 and
                                 conn.execute("SELECT 1 FROM pilot_limits WHERE circle=?", (circle_id,)).fetchone())
            data["mode"] = self.db.mode
            data["server_time"] = self.now()
            return data

def close_membership(c, circle, who, now, *, service=None):
    """Close once, including when an exit notice matures in a background job."""
    member = c.execute("SELECT role FROM memberships WHERE circle_id=? AND user_id=? AND active",
                       (circle,who)).fetchone()
    if not member:
        return
    def audit(event,target=None):
        c.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?)",
                  (uid(),circle,who,event,target,"{}",now))
    for key, in c.execute("""SELECT id FROM requests WHERE circle_id=? AND applicant_id=?
        AND status IN ('voting','approved','unfunded')""", (circle,who)).fetchall():
        if not Service.in_flight(c,key):
            c.execute("""UPDATE requests SET status='withdrawn',decision_reason='Applicant left the circle.',
                decided_at=? WHERE id=?""", (now,key))
            audit("request.withdrawn",key)
    c.execute("UPDATE memberships SET active=0 WHERE circle_id=? AND user_id=?", (circle,who))
    c.execute("""UPDATE eligible_voters SET revoked=1 WHERE user_id=? AND request_id IN
        (SELECT id FROM requests WHERE circle_id=? AND status='voting')""", (who,circle))
    if service:
        service._membership_changed(c,circle,who,member["role"]=="steward")
    else:
        # Only existing members can have volunteer duties. Unassign and escalate
        # their old cases without opening encrypted submissions in a worker.
        c.execute("DELETE FROM reviewers WHERE circle_id=? AND user_id=?", (circle,who))
        c.execute("""UPDATE cases SET stage='escalated' WHERE circle_id=? AND id IN
            (SELECT case_id FROM review_challenges WHERE checker=? AND state='pending')""",(circle,who))
        c.execute("""UPDATE review_challenges SET checker=NULL WHERE checker=? AND state='pending'
            AND case_id IN (SELECT id FROM cases WHERE circle_id=?)""",(who,circle))
        c.execute("""UPDATE review_challenges SET state='recused' WHERE state='pending'
            AND case_id IN (SELECT id FROM cases WHERE circle_id=? AND reviewer=?)""",(circle,who))
        c.execute("""UPDATE cases SET reviewer=NULL,stage=CASE WHEN stage='closed' THEN stage ELSE 'escalated' END,
            remedy=CASE WHEN stage='closed' THEN remedy ELSE '' END WHERE circle_id=? AND reviewer=?""",(circle,who))
        Authority._revoke_actions(c,circle,who,member["role"]=="steward")
    peers = c.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active",(circle,)).fetchall()
    if not peers:
        c.execute("DELETE FROM invites WHERE circle_id=? AND used_by IS NULL",(circle,))
    audit("member.left")
    c.executemany("INSERT INTO notifications(id,user_id,circle_id,message,created_at) VALUES(?,?,?,?,?)",
        [(uid(),u,circle,"A member left. Existing voting rosters remain fixed.",now) for u, in peers])
