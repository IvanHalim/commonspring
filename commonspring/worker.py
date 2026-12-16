"""Bounded local worker with independent reconciliation windows and notification retention."""
import time
from .domain import DomainError


def tick(s,pay,recon,limit=20):
    now=s.now()
    with s.db.transaction(True) as c:
        if c.execute("SELECT restored FROM environment").fetchone()[0] is None:
            from . import support, notices
            support.tick(c, now)
            notices.remind(c,now)
            notices.deliver(c,now)
        c.execute("""DELETE FROM notifications WHERE id IN (SELECT id FROM notifications
                     WHERE (read_at IS NOT NULL AND created_at<?) OR created_at<? ORDER BY created_at LIMIT 200)""",
                  (now-30*86400,now-90*86400))
        circles=c.execute("""SELECT c.id,MIN(m.user_id) FROM circles c JOIN memberships m ON m.circle_id=c.id
            WHERE m.role='steward' AND m.active AND NOT EXISTS (SELECT 1 FROM audit_events a WHERE
            a.circle_id=c.id AND a.event='reminders.sent' AND a.created_at>?) GROUP BY c.id ORDER BY c.id LIMIT 2""",
            (now-30*86400,)).fetchall()
    for circle,steward in circles:
        try:
            s.reminders(steward,circle)
        except DomainError:
            pass
    processed=0
    if pay.p:
        while processed<min(limit,100) and pay.work():
            processed+=1
        with s.db.transaction() as c:
            last=c.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
            first=c.execute("SELECT opened FROM environment").fetchone()[0]
            deep=c.execute("SELECT MAX(end) FROM runs WHERE complete AND start<=?",(first,)).fetchone()[0]
        if not last or last["state"]=="scanning" or last["at"]<=now-(300 if last["state"]=="incomplete" else 3600):
            recon.run(full=not deep or deep<now-7*86400,pages=2)
    from .operations import heartbeat
    heartbeat(s,now)
    return processed
