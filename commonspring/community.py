"""Small-circle profiles and chronological, visibility-filtered community content."""
from .domain import DomainError, uid


class Community:
    def profile(self, user, circle=None, target=None):
        target = target if circle else user
        with self.db.transaction() as conn:
            membership = {}
            if circle:
                self._access(conn, user, circle)
                self._access(conn, target, circle)
                membership = dict(conn.execute("SELECT joined_at,role FROM memberships WHERE circle_id=? AND user_id=?",
                                               (circle, target)).fetchone())
                membership["case_contact"] = conn.execute("SELECT reference FROM case_contacts WHERE circle_id=? AND user_id=?", (circle,target)).fetchone()[0]
            name = conn.execute("SELECT name FROM users WHERE id=?", (target,)).fetchone()[0]
            profile = conn.execute("SELECT introduction,interests,skills,offers,shared FROM profiles WHERE user_id=?", (target,)).fetchone()
            result = dict(name=name, **membership)
            if user == target or (profile and profile["shared"]):
                result.update(dict(profile) if profile else dict(introduction="", interests="", skills="", offers="", shared=False))
            return result

    def edit_profile(self, user, data):
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE users SET name=? WHERE id=?", (data.name, user))
            conn.execute("""INSERT INTO profiles VALUES (?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                introduction=excluded.introduction,interests=excluded.interests,skills=excluded.skills,
                offers=excluded.offers,shared=excluded.shared""",
                (user, data.introduction, data.interests, data.skills, data.offers, data.shared))
        return {"ok": True}

    @staticmethod
    def _limit(conn, table, actor_column, user, now, maximum):
        # Callers supply only constant table/column names. Limits span all circles.
        count = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {actor_column}=? AND created_at>?",
                             (user, now-3600)).fetchone()[0]
        if count >= maximum:
            raise DomainError("Hourly limit reached. Try again after the oldest entry is an hour old.", 429)

    @staticmethod
    def _content(conn, circle, item, visible=True):
        row = conn.execute("""SELECT c.*,p.visibility AS parent_visibility FROM content c
            LEFT JOIN content p ON p.id=c.parent WHERE c.circle_id=? AND c.id=?""", (circle, item)).fetchone()
        if not row or (visible and (row["visibility"] != "visible" or row["parent_visibility"] not in (None, "visible"))):
            raise DomainError("Content not available.", 404)
        return row

    def publish(self, user, circle, body, kind, parent=None):
        with self.db.transaction(write=True) as conn:
            import os
            if self.essential_backlog(conn)>=max(1,int(os.getenv("COMMONSPRING_WORK_LIMIT","2000"))):
                raise DomainError("New feed posts are temporarily paused while payment evidence is processed.",503)
            self._access(conn, user, circle, steward=kind == "announcement")
            self._consent(conn, circle, user)
            if parent:
                post = self._content(conn, circle, parent)
                if post["parent"] or kind != "comment":
                    raise DomainError("Comments belong to a top-level post.", 409)
            self._limit(conn, "content", "author", user, self.now(), 30)
            item = uid()
            conn.execute("INSERT INTO content VALUES (?,?,?,?,?,?,'open','visible',?,NULL)",
                         (item, circle, user, parent, kind, body, self.now()))
            return {"id": item}

    @staticmethod
    def _public_content(row, user):
        return {**{k: row[k] for k in ("id","kind","body","status","created_at","edited_at","name")},
                "mine": row["author"] == user, "thanked": bool(row["thanked"]), "appreciated": row["author"] == user and bool(row["appreciated"])}

    def _posts(self, conn, circle, user, offset, limit, kind=None, parent=None):
        rows = conn.execute("""SELECT c.*,u.name,EXISTS(SELECT 1 FROM thanks t WHERE t.content_id=c.id
            AND t.user_id=?) AS thanked, EXISTS(SELECT 1 FROM thanks t WHERE t.content_id=c.id) AS appreciated FROM content c JOIN users u ON u.id=c.author
            WHERE c.circle_id=? AND c.parent IS ? AND c.visibility='visible' AND (? IS NULL OR kind=?)
            ORDER BY c.created_at DESC,c.rowid DESC LIMIT ? OFFSET ?""", (user, circle, parent, kind, kind, limit, offset))
        return [self._public_content(row, user) for row in rows]

    def feed(self, user, circle, page=1, parent=None):
        with self.db.transaction() as conn:
            self._access(conn, user, circle)
            if parent:
                row = self._content(conn, circle, parent)
                if row["parent"]:
                    raise DomainError("Post not found.", 404)
            rows = self._posts(conn, circle, user, (page-1)*10, 11, parent=parent)
            result = dict(items=rows[:10], more=len(rows)>10, page=page)
            if parent:
                user_name = conn.execute("SELECT name FROM users WHERE id=?", (row["author"],)).fetchone()[0]
                thanked = conn.execute("SELECT 1 FROM thanks WHERE content_id=? AND user_id=?", (parent, user)).fetchone()
                result["post"] = self._public_content(dict(row, name=user_name, thanked=bool(thanked),
                    appreciated=conn.execute("SELECT 1 FROM thanks WHERE content_id=?", (parent,)).fetchone()), user)
            return result

    def change_content(self, user, circle, item, event, value=""):
        with self.db.transaction(write=True) as conn:
            self._access(conn, user, circle)
            row = self._content(conn, circle, item)
            if event == "thank":
                if row["author"] == user:
                    raise DomainError("Appreciation is for another member's contribution.", 403)
                conn.execute("INSERT OR IGNORE INTO thanks VALUES (?,?)", (item, user))
                return {"thanked": True}
            if row["author"] != user:
                raise DomainError("Only the author may change this item.", 403)
            self._limit(conn, "content_history", "actor", user, self.now(), 60)
            if event == "edit":
                conn.execute("UPDATE content SET body=?,edited_at=? WHERE id=?", (value, self.now(), item))
            elif event == "delete":
                conn.execute("UPDATE content SET visibility='deleted' WHERE id=?", (item,))
            elif event == "status" and row["kind"] in ("help","offer"):
                conn.execute("UPDATE content SET status=? WHERE id=?", (value, item))
            else:
                raise DomainError("Only help posts have a fulfillment status.", 409)
            conn.execute("""INSERT INTO content_history(content_id,actor,event,previous_body,reason,created_at)
                            VALUES (?,?,?,?,?,?)""", (item, user, event, row["body"], value if event == "status" else "", self.now()))
            return {"ok": True}
