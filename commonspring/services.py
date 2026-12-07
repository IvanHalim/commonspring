"""Business rules live here, outside HTTP and the interface.

All mutations take a SQLite BEGIN IMMEDIATE lock before checking balances,
membership, request state or uniqueness. No balance is stored separately.
"""

import json
import math
import sqlite3
import time
import uuid
from datetime import datetime, timezone

from .security import hash_password, hash_token, random_token, verify_password


class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def uid():
    return uuid.uuid4().hex


class Service:
    def __init__(self, db, clock=None):
        self.db = db
        self.clock = clock or time.time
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

    def login(self, email, password):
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
        return self.public_user(row)

    def create_session(self, user_id):
        token, csrf = random_token(), random_token()
        with self.db.transaction(write=True) as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at<=?", (self.now(),))
            conn.execute("INSERT INTO sessions VALUES (?,?,?,?)", (
                hash_token(token), user_id, csrf, self.now() + 12 * 3600))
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
                conn.execute("INSERT INTO notifications VALUES (?,?,?,?,?,?,NULL)", (
                    uid(), member["user_id"], circle_id, request_id, message, self.now()))

    @staticmethod
    def _funds(conn, circle):
        balance = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=?", (circle["id"],)).fetchone()[0]
        reserved = conn.execute("SELECT COALESCE(SUM(amount),0) FROM requests WHERE circle_id=? AND status='approved'", (circle["id"],)).fetchone()[0]
        inflow = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='contribution'", (circle["id"],)).fetchone()[0]
        payouts = -conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='payout'", (circle["id"],)).fetchone()[0]
        reversals = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE circle_id=? AND kind='reversal'", (circle["id"],)).fetchone()[0]
        return {"balance": balance, "committed": reserved,
                "reserve_target": circle["reserve_floor"],
                "protected_reserve": min(circle["reserve_floor"], max(0, balance - reserved)),
                "available": max(0, balance - reserved - circle["reserve_floor"]),
                "contributions": inflow, "payouts": payouts, "corrections": reversals,
                "reconciled": balance == inflow - payouts + reversals and balance >= reserved >= 0}

    def circles(self, user_id):
        with self.db.transaction() as conn:
            rows = conn.execute("""SELECT c.id,c.name,c.description,m.role FROM circles c
                JOIN memberships m ON c.id=m.circle_id WHERE m.user_id=? AND m.active=1
                ORDER BY c.created_at,c.id""", (user_id,))
            return [dict(row) for row in rows]

    def create_circle(self, user_id, data):
        circle_id = uid()
        with self.db.transaction(write=True) as conn:
            conn.execute("INSERT INTO circles VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                circle_id, data.name, data.description, data.monthly_contribution,
                data.reserve_floor, data.request_cap, data.quorum_pct, data.approval_pct,
                data.voting_hours, data.member_cap, self.now()))
            conn.execute("INSERT INTO memberships VALUES (?,?,'steward',1,?,?)", (
                circle_id, user_id, self.now(), self.now()))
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
            return dict(row)

    def join(self, user_id, token):
        with self.db.transaction(write=True) as conn:
            invite = conn.execute("SELECT * FROM invites WHERE token_hash=? AND used_by IS NULL AND expires_at>?", (
                hash_token(token), self.now())).fetchone()
            if not invite:
                raise DomainError("This invitation is invalid, expired, or already used.", 404)
            circle = conn.execute("SELECT * FROM circles WHERE id=?", (invite["circle_id"],)).fetchone()
            current = conn.execute("SELECT active FROM memberships WHERE circle_id=? AND user_id=?", (circle["id"], user_id)).fetchone()
            if current and current["active"]:
                raise DomainError("You already belong to this circle.", 409)
            count = conn.execute("SELECT COUNT(*) FROM memberships WHERE circle_id=? AND active=1", (circle["id"],)).fetchone()[0]
            if count >= circle["member_cap"]:
                raise DomainError("This circle has reached its member limit.", 409)
            # Rejoining starts a new membership period and never restores stewardship.
            conn.execute("""INSERT INTO memberships VALUES (?,?,'member',1,?,?)
                ON CONFLICT(circle_id,user_id) DO UPDATE SET active=1,role='member',
                joined_at=excluded.joined_at,accepted_at=excluded.accepted_at""",
                (circle["id"], user_id, self.now(), self.now()))
            conn.execute("UPDATE invites SET used_by=? WHERE token_hash=?", (user_id, hash_token(token)))
            self._audit(conn, circle["id"], user_id, "member.joined")
            return {"id": circle["id"]}

    def promote(self, user_id, circle_id, target_id):
        with self.db.transaction(write=True) as conn:
            self._access(conn, user_id, circle_id, True)
            target = conn.execute("SELECT * FROM memberships WHERE circle_id=? AND user_id=? AND active=1", (circle_id, target_id)).fetchone()
            if not target:
                raise DomainError("Active member not found.", 404)
            if target["role"] != "steward":
                conn.execute("UPDATE memberships SET role='steward' WHERE circle_id=? AND user_id=?", (circle_id, target_id))
                self._audit(conn, circle_id, user_id, "member.promoted", target_id)
                self._notify(conn, circle_id, "A member was appointed as a steward.")
        return {"ok": True}

    def leave(self, user_id, circle_id):
        with self.db.transaction(write=True) as conn:
            circle = self._access(conn, user_id, circle_id)
            members = conn.execute("SELECT user_id,role FROM memberships WHERE circle_id=? AND active=1", (circle_id,)).fetchall()
            if circle["role"] == "steward" and len(members) > 1 and sum(m["role"] == "steward" for m in members) < 2:
                raise DomainError("Appoint another steward before leaving so the remaining members can manage the circle.", 409)
            reqs = conn.execute("SELECT id FROM requests WHERE circle_id=? AND applicant_id=? AND status IN ('voting','approved','unfunded')", (circle_id, user_id)).fetchall()
            for req in reqs:
                conn.execute("UPDATE requests SET status='withdrawn',decision_reason='Applicant left the circle.',decided_at=? WHERE id=?", (self.now(), req["id"]))
                self._audit(conn, circle_id, user_id, "request.withdrawn", req["id"])
            conn.execute("UPDATE memberships SET active=0 WHERE circle_id=? AND user_id=?", (circle_id, user_id))
            conn.execute("""UPDATE eligible_voters SET revoked=1 WHERE user_id=? AND request_id IN
                (SELECT id FROM requests WHERE circle_id=? AND status='voting')""", (user_id, circle_id))
            # Revoke outstanding invitations if the circle has no remaining members.
            if len(members) == 1:
                conn.execute("DELETE FROM invites WHERE circle_id=? AND used_by IS NULL", (circle_id,))
            self._audit(conn, circle_id, user_id, "member.left")
            self._notify(conn, circle_id, "A member left. Existing voting rosters remain fixed.")
        return {"ok": True}

    def contribute(self, user_id, circle_id, amount, reference):
        if type(amount) is not int or not 0 < amount <= 1_000_000_000_000:
            raise DomainError("Contribution must be a positive whole rupiah amount.")
        with self.db.transaction(write=True) as conn:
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
            circle = self._access(conn, user_id, circle_id)
            if data.amount > circle["request_cap"]:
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

    def pay(self, user_id, request_id):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id, True)
            if req["status"] == "paid":
                return {"status": "paid", "replayed": True}
            if req["status"] != "approved":
                raise DomainError("Only an approved request with reserved funds can be paid.", 409)
            if user_id == req["applicant_id"]:
                raise DomainError("Another steward must record your payout.", 403)
            funds = self._funds(conn, circle)
            if funds["balance"] < funds["committed"] + circle["reserve_floor"]:
                raise DomainError("The reserved funds no longer reconcile. Payout blocked.", 409)
            entry_id = uid()
            conn.execute("INSERT INTO ledger VALUES (?,?,?,?,?,'payout',?,?,NULL,'',?)", (
                entry_id, circle["id"], user_id, req["applicant_id"], request_id,
                -req["amount"], f"payout-{request_id}", self.now()))
            conn.execute("UPDATE requests SET status='paid',decision_reason='Simulated payout recorded.' WHERE id=?", (request_id,))
            self._audit(conn, circle["id"], user_id, "payout.recorded", request_id, {"amount": req["amount"]})
            self._notify(conn, circle["id"], "A simulated assistance payout was recorded.", request_id)
            return {"status": "paid", "id": entry_id, "replayed": False}

    def withdraw(self, user_id, request_id):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            if req["applicant_id"] != user_id:
                raise DomainError("Only the applicant can withdraw this request.", 403)
            if req["status"] not in ("voting", "approved", "unfunded"):
                raise DomainError("This request can no longer be withdrawn.", 409)
            conn.execute("UPDATE requests SET status='withdrawn',decision_reason='Withdrawn by the applicant.',decided_at=? WHERE id=?", (self.now(), request_id))
            self._audit(conn, circle["id"], user_id, "request.withdrawn", request_id)
            self._notify(conn, circle["id"], "An assistance request was withdrawn; any reservation was released.", request_id)
        return {"ok": True}

    def reverse(self, user_id, circle_id, entry_id, reason):
        with self.db.transaction(write=True) as conn:
            circle = self._access(conn, user_id, circle_id, True)
            entry = conn.execute("SELECT * FROM ledger WHERE id=? AND circle_id=?", (entry_id, circle_id)).fetchone()
            if not entry or entry["kind"] == "reversal":
                raise DomainError("Original ledger entry not found.", 404)
            existing = conn.execute("SELECT id FROM ledger WHERE reversal_of=?", (entry_id,)).fetchone()
            if existing:
                return {"id": existing["id"], "replayed": True}
            funds = self._funds(conn, circle)
            new_balance = funds["balance"] - entry["amount"]
            minimum = funds["committed"] + (circle["reserve_floor"] if funds["committed"] else 0)
            if new_balance < minimum:
                raise DomainError("This correction would consume reserved funds or make the balance negative.", 409)
            reversal_id = uid()
            conn.execute("INSERT INTO ledger VALUES (?,?,?,?,?,'reversal',?,?,?,?,?)", (
                reversal_id, circle_id, user_id, entry["subject_id"], entry["request_id"],
                -entry["amount"], f"reversal-{entry_id}", entry_id, reason, self.now()))
            if entry["kind"] == "payout":
                conn.execute("UPDATE requests SET status='reversed',decision_reason='The simulated payout was reversed. See the ledger correction.' WHERE id=?", (entry["request_id"],))
            self._audit(conn, circle_id, user_id, "ledger.corrected", reversal_id, {"original_id": entry_id})
            self._notify(conn, circle_id, "A ledger correction was recorded. The original entry is preserved.")
        return {"id": reversal_id, "replayed": False}

    def comment(self, user_id, request_id, body, audience):
        with self.db.transaction(write=True) as conn:
            req, circle = self._request(conn, user_id, request_id)
            is_private_viewer = circle["role"] == "steward" or req["applicant_id"] == user_id
            if audience == "private" and not is_private_viewer:
                raise DomainError("Private clarification is limited to the applicant and stewards.", 403)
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
            rows = conn.execute("""SELECT n.* FROM notifications n JOIN memberships m ON
                m.circle_id=n.circle_id AND m.user_id=n.user_id WHERE n.user_id=? AND m.active=1
                ORDER BY n.created_at DESC,n.rowid DESC LIMIT 100""", (user_id,))
            return [dict(r) for r in rows]

    def read_notifications(self, user_id):
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL", (self.now(), user_id))
        return {"ok": True}

    def _request_view(self, conn, user_id, req, circle):
        item = dict(req)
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
        item["my_vote"] = ballot[0] if ballot else None
        item["has_reconsideration"] = bool(conn.execute("SELECT 1 FROM requests WHERE reconsideration_of=?", (req["id"],)).fetchone())
        return item

    def request_detail(self, user_id, request_id):
        with self.db.transaction() as conn:
            req, circle = self._request(conn, user_id, request_id)
            item = self._request_view(conn, user_id, req, circle)
            comments = conn.execute("""SELECT c.*,u.name AS author_name FROM comments c
                JOIN users u ON u.id=c.author_id WHERE request_id=? ORDER BY c.created_at,c.rowid""", (request_id,))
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

    def _ledger_view(self, conn, user_id, circle):
        rows = conn.execute("""SELECT l.*,u.name AS subject_name,
            (SELECT id FROM ledger r WHERE r.reversal_of=l.id) AS reversed_by
            FROM ledger l JOIN users u ON u.id=l.subject_id
            WHERE circle_id=? ORDER BY l.created_at DESC,l.rowid DESC""", (circle["id"],))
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

    def ledger(self, user_id, circle_id):
        with self.db.transaction() as conn:
            circle = self._access(conn, user_id, circle_id)
            return self._ledger_view(conn, user_id, circle)

    def circle_detail(self, user_id, circle_id):
        with self.db.transaction() as conn:
            circle = self._access(conn, user_id, circle_id)
            data = dict(circle)
            data["funds"] = self._funds(conn, circle)
            data["members"] = [dict(row) for row in conn.execute("""SELECT u.id,u.name,m.role,m.joined_at
                FROM memberships m JOIN users u ON u.id=m.user_id
                WHERE m.circle_id=? AND m.active=1 ORDER BY m.joined_at,u.name""", (circle_id,))]
            requests = conn.execute("SELECT * FROM requests WHERE circle_id=? ORDER BY created_at DESC,rowid DESC", (circle_id,)).fetchall()
            data["requests"] = [self._request_view(conn, user_id, req, circle) for req in requests]
            data["ledger"] = self._ledger_view(conn, user_id, circle)
            data["audit"] = []
            for event in conn.execute("SELECT * FROM audit_events WHERE circle_id=? ORDER BY created_at DESC,rowid DESC LIMIT 100", (circle_id,)):
                item = dict(event)
                item.pop("actor_id")
                item["details"] = json.loads(item["details"])
                data["audit"].append(item)
            month = datetime.fromtimestamp(self.now(), timezone.utc).strftime("%Y-%m")
            month_start = int(datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc).timestamp())
            data["my_monthly_contribution"] = conn.execute("""SELECT COALESCE(SUM(l.amount),0) FROM ledger l
                LEFT JOIN ledger original ON original.id=l.reversal_of
                WHERE l.circle_id=? AND l.subject_id=? AND
                ((l.kind='contribution' AND l.created_at>=?) OR
                (l.kind='reversal' AND original.kind='contribution' AND original.created_at>=?))""",
                (circle_id, user_id, month_start, month_start)).fetchone()[0]
            data["server_time"] = self.now()
            return data
