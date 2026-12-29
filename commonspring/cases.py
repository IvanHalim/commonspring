"""Private complaints. Each write checks party, reviewer, conflict and stage in one transaction."""
from .agreements import FALLBACK
from . import independent, review


def due_at(kind, start, urgency):
    return review.due(start, urgency) if kind in review.KINDS else start + TARGET[urgency]

from .domain import DomainError, uid

TARGET = {"urgent": 24 * 3600, "standard": 72 * 3600}
MODERATION = {"hide", "restore", "suspend", "reinstate"}


class Cases:
    @staticmethod
    def _membership(conn, user, circle):
        row = conn.execute("SELECT * FROM memberships WHERE circle_id=? AND user_id=?", (circle, user)).fetchone()
        if not row:
            raise DomainError("Case channel not available.", 404)
        return row

    def channels(self, user):
        with self.db.transaction() as conn:
            rows = conn.execute("""SELECT c.id,c.name,m.active FROM memberships m JOIN circles c ON c.id=m.circle_id
                WHERE m.user_id=? ORDER BY c.name""", (user,))
            return [dict(row, versions=[dict(a) for a in conn.execute(
                "SELECT version,accepted_at FROM acceptances WHERE circle_id=? AND user_id=? ORDER BY id",
                (row["id"], user))]) for row in rows]

    @staticmethod
    def _case(conn, case):
        row = conn.execute("SELECT * FROM cases WHERE id=?", (case,)).fetchone()
        if not row:
            raise DomainError("Case not found.", 404)
        return row

    def _case_role(self, conn, row, user):
        if row["filer"] == user:
            return "filer"
        if row["respondent"] == user:
            return "respondent"
        if independent.linked(conn, row):
            if independent.has_access(conn, row, user, self.now(), checker=True):
                return "conflict_check"
            if independent.has_access(conn, row, user, self.now()):
                return "review"
            raise DomainError("Case not found.", 404)
        if row["reviewer"] == user:
            eligible = conn.execute("""SELECT 1 FROM reviewers v JOIN memberships m USING(circle_id,user_id)
                WHERE v.circle_id=? AND v.user_id=? AND m.role='member' AND m.active=1
                AND NOT EXISTS(SELECT 1 FROM case_conflicts WHERE case_id=? AND user_id=v.user_id)""",
                (row["circle_id"], user, row["id"])).fetchone()
            if eligible and (row["round"] == 1 or row["first_decider"] != user):
                return "review"
        challenge = self._open_challenge(conn, row["id"])
        if challenge and challenge["checker"] == user and conn.execute("""SELECT 1 FROM reviewers v JOIN memberships m
            USING(circle_id,user_id) WHERE v.circle_id=? AND v.user_id=? AND m.active=1 AND m.role='member'
            AND NOT EXISTS(SELECT 1 FROM case_conflicts x WHERE x.case_id=? AND x.user_id=v.user_id)""",
            (row["circle_id"],user,row["id"])).fetchone():
            return "conflict_check"
        raise DomainError("Case not found.", 404)

    @staticmethod
    def _open_challenge(conn, case):
        return conn.execute("SELECT * FROM review_challenges WHERE case_id=? AND state='pending'", (case,)).fetchone()

    def _event(self, conn, row, user, event, body, audience="shared"):
        conn.execute("""INSERT INTO case_events(case_id,actor,event,audience,body,round,created_at)
                        VALUES (?,?,?,?,?,?,?)""", (row["id"], user, event, audience, self.protection.encrypt(body), row["round"], self.now()))

    def _case_notify(self, conn, row):
        challenge = self._open_challenge(conn,row["id"])
        recipients = {row["filer"],row["respondent"],row["reviewer"],challenge["checker"] if challenge else None}
        for user in recipients - {None}:
            conn.execute("""INSERT INTO notifications(id,user_id,circle_id,message,created_at,case_id)
                VALUES (?,?,?,'A private case has an update.',?,?)""", (uid(), user, row["circle_id"], self.now(), row["id"]))

    def _candidate(self, conn, row, exclude=None):
        if independent.linked(conn, row):
            return independent.candidate(conn, row, self.now(), checker=exclude is not None, exclude=exclude)
        candidate = conn.execute("""SELECT v.user_id FROM reviewers v JOIN memberships m USING(circle_id,user_id)
            WHERE v.circle_id=? AND m.active=1 AND m.role='member'
            AND v.user_id!=? AND v.user_id!=COALESCE(?, '') AND v.user_id!=COALESCE(?, '') AND v.user_id!=COALESCE(?, '')
            AND NOT EXISTS(SELECT 1 FROM case_conflicts x WHERE x.case_id=? AND x.user_id=v.user_id)
            AND NOT EXISTS(SELECT 1 FROM review_links l JOIN terms t ON t.id=l.term
                WHERE l.case_id=? AND t.activated IS NOT NULL AND NOT EXISTS(
                SELECT 1 FROM participants p WHERE p.term=l.term AND p.user_id=v.user_id AND p.departed IS NULL))
            ORDER BY (SELECT COUNT(*) FROM cases c WHERE c.reviewer=v.user_id AND c.circle_id=v.circle_id
                      AND c.stage IN ('assigned','reviewing','decided')), v.enrolled_at,v.user_id LIMIT 1""",
            (row["circle_id"], row["filer"], row["respondent"], row["first_decider"] if row["round"]==2 else None, exclude, row["id"], row["id"])).fetchone()
        return candidate[0] if candidate else None

    def _assign(self, conn, row, actor):
        reviewer = self._candidate(conn,row)
        stage = "assigned" if reviewer else "escalated"
        conn.execute("UPDATE cases SET reviewer=?,stage=? WHERE id=?", (reviewer, stage, row["id"]))
        self._event(conn, row, actor, stage, "An independent reviewer was assigned." if reviewer else FALLBACK)
        self._case_notify(conn, self._case(conn, row["id"]))

    def _assign_checker(self, conn, row, actor):
        challenge = self._open_challenge(conn,row["id"])
        checker = self._candidate(conn,row,exclude=challenge["challenged"])
        conn.execute("UPDATE review_challenges SET checker=? WHERE id=?",(checker,challenge["id"]))
        stage = "conflict" if checker else "escalated"
        conn.execute("UPDATE cases SET stage=? WHERE id=?", (stage,row["id"]))
        self._event(conn,row,actor,stage,"Independent conflict check pending. The merits review is paused." if checker else FALLBACK)
        self._case_notify(conn,self._case(conn,row["id"]))

    def _reassign_reviewer(self, conn, circle, user):
        checks = conn.execute("""SELECT c.* FROM cases c JOIN review_challenges x ON x.case_id=c.id
            WHERE c.circle_id=? AND x.checker=? AND x.state='pending'""",(circle,user)).fetchall()
        for row in checks:
            self._assign_checker(conn,row,user)
        rows = conn.execute("SELECT * FROM cases WHERE circle_id=? AND reviewer=?", (circle,user)).fetchall()
        for row in rows:
            conn.execute("UPDATE review_challenges SET state='recused' WHERE case_id=? AND state='pending'",(row["id"],))
            conn.execute("UPDATE cases SET reviewer=NULL,remedy=CASE WHEN stage='closed' THEN remedy ELSE '' END WHERE id=?", (row["id"],))
            if row["stage"] != "closed":
                # A successor must acknowledge and issue their own reasoned decision.
                self._event(conn, row, user, "reviewer_unavailable", "The assigned reviewer is no longer eligible.")
                self._assign(conn, row, user)

    def volunteer(self, user, circle, enrolled):
        with self.db.transaction(write=True) as conn:
            membership = self._access(conn, user, circle)
            self._consent(conn, circle, user)
            if membership["role"] != "member":
                raise DomainError("The reviewer pool is for ordinary members.", 403)
            if enrolled:
                conn.execute("INSERT OR IGNORE INTO reviewers VALUES (?,?,?)", (circle, user, self.now()))
            else:
                conn.execute("DELETE FROM reviewers WHERE circle_id=? AND user_id=?", (circle, user))
                self._reassign_reviewer(conn, circle, user)
            return {"enrolled": enrolled}

    def _linked_participants(self, conn, user, circle, active, kind, key):
        if bool(kind) != bool(key):
            raise DomainError("Choose both the record type and its reference.")
        if not kind:
            return set(), "", None
        if kind in review.KINDS:
            return review.link(conn, user, circle, kind, key), "", None
        if kind=="proposal":
            row=conn.execute("SELECT author,target,replacement FROM proposals WHERE id=? AND circle_id=?",(key,circle)).fetchone()
            if not row:
                raise DomainError("Linked proposal unavailable.",404)
            people={v for v in row if v}
            people.update(r[0] for r in conn.execute("SELECT voter FROM proposal_voters WHERE proposal=? AND choice IS NOT NULL",(key,)))
            if not active and user not in people:
                raise DomainError("Linked proposal unavailable.",404)
            return people,"",None
        if kind in ("post", "comment"):
            row = self._content(conn, circle, key, visible=bool(active))
            if (kind == "comment") != bool(row["parent"]) or (not active and row["author"] != user):
                raise DomainError("Linked record not available.", 404)
            if not active and (row["visibility"] != "visible" or row["parent_visibility"] not in (None,"visible")):
                raise DomainError("Use the existing moderation case to appeal hidden content.", 404)
            return {row["author"]}, row["body"], row["author"]
        if kind == "discussion":
            row = conn.execute("""SELECT c.*,r.applicant_id,m.role FROM comments c JOIN requests r ON r.id=c.request_id
                JOIN memberships m ON m.circle_id=r.circle_id AND m.user_id=? WHERE c.id=? AND r.circle_id=? AND
                COALESCE((SELECT event FROM discussion_moderation d WHERE d.comment_id=c.id ORDER BY d.id DESC LIMIT 1),'restore')!='hide'""",
                (user,key,circle)).fetchone()
            if not row or (not active and row["author_id"] != user) or (
                    row["audience"] == "private" and user != row["applicant_id"] and not (active and row["role"] == "steward")):
                raise DomainError("Linked record not available.",404)
            # Private clarification stays inside its original audience. Review uses redacted submissions.
            return {row["author_id"],row["applicant_id"]}, row["body"] if row["audience"]=="circle" else "", row["author_id"]
        if kind == "request":
            row = conn.execute("SELECT applicant_id FROM requests WHERE circle_id=? AND id=?", (circle,key)).fetchone()
            if not row or (not active and row[0] != user):
                raise DomainError("Linked record not available.", 404)
            voters = {r[0] for r in conn.execute("SELECT user_id FROM votes WHERE request_id=?", (key,))}
            participants = {r[0] for r in conn.execute("SELECT actor_id FROM audit_events WHERE circle_id=? AND target_id=?", (circle,key))}
            participants.update(r[0] for r in conn.execute("""SELECT s.signer FROM signatures s JOIN actions a ON a.id=s.action_id
                JOIN ledger l ON l.id=a.result WHERE l.circle_id=? AND l.request_id=?""", (circle,key)))
            participants.update(r[0] for r in conn.execute("SELECT signer FROM approvals a JOIN intents i ON i.id=a.intent WHERE i.request_id=?",(key,)))
            return voters | participants | {row[0]}, "", None
        row = conn.execute("SELECT * FROM ledger WHERE circle_id=? AND id=?", (circle,key)).fetchone()
        if not row:
            remote=conn.execute("SELECT i.owner,i.id FROM movements m JOIN intents i ON i.id=m.intent WHERE i.circle_id=? AND m.id=?",(circle,key)).fetchone()
            if remote:
                participants={remote["owner"]}|{r[0] for r in conn.execute("SELECT signer FROM approvals WHERE intent=?",(remote["id"],))}
                if active or user in participants:
                    return participants,"",None
        if not row or (not active and user not in (row["actor_id"],row["subject_id"])):
            raise DomainError("Linked record not available.", 404)
        people = {row["subject_id"], row["actor_id"]}
        for entry in (key, row["reversal_of"]):
            if entry:
                people.update(r[0] for r in conn.execute("""SELECT signer FROM signatures s JOIN actions a ON a.id=s.action_id
                                                         WHERE a.result=?""", (entry,)))
                people.update(conn.execute("SELECT actor_id,subject_id FROM ledger WHERE id=?", (entry,)).fetchone())
        return people, "", None

    def file_case(self, user, circle, data):
        with self.db.transaction(write=True) as conn:
            member = self._membership(conn, user, circle)
            self._limit(conn, "cases", "filer", user, self.now(), 8)
            if data.link_kind in review.KINDS and len(data.evidence) < 10:
                raise DomainError("Include private evidence or a supporting statement of at least ten characters.")
            named = data.respondent
            if data.contact_reference:
                if named:
                    raise DomainError("Use either a respondent or their circle case reference.")
                contact = conn.execute("SELECT user_id FROM case_contacts WHERE circle_id=? AND reference=?",
                                       (circle,data.contact_reference)).fetchone()
                if not contact:
                    raise DomainError("Unknown circle case reference. You may also file without a reference.",404)
                named = contact[0]
            if data.link_kind=="discussion" and named:
                raise DomainError("The discussion author receives the allegation privately. Leave the respondent blank.")
            people, excerpt, author = self._linked_participants(conn, user, circle, member["active"], data.link_kind, data.link_id)
            if data.respondent and not member["active"]:
                raise DomainError("Describe the respondent in your allegation when using a former membership channel.", 403)
            respondent = named or (author if author != user else None)
            if respondent:
                self._membership(conn, respondent, circle)
                if respondent == user:
                    raise DomainError("The respondent must be a different account.")
            urgency = "urgent" if data.category == "misuse" else data.urgency
            case = uid()
            conn.execute("""INSERT INTO cases(id,circle_id,filer,respondent,category,allegation,concern,requested,link_kind,
                link_id,evidence,urgency,stage,round,created_at,phase_at,due_at) VALUES
                (?,?,?,?,?,?,?,?,?,?,?,?,'escalated',1,?,?,?)""",
                (case,circle,user,respondent,data.category,self.protection.encrypt(data.allegation),
                 self.protection.encrypt(data.concern), self.protection.encrypt(data.requested), data.link_kind,
                 data.link_id,self.protection.encrypt(data.evidence) if data.evidence else "",urgency,self.now(),self.now(),due_at(data.link_kind, self.now(), urgency)))
            conn.executemany("INSERT INTO case_conflicts VALUES (?,?)", [(case, person) for person in people])
            row = self._case(conn, case)
            if data.link_kind in review.KINDS:
                review.record(conn, row)
                independent.reported(conn, row, self.now())
            self._event(conn, row, user, "received", "Private case received.")
            if excerpt:
                self._event(conn, row, user, "reported_content", excerpt, "shared" if respondent == author else "filer")
            if data.category == "misuse":
                self._event(conn, row, user, "urgent_escalation", "Suspected financial misuse flagged for urgent simulated review.")
            self._assign(conn, row, user)
            return {"id": case}

    def list_cases(self, user, page=1):
        with self.db.transaction() as conn:
            rows = conn.execute("""SELECT * FROM cases WHERE filer=? OR respondent=? OR reviewer=? OR EXISTS
                (SELECT 1 FROM review_challenges x WHERE x.case_id=cases.id AND x.checker=? AND x.state='pending')
                ORDER BY (urgency='urgent' AND stage IN ('assigned','reviewing','escalated')) DESC,
                    created_at DESC,rowid DESC""", (user,user,user,user))
            items = []
            skipped = (page-1)*10
            for row in rows:
                try:
                    role = self._case_role(conn, row, user)
                except DomainError:
                    continue  # previous or expired external assignment
                if skipped:
                    skipped -= 1
                    continue
                items.append(self._case_summary(row, role))
                if len(items) == 11:
                    break
            available = conn.execute("SELECT MIN(available) FROM independent_staff WHERE actor=?", (user,)).fetchone()[0]
            return {"items":items[:10], "more":len(items)>10, "page":page,
                    "available": bool(available) if available is not None else None}

    def _case_summary(self, row, role):
        result = {key: row[key] for key in ("id","circle_id","category","urgency","stage","round","created_at","due_at")}
        return dict(result, role=role, overdue=row["stage"] in ("assigned","reviewing","escalated","conflict") and self.now()>row["due_at"])

    def case_detail(self, user, case):
        with self.db.transaction(write=True) as conn:
            row = self._case(conn, case)
            role = self._case_role(conn, row, user)
            result = self._case_summary(row, role)
            challenge = self._open_challenge(conn,case)
            result["conflict_pending"] = bool(challenge)
            if independent.linked(conn, row):
                independent.detail(conn, row, user, role, result, self.protection, self.now())
            if role == "conflict_check":
                result["challenge_reason"] = self.protection.private_text(challenge["reason"])
                result["challenged_name"] = conn.execute("SELECT name FROM users WHERE id=?", (challenge["challenged"],)).fetchone()[0]
                return result
            result.update(allegation=self.protection.private_text(row["allegation"]), remedy=row["remedy"], fallback=FALLBACK)
            for field in ("reviewer","respondent"):
                if row[field]:
                    result[field+"_name"] = conn.execute("SELECT name FROM users WHERE id=?", (row[field],)).fetchone()[0]
            if row["link_kind"] == "discussion" and row["respondent"]:
                result["respondent_name"] = "Comment author"
            if role != "respondent":
                result.update({key:self.protection.private_text(row[key]) for key in ("concern","requested","link_kind","link_id","evidence")})
            if role == "review":
                if row["link_kind"] in review.KINDS:
                    result["procedure"] = review.procedure(conn, row)
                result["filer_name"] = conn.execute("SELECT name FROM users WHERE id=?", (row["filer"],)).fetchone()[0]
            result["timeline"] = [dict(r) for r in conn.execute("""SELECT event,body,round,created_at,audience,
                CASE WHEN event IN ('assigned','received','escalated','urgent_escalation','remedy_pending','fallback_available','conflict')
                    THEN 'Circle procedure' WHEN actor=? THEN 'Filing party' WHEN actor=? THEN 'Responding party' ELSE 'Reviewer' END AS author_role
                FROM case_events
                WHERE case_id=? AND (audience='shared' OR audience=? OR ?='review') ORDER BY id""", (row["filer"],row["respondent"],case,role,role))]
            for entry in result["timeline"]:
                entry["body"] = self.protection.private_text(entry["body"])
            return result

    def _review_note(self, note):
        if len(note.strip()) < 10:
            raise DomainError("Record the evidence and outcome of the review.")
        return self.protection.encrypt(note)

    def case_step(self, user, case, step, data):
        with self.db.transaction(write=True) as conn:
            row = self._case(conn, case)
            role = self._case_role(conn, row, user)
            stage = row["stage"]
            external = independent.linked(conn, row)
            if external:
                independent.enforce_deadline(conn, row, self.now())
            self._limit(conn, "case_events", "actor", user, self.now(), 100)
            if role == "conflict_check":
                return self._rule_conflict(conn,row,user,step,data)
            if step == "statement":
                if stage == "closed":
                    raise DomainError("Appeal the outcome to add new statements.", 409)
                audience = "shared" if data.shared else role
                self._event(conn, row, user, "statement", data.body, audience)
                if external and role != "review":
                    independent.reported(conn, row, self.now())
            elif step in ("challenge", "escalate", "retry", "appeal"):
                self._routing_step(conn, row, user, role, step, data)
            else:
                if role != "review":
                    raise DomainError("Only the assigned independent reviewer may perform this step.", 403)
                if step == "acknowledge" and stage == "assigned":
                    conn.execute("UPDATE cases SET stage='reviewing' WHERE id=?", (case,))
                    self._event(conn, row, user, "acknowledged", "The reviewer acknowledged the case.")
                elif step == "triage" and stage in ("reviewing", "decided") and external:
                    self._review_note(data.body)
                    self._event(conn, row, user, "triaged", data.body, "review")
                elif step in ("hold", "release"):
                    review.hold(conn, row, user, step, self._review_note(data.body), self.now())
                    self._event(conn, row, user, step, data.body, "review")
                elif step == "urgency" and stage in ("assigned","reviewing"):
                    if row["category"] == "misuse" and data.urgency != "urgent":
                        raise DomainError("Suspected financial misuse retains urgent classification.", 409)
                    conn.execute("UPDATE cases SET urgency=?,due_at=? WHERE id=?",
                                 (data.urgency,due_at(row["link_kind"], row["phase_at"], data.urgency),case))
                    self._event(conn, row, user, "classified", "Response target classified as " + data.urgency + ".")
                elif step == "decide" and stage == "reviewing":
                    if len(data.body.strip()) < 10:
                        raise DomainError("Give a reasoned outcome of at least ten characters.")
                    if data.remedy == "incident" and not data.exceptions_checked:
                        raise DomainError("Check hardship, provider and access exceptions before recording an incident.", 409)
                    self._valid_remedy(conn,row,data.remedy)
                    if external or data.remedy in independent.RELIEF or data.remedy == "material_conflict":
                        independent.remedy(conn, row, user, data.remedy, self._review_note(data.body), self.now())
                    conn.execute("""UPDATE cases SET stage='decided',remedy=?,
                        first_decider=CASE WHEN round=1 THEN ? ELSE first_decider END WHERE id=?""", (data.remedy,user,case))
                    # Keep every initial decision maker ineligible on appeal, including replaced reviewers.
                    if row["round"] == 1:
                        self._event(conn, row, user, "initial_decision", data.body)
                    else:
                        self._event(conn, row, user, "appeal_decision", data.body)
                    self._event(conn, row, user, "remedy_pending", data.remedy)
                    self._remedy_notice(conn, row, data.remedy)
                elif step == "complete" and stage == "decided":
                    self._complete_remedy(conn,row,user,data.body)
                else:
                    raise DomainError("This step is unavailable in the current case state.", 409)
            if step not in ("challenge","retry","appeal"):
                self._case_notify(conn, self._case(conn, case))
            return {"id": case, "stage": self._case(conn,case)["stage"]}

    def _rule_conflict(self, conn, row, user, step, data):
        challenge = self._open_challenge(conn,row["id"])
        if step == "challenge":
            conn.execute("INSERT OR IGNORE INTO case_conflicts VALUES (?,?)",(row["id"],user))
            self._event(conn,row,user,"checker_recused",data.body,"review")
            self._assign_checker(conn,row,user)
        elif step == "rule-conflict":
            if len(data.body.strip()) < 10:
                raise DomainError("Give a reason for the conflict ruling.")
            outcome = "upheld" if data.uphold else "dismissed"
            conn.execute("UPDATE review_challenges SET state=? WHERE id=?",(outcome,challenge["id"]))
            self._event(conn,row,user,"conflict_"+outcome,data.body)
            if data.uphold:
                conn.execute("INSERT OR IGNORE INTO case_conflicts VALUES (?,?)",(row["id"],challenge["challenged"]))
                independent.disqualify(conn, row, challenge["challenged"], user,
                                        self.protection.encrypt(data.body), self.now())
                conn.execute("UPDATE cases SET remedy='' WHERE id=?", (row["id"],))
                self._assign(conn,row,user)
            else:
                conn.execute("UPDATE cases SET stage=? WHERE id=?",(challenge["prior_stage"],row["id"]))
                self._case_notify(conn,self._case(conn,row["id"]))
        else:
            raise DomainError("A conflict checker can only rule on the challenge or recuse.",403)
        return {"id":row["id"],"stage":self._case(conn,row["id"])["stage"]}

    def _routing_step(self, conn, row, user, role, step, data):
        case, stage = row["id"], row["stage"]
        if step == "appeal":
            if role == "review":
                raise DomainError("Only a party may appeal.", 403)
            if row["round"] != 1 or stage not in ("decided","closed"):
                raise DomainError("One appeal is available after an initial decision.", 409)
            if not row["remedy"] and independent.linked(conn, row):
                raise DomainError("This payment closed before any decision. File a separate concern.", 409)
            conn.execute("""INSERT OR IGNORE INTO case_conflicts SELECT case_id,actor FROM case_events
                WHERE case_id=? AND event='initial_decision'""", (case,))
            conn.execute("UPDATE cases SET round=2,remedy='',phase_at=?,due_at=? WHERE id=?",
                         (self.now(), due_at(row["link_kind"], self.now(), row["urgency"]),case))
            row = self._case(conn,case)
            self._event(conn,row,user,"appealed",data.body,role)
        elif step == "retry":
            if stage != "escalated" or role == "review":
                raise DomainError("Only a party to an unresolved case may retry assignment.", 409)
            if self._open_challenge(conn,case):
                self._assign_checker(conn,row,user)
                return
        elif step == "challenge":
            if not row["reviewer"] or stage == "closed":
                raise DomainError("There is no active review to challenge.", 409)
            if stage == "decided" and independent.linked(conn, row):
                raise DomainError("Appeal the decision to challenge the reviewer.", 409)
            if role != "review":
                if self._open_challenge(conn,case):
                    raise DomainError("An independent conflict check is already pending.",409)
                if conn.execute("""SELECT 1 FROM review_challenges WHERE case_id=? AND round=? AND challenged=?
                    AND party=? AND state='dismissed'""",(case,row["round"],row["reviewer"],user)).fetchone():
                    raise DomainError("This challenge has been heard. You can request independent fallback.",409)
                conn.execute("INSERT INTO review_challenges VALUES (?,?,?,?,?,NULL,?,?,'pending')",
                             (uid(),case,row["round"],row["reviewer"],user,self.protection.encrypt(data.body),stage))
                self._event(conn,row,user,"challenge_filed",data.body,role)
                self._assign_checker(conn,row,user)
                return
            conn.execute("UPDATE review_challenges SET state='recused' WHERE case_id=? AND state='pending'",(case,))
            conn.execute("INSERT OR IGNORE INTO case_conflicts VALUES (?,?)", (case,user))
            independent.disqualify(conn, row, user, user, self.protection.encrypt(data.body), self.now())
            self._event(conn,row,user,"reviewer_recused",data.body,"review")
            conn.execute("UPDATE cases SET remedy='' WHERE id=?", (case,))
        else:
            self._event(conn,row,user,"escalation_requested",data.body,role)
            self._event(conn,row,user,"fallback_available",FALLBACK)
            # A party can seek outside help without displacing the assigned reviewer.
            return
        self._assign(conn,row,user)

    def _remedy_notice(self, conn, row, remedy):
        circle, target = row["circle_id"], row["link_id"]
        if remedy == "correction":
            recipients = [r[0] for r in conn.execute("SELECT user_id FROM memberships WHERE circle_id=? AND active=1 AND role='steward'", (circle,))]
            message = "Review the referenced ledger entry for a possible linked correction."
            request = None
        elif remedy == "reconsideration":
            recipients = [conn.execute("SELECT applicant_id FROM requests WHERE id=?", (target,)).fetchone()[0]]
            message = "You may submit a linked reconsideration of this request for a fresh vote."
            request = target
        else:
            return
        for recipient in recipients:
            conn.execute("""INSERT INTO notifications(id,user_id,circle_id,request_id,message,created_at,operation,record_id)
                VALUES (?,?,?,?,?,?,?,?)""",(uid(),recipient,circle,request,message,self.now(),remedy,target))

    def _valid_remedy(self, conn, row, remedy):
        review.validate(conn, row, remedy)
        if remedy == "correction" and (row["link_kind"] != "transaction" or not conn.execute(
                """SELECT 1 FROM ledger WHERE id=?1 AND circle_id=?2 AND kind!='reversal' UNION ALL SELECT 1 FROM movements m JOIN intents i ON i.id=m.intent WHERE m.id=?1 AND i.circle_id=?2 AND m.parent IS NULL""", (row["link_id"],row["circle_id"])).fetchone()):
            raise DomainError("A correction needs a linked original ledger entry.",409)
        if remedy == "reconsideration":
            req = conn.execute("SELECT * FROM requests WHERE id=? AND circle_id=?", (row["link_id"],row["circle_id"])).fetchone()
            if row["link_kind"] != "request" or not req or req["status"] not in ("rejected","expired") or req["reconsideration_of"]:
                raise DomainError("Reconsideration needs an eligible original request.",409)
        if remedy in MODERATION and row["category"] not in ("conduct","steward"):
            raise DomainError("A moderation remedy requires a conduct case.",409)
        if remedy in ("hide","restore"):
            if row["link_kind"] == "discussion":
                author = conn.execute("SELECT author_id FROM comments WHERE id=?", (row["link_id"],)).fetchone()[0]
                latest = conn.execute("SELECT event,case_id FROM discussion_moderation WHERE comment_id=? ORDER BY id DESC LIMIT 1",
                                      (row["link_id"],)).fetchone()
                visibility = "hidden" if latest and latest["event"]=="hide" else "visible"
            elif row["link_kind"] in ("post","comment"):
                item = self._content(conn,row["circle_id"],row["link_id"],visible=False)
                author, visibility = item["author"], item["visibility"]
                latest = conn.execute("""SELECT case_id FROM content_history WHERE content_id=? AND event IN ('hide','restore')
                                         ORDER BY id DESC LIMIT 1""", (item["id"],)).fetchone()
            else:
                raise DomainError("Choose a case linked to the reported content.",409)
            if author != row["respondent"]:
                raise DomainError("The content author must be a responding party.",409)
            if visibility != ("visible" if remedy == "hide" else "hidden"):
                raise DomainError("Content is ineligible for this visibility change.",409)
            if remedy == "restore" and (row["round"] != 2 or not latest or latest["case_id"] != row["id"]):
                raise DomainError("Restoration requires an independent appeal of the original moderation.",409)
        if remedy in ("suspend","reinstate") and not row["respondent"]:
            raise DomainError("An access remedy needs a responding party.",409)

    def _complete_remedy(self, conn, row, user, note):
        remedy, circle, target = row["remedy"], row["circle_id"], row["link_id"]
        self._valid_remedy(conn,row,remedy)
        if row["link_kind"] in review.KINDS:
            review.complete(conn,row,user,self._review_note(note),self.now())
        if remedy == "correction":
            if not conn.execute("""SELECT 1 FROM ledger WHERE circle_id=?1 AND reversal_of=?2 UNION ALL SELECT 1 FROM movements m JOIN intents i ON i.id=m.intent WHERE i.circle_id=?1 AND m.parent=?2 AND m.kind IN ('refund','return')""", (circle,target)).fetchone():
                raise DomainError("Await the separately authorized linked ledger correction.",409)
        elif remedy == "reconsideration":
            if not conn.execute("SELECT 1 FROM requests WHERE circle_id=? AND reconsideration_of=?", (circle,target)).fetchone():
                raise DomainError("Await the applicant's linked request for a fresh vote.",409)
        elif remedy in ("hide","restore") and row["link_kind"]=="discussion":
            conn.execute("""INSERT INTO discussion_moderation(comment_id,case_id,actor,event,reason,created_at)
                            VALUES (?,?,?,?,?,?)""", (target,row["id"],user,remedy,self.protection.encrypt(note),self.now()))
        elif remedy in ("hide","restore"):
            item = self._content(conn,circle,target,visible=False)
            conn.execute("UPDATE content SET visibility=? WHERE id=?", ("hidden" if remedy=="hide" else "visible",target))
            conn.execute("""INSERT INTO content_history(content_id,actor,event,previous_body,reason,created_at,case_id)
                VALUES (?,?,?,?,?,?,?)""", (target,user,remedy,item["body"],self.protection.encrypt(note),self.now(),row["id"]))
        elif remedy in ("suspend","reinstate"):
            self._restrict(conn,row,remedy)
        conn.execute("UPDATE cases SET stage='closed' WHERE id=?", (row["id"],))
        self._event(conn,row,user,"remedy_completed",note)

    def _restrict(self, conn, row, remedy):
        circle, target = row["circle_id"], row["respondent"]
        member = self._membership(conn,target,circle)
        if remedy == "suspend":
            if not member["active"]:
                raise DomainError("The respondent is already inactive.",409)
            if member["role"] == "steward" and len(self._stewards(conn,circle) - {target}) == 0:
                raise DomainError("The circle needs a remaining steward. Use another remedy.",409)
            conn.execute("INSERT INTO restrictions VALUES (?,?,?)", (circle,target,row["id"]))
            conn.execute("UPDATE memberships SET active=0 WHERE circle_id=? AND user_id=?", (circle,target))
            conn.execute("""UPDATE eligible_voters SET revoked=1 WHERE user_id=? AND request_id IN
                (SELECT id FROM requests WHERE circle_id=? AND status='voting')""", (target,circle))
        else:
            restriction = conn.execute("SELECT case_id FROM restrictions WHERE circle_id=? AND user_id=?", (circle,target)).fetchone()
            if not restriction or restriction[0] != row["id"]:
                raise DomainError("Reinstatement must address the original suspension on appeal.",409)
            conn.execute("DELETE FROM restrictions WHERE circle_id=? AND user_id=?", (circle,target))
            conn.execute("UPDATE memberships SET active=1 WHERE circle_id=? AND user_id=?", (circle,target))
        self._membership_changed(conn,circle,target,member["role"]=="steward")
