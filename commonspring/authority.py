"""Versioned consent, bounded steward appointments and simulated disbursements."""
import hashlib
import json

from . import agreements
from .domain import DomainError, uid


class Authority:
    @staticmethod
    def _agreement(conn, circle, version):
        row = conn.execute("SELECT document FROM agreements WHERE circle_id=? AND version=?", (circle, version)).fetchone()
        if not row:
            raise DomainError("Agreement not found.", 404)
        return json.loads(row[0])

    def agreement(self, user, circle, version):
        with self.db.transaction() as conn:
            times = [r[0] for r in conn.execute("""SELECT accepted_at FROM acceptances WHERE
                circle_id=? AND user_id=? AND version=? ORDER BY id""", (circle, user, version))]
            if not times:
                self._access(conn, user, circle)
            return dict(self._agreement(conn, circle, version), accepted_at=times)

    def accept(self, user, circle, version):
        with self.db.transaction(write=True) as conn:
            self._access(conn, user, circle)
            if version != agreements.current(conn,circle):
                raise DomainError("Review the current agreement.",409)
            if not agreements.accepted(conn, circle, user):
                agreements.record(conn, circle, user, self.now())
        return {"ok": True}

    def _consent(self, conn, circle, user):
        if not agreements.accepted(conn, circle, user):
            raise DomainError("Read and accept the current agreement in Our circle first.", 409)

    def _stewards(self, conn, circle):
        return {r[0] for r in conn.execute("""SELECT m.user_id FROM memberships m
            WHERE m.circle_id=? AND m.active=1 AND m.role='steward' AND EXISTS
            (SELECT 1 FROM acceptances a WHERE a.circle_id=m.circle_id AND a.user_id=m.user_id AND a.version=(SELECT MAX(version) FROM agreements WHERE circle_id=m.circle_id))""", (circle,))}

    def _governance_view(self, conn, circle, user):
        established = bool(conn.execute("SELECT established FROM governance WHERE circle_id=?", (circle,)).fetchone()[0])
        stewards = self._stewards(conn, circle)
        nominations = []
        for row in conn.execute("SELECT * FROM nominations WHERE circle_id=? AND state='pending' ORDER BY created_at,id", (circle,)):
            item = dict(row)
            item["can_endorse"] = (user not in (row["target"], row["proposer"]) and
                                   agreements.accepted(conn, circle, user) and (not established or user in stewards))
            nominations.append(item)
        return dict(established=established, eligible=len(stewards), nominations=nominations,
                    enabled=established and len(stewards) >= 2)

    def _v2_seed_nomination(self, user, circle, target):
        if self.db.mode!="simulation":
            raise DomainError("Historical seed procedures are simulation-only.",409)
        with self.db.transaction(write=True) as conn:
            self._access(conn, user, circle, True)
            self._consent(conn, circle, user)
            member = self._access(conn, target, circle)
            if member["role"] == "steward":
                raise DomainError("This member is already a steward.", 409)
            self._consent(conn, circle, target)
            prior = conn.execute("SELECT id FROM nominations WHERE circle_id=? AND target=? AND state='pending'", (circle, target)).fetchone()
            if prior:
                return {"id": prior[0], "state": "pending"}
            nomination = uid()
            conn.execute("INSERT INTO nominations VALUES (?,?,?,?,NULL,'pending',?)", (nomination, circle, target, user, self.now()))
            self._audit(conn, circle, user, "steward.nominated", target)
            self._notify(conn, circle, "A steward nomination awaits an independent endorsement.")
            return {"id": nomination, "state": "pending"}

    def _v2_seed_endorse(self, user, circle, nomination):
        if self.db.mode!="simulation":
            raise DomainError("Historical seed procedures are simulation-only.",409)
        with self.db.transaction(write=True) as conn:
            self._access(conn, user, circle)
            self._consent(conn, circle, user)
            row = conn.execute("SELECT * FROM nominations WHERE id=? AND circle_id=?", (nomination, circle)).fetchone()
            if not row:
                raise DomainError("Nomination not found.", 404)
            if row["state"] != "pending":
                if row["state"] == "granted" and row["seconder"] == user:
                    return {"state": "granted"}
                raise DomainError("This nomination has closed.", 409)
            target = row["target"]
            stewards = self._stewards(conn, circle)
            established = conn.execute("SELECT established FROM governance WHERE circle_id=?", (circle,)).fetchone()[0]
            if user in (row["proposer"], target) or (established and user not in stewards):
                raise DomainError("A different eligible account must endorse this nomination.", 403)
            if row["proposer"] not in stewards or self._access(conn, target, circle)["role"] == "steward":
                raise DomainError("The nomination is stale.", 409)
            if conn.execute("""SELECT 1 FROM cases c WHERE circle_id=? AND stage!='closed' AND (reviewer=? OR
                    EXISTS(SELECT 1 FROM review_challenges x WHERE x.case_id=c.id AND x.state='pending' AND x.checker=?))""",
                    (circle,target,target)).fetchone():
                raise DomainError("An assigned reviewer must finish the case or recuse before taking fund authority.", 409)
            self._consent(conn, circle, target)
            conn.execute("UPDATE nominations SET state='granted',seconder=? WHERE id=?", (user, nomination))
            conn.execute("UPDATE memberships SET role='steward' WHERE circle_id=? AND user_id=?", (circle, target))
            conn.execute("UPDATE governance SET established=1 WHERE circle_id=?", (circle,))
            self._membership_changed(conn, circle, target, True)
            self._audit(conn, circle, user, "member.promoted", target, {"nomination": nomination})
            self._notify(conn, circle, "A co-signed steward appointment was completed.")
            return {"state": "granted"}

    def _membership_changed(self, conn, circle, target, steward_change):
        conn.execute("DELETE FROM reviewers WHERE circle_id=? AND user_id=?", (circle, target))
        self._reassign_reviewer(conn, circle, target)
        self._revoke_actions(conn, circle, target, steward_change)

    @staticmethod
    def _revoke_actions(conn, circle, target, steward_change):
        if steward_change:
            # Policy six rechecks the affected authorizers at the dispatch boundary.
            policy_filter = ""
            if conn.execute("PRAGMA user_version").fetchone()[0] >= 6:
                policy_filter = """ AND NOT EXISTS (SELECT 1 FROM term_intents x JOIN terms t ON t.id=x.term
                    WHERE x.intent=intents.id AND t.policy_version=6)"""
            conn.execute("""UPDATE intents SET state='stale' WHERE circle_id=? AND kind='payout'
                AND sent IS NULL AND state IN ('draft','queued')""" + policy_filter,(circle,))
            conn.execute("UPDATE destinations SET reviewer=NULL WHERE circle_id=? AND reviewer=?",(circle,target))
            conn.execute("DELETE FROM fee_approvals WHERE signer=? AND circle_id=?",(target,circle))
            conn.execute("DELETE FROM correction_signatures WHERE signer=? AND finding IN (SELECT id FROM findings WHERE circle_id=?)",(target,circle))
            conn.execute("UPDATE actions SET state='stale' WHERE circle_id=? AND state='pending'", (circle,))
            conn.execute("UPDATE nominations SET state='stale' WHERE circle_id=? AND state='pending'", (circle,))
        else:
            conn.execute("""UPDATE nominations SET state='stale' WHERE circle_id=? AND state='pending'
                            AND (target=? OR proposer=?)""", (circle, target, target))
            conn.execute("""UPDATE actions SET state='stale' WHERE circle_id=? AND state='pending' AND kind='payout'
                            AND target IN (SELECT id FROM requests WHERE circle_id=? AND applicant_id=?)""", (circle, circle, target))

    def _payload(self, conn, circle, kind, target, reason):
        if kind == "payout":
            row = conn.execute("SELECT * FROM requests WHERE id=? AND circle_id=?", (target, circle)).fetchone()
            if not row:
                raise DomainError("Request not found.", 404)
            subject, amount, request = row["applicant_id"], -row["amount"], target
            if row["status"] != "approved":
                raise DomainError("A payout requires an approved, reserved request.", 409)
            self._access(conn, subject, circle)
        else:
            row = conn.execute("SELECT * FROM ledger WHERE id=? AND circle_id=? AND kind!='reversal'", (target, circle)).fetchone()
            if not row:
                raise DomainError("Original entry not found.", 404)
            if conn.execute("SELECT 1 FROM ledger WHERE reversal_of=?", (target,)).fetchone():
                raise DomainError("This entry already has a linked correction.", 409)
            subject, amount, request = row["subject_id"], -row["amount"], row["request_id"]
        return dict(circle=circle, kind=kind, target=target, subject=subject, amount=amount, request=request, reason=reason)

    def _eligible_action(self, conn, user, payload):
        circle = payload["circle"]
        self._access(conn, user, circle, True)
        self._consent(conn, circle, user)
        if payload["request"] and payload["subject"] == user:
            raise DomainError("Applicants cannot authorize their own assistance transaction.", 403)
        stewards = self._stewards(conn, circle)
        if payload["request"]:
            stewards.discard(payload["subject"])
        established = conn.execute("SELECT established FROM governance WHERE circle_id=?", (circle,)).fetchone()[0]
        if not established or len(stewards) < 2:
            raise DomainError("Two eligible accepting stewards are required. Complete steward setup first.", 409)
        return stewards

    def _sufficient(self, conn, circle, payload):
        if conn.execute("SELECT 1 FROM pauses WHERE scope IN ('account',?)", (circle["id"],)).fetchone():
            raise DomainError("Outgoing activity is paused for review.", 409)
        funds = self._funds(conn, circle)
        required = funds["committed"] + (circle["reserve_floor"] if funds["committed"] else 0)
        available_balance = funds["balance"] if payload["kind"] == "payout" else funds["balance"] + payload["amount"]
        if available_balance < required:
            raise DomainError("The action would consume reserved funds or make the balance negative.", 409)

    def _propose(self, conn, user, circle, kind, target, reason):
        if conn.execute("SELECT mode FROM environment").fetchone()[0]!="simulation":
            raise DomainError("Manual ledger operations require a simulation database.",409)
        rules = self._access(conn, user, circle, True)
        done = conn.execute("SELECT * FROM actions WHERE circle_id=? AND kind=? AND target=? AND state='executed'",
                            (circle, kind, target)).fetchone()
        if done:
            snapshot = json.loads(done["payload"])
            if snapshot["reason"] != reason or (kind == "payout" and
                    conn.execute("SELECT status FROM requests WHERE id=?", (target,)).fetchone()[0] != "paid"):
                raise DomainError("The original action was executed and cannot be changed.", 409)
            if snapshot["request"] and snapshot["subject"] == user:
                raise DomainError("Applicants cannot authorize their own assistance transaction.", 403)
            return {"id": done["id"], "digest": done["digest"], "state": "executed", "result": done["result"], "replayed": True}
        payload = self._payload(conn, circle, kind, target, reason)
        self._eligible_action(conn, user, payload)
        self._sufficient(conn, rules, payload)
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        prior = conn.execute("SELECT * FROM actions WHERE circle_id=? AND kind=? AND target=? AND state='pending'",
                             (circle, kind, target)).fetchone()
        if prior and prior["digest"] == digest:
            return {"id": prior["id"], "digest": digest, "state": "pending"}
        if prior:
            conn.execute("UPDATE actions SET state='stale' WHERE id=?", (prior["id"],))
        action = uid()
        conn.execute("INSERT INTO actions VALUES (?,?,?,?,?,?,?,'pending',NULL,?)",
                     (action, circle, kind, target, encoded, digest, user, self.now()))
        conn.execute("INSERT INTO signatures VALUES (?,?,?,?)", (action, user, digest, self.now()))
        self._audit(conn, circle, user, kind + ".proposed", target)
        return {"id": action, "digest": digest, "state": "pending"}

    def pay(self, user, request):
        with self.db.transaction(write=True) as conn:
            row, _ = self._request(conn, user, request, True)
            return self._propose(conn, user, row["circle_id"], "payout", request, "")

    def reverse(self, user, circle, entry, reason):
        if not 10 <= len(reason.strip()) <= 500:
            raise DomainError("Give a correction reason of 10 to 500 characters.")
        with self.db.transaction(write=True) as conn:
            return self._propose(conn, user, circle, "reversal", entry, reason.strip())

    def actions(self, user, circle):
        with self.db.transaction() as conn:
            self._access(conn, user, circle, True)
            result = []
            for row in conn.execute("SELECT * FROM actions WHERE circle_id=? AND state='pending' ORDER BY created_at,id", (circle,)):
                payload = json.loads(row["payload"])
                signed = [dict(r) for r in conn.execute("""SELECT u.id,u.name FROM signatures s JOIN users u ON u.id=s.signer
                    WHERE action_id=? ORDER BY s.rowid""", (row["id"],))]
                mine = any(s["id"] == user for s in signed)
                eligible = agreements.accepted(conn, circle, user) and not (payload["request"] and payload["subject"] == user)
                result.append(dict(id=row["id"], digest=row["digest"], payload=payload, signers=signed,
                                   can_sign=eligible and not mine and len(signed)<2,
                                   can_execute=eligible and mine and len(signed)==2))
            return result

    def authorize(self, user, action, digest, execute=False):
        with self.db.transaction(write=True) as conn:
            row = conn.execute("SELECT * FROM actions WHERE id=?", (action,)).fetchone()
            if not row:
                raise DomainError("Proposal not found.", 404)
            circle = self._access(conn, user, row["circle_id"], True)
            if digest != row["digest"] or row["state"] == "stale":
                raise DomainError("This proposal changed or expired. Review the current proposal.", 409)
            signed = {r[0] for r in conn.execute("SELECT signer FROM signatures WHERE action_id=? AND digest=?", (action, digest))}
            if row["state"] == "executed":
                if user not in signed:
                    raise DomainError("Only the original signers may replay this action.", 403)
                return {"state": "executed", "id": row["result"], "replayed": True}
            if conn.execute("SELECT mode FROM environment").fetchone()[0]!="simulation":
                raise DomainError("Manual ledger operations require a simulation database.",409)
            original = json.loads(row["payload"])
            payload = self._payload(conn, circle["id"], row["kind"], row["target"], original["reason"])
            if payload != original:
                raise DomainError("The underlying transaction changed. Create a fresh proposal.", 409)
            eligible = self._eligible_action(conn, user, payload)
            if not signed <= eligible:
                raise DomainError("An approval is stale. A new proposal is required.", 409)
            self._sufficient(conn, circle, payload)
            if not execute:
                if user not in signed:
                    if len(signed) >= 2:
                        raise DomainError("This proposal already has two signatures.", 409)
                    conn.execute("INSERT INTO signatures VALUES (?,?,?,?)", (action, user, digest, self.now()))
                    self._audit(conn, circle["id"], user, row["kind"] + ".signed", row["target"])
                return {"state": "pending", "approvals": len(signed | {user})}
            if len(signed) != 2 or user not in signed:
                raise DomainError("Execution needs two distinct signatures and a signing steward.", 403)
            entry = uid()
            # A colon cannot appear in a member-supplied contribution reference.
            reversal = row["target"] if row["kind"] == "reversal" else None
            conn.execute("INSERT INTO ledger VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (entry, circle["id"], user, payload["subject"], payload["request"], row["kind"],
                          payload["amount"], "action:" + action, reversal, payload["reason"], self.now()))
            if payload["request"]:
                status = "reversed" if reversal else "paid"
                conn.execute("UPDATE requests SET status=?,decision_reason=? WHERE id=?",
                             (status, "Two stewards authorized this simulated " + row["kind"] + ".", payload["request"]))
            conn.execute("UPDATE actions SET state='executed',result=? WHERE id=?", (entry, action))
            self._audit(conn, circle["id"], user, row["kind"] + ".executed", entry, {"proposal": action})
            self._notify(conn, circle["id"], "Two stewards authorized a simulated ledger movement.", payload["request"])
            return {"state": "executed", "id": entry, "replayed": False}
