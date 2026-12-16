"""Bounded synthetic delivery. Test receipts never attest to an external message."""
from . import support


def remind(c, now, limit=25):
    for key,phase,_,end in c.execute("SELECT * FROM reminders WHERE due<=? ORDER BY due LIMIT ?",
                                     (now,min(max(0,limit),100))).fetchall():
        n = support.get(c,key)
        if now < end and n["status"] == "open":
            members = support.audience(c,key)
            if phase == "vote" and n["decision"] == "voting":
                members = [r[0] for r in c.execute("SELECT voter FROM electorate WHERE need=? AND choice IS NULL AND revoked=0", (key,))]
                support.notify(c,n,members,phase+" reminder",now,"Voting closes soon. Review the published deadline.")
            elif phase == "opt-out" and n["decision"] == "provisional":
                support.notify(c,n,members,phase+" reminder",now,"The personal opt-out deadline is approaching.")
            elif phase == "funding" and n["decision"] in ("approved","none"):
                support.notify(c,n,members or [n["applicant"]],phase+" reminder",now,"Funding closes soon. Any additional gift is optional.")
        c.execute("DELETE FROM reminders WHERE need=? AND phase=?", (key,phase))


def test_delivery(c, notice, now):
    c.execute("INSERT OR IGNORE INTO test_receipts VALUES(?,?)", (notice["id"],now))


def deliver(c, now, adapter=test_delivery, limit=50):
    rows = c.execute("""SELECT d.id,n.message,d.attempts FROM deliveries d LEFT JOIN notifications n ON n.id=d.id
        WHERE state='queued' AND due<=? ORDER BY due,d.rowid LIMIT ?""", (now,min(max(0,limit),100))).fetchall()
    for row in rows:
        attempt = row["attempts"]+1
        try:
            if row["message"] is None:
                raise OSError("expired")
            adapter(c,row,now)
        except OSError:
            c.execute("""UPDATE deliveries SET state=?,attempts=?,due=?,error='Test delivery unavailable'
                WHERE id=?""", ("failed" if attempt>=5 else "queued",attempt,now+60*2**(attempt-1),row["id"]))
        else:
            c.execute("""UPDATE deliveries SET state='delivered',attempts=?,delivered=?,error=NULL
                         WHERE id=?""", (attempt,now,row["id"]))
    return len(rows)
