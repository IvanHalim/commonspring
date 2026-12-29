"""Finite, transaction-local exposure checks. Amounts are whole IDR."""
from .domain import DomainError


def preset(c):
    return c.execute("SELECT * FROM pilot_limits").fetchone()


def _cap(total, maximum, label):
    if total > maximum:
        raise DomainError(f"{label} limit of Rp{maximum:,} exceeded. Reduce the amount or review existing holds.", 409)


def check_term(c, circle, draft):
    p = preset(c)
    if p["circle"] and (circle, draft.arrangement, draft.starts, draft.ends) != (
            p["circle"], p["model"], p["starts"], p["ends"]):
        raise DomainError("Use the configured circle, model and dates for this pilot.", 409)


def check_roster(c, size):
    _cap(size, preset(c)["seats"], "Participation")


def check_request(c, amount):
    _cap(amount, preset(c)["request"], "Payment")


def check_assessment(c, owner, amount):
    _cap(amount, preset(c)["deduction"], "Individual assessment")


_PENDING = """ FROM intents i JOIN term_intents x ON x.intent=i.id JOIN terms t ON t.id=x.term
 LEFT JOIN topups u ON u.id=i.id WHERE i.kind='collection' AND i.state IN ('queued','pending','uncertain','settling')"""


def check_commit(c, owner, amount):
    committed = c.execute("SELECT COALESCE(SUM(committed),0) FROM ownership_totals WHERE owner=?", (owner,)).fetchone()[0]
    pending = c.execute("SELECT COALESCE(SUM(i.amount-(i.amount*t.personal_pct/100)),0)" + _PENDING +
                        " AND u.id IS NULL AND i.owner=?", (owner,)).fetchone()[0]
    _cap(amount+committed+pending, preset(c)["member"], "Member commitment")


def check_incoming(c, amount):
    balances = c.execute("SELECT COALESCE(SUM(max(balance,0)),0) FROM ownership_totals").fetchone()[0]
    pending = c.execute("SELECT COALESCE(SUM(i.amount),0)" + _PENDING).fetchone()[0]
    _cap(amount+balances+pending, preset(c)["funds"], "Total funds")


def outgoing_available(c, need_id=None):
    total = c.execute("""SELECT COALESCE(SUM(amount),0) FROM allocations
        WHERE state IN ('reserved','finalized','submitted','uncertain','paid','reversed')
        AND (kind!='settlement' OR NOT EXISTS(SELECT 1 FROM terms t WHERE t.id=allocations.term AND t.policy_version=6))
        AND (? IS NULL OR need IS NOT ?)""", (need_id,need_id)).fetchone()[0]
    return preset(c)["outgoing"]-total


def check_outgoing(c, amount, need_id=None):
    limit = preset(c)["outgoing"]
    _cap(amount+limit-outgoing_available(c, need_id), limit, "Cumulative outgoing activity")


def configure_pilot(c, circle, starts, ends):
    """Pin a synthetic circle before the first proposal. Never silently switch a funded book."""
    if (preset(c)["circle"] or c.execute("SELECT mode FROM environment").fetchone()[0] != "simulation" or
            starts <= 0 or starts >= ends or c.execute("SELECT 1 FROM terms").fetchone() or
            c.execute("SELECT COUNT(*) FROM circles").fetchone()[0] != 1 or
            c.execute("SELECT 1 FROM ledger UNION ALL SELECT 1 FROM intents").fetchone()):
        raise DomainError("Configure one empty pilot circle and valid fixed dates before activity.", 409)
    c.execute("""UPDATE pilot_limits SET circle=?, starts=?, ends=?, seats=10, model='shared',
              member=100000, deduction=20000, request=200000, funds=1200000, outgoing=1500000""",
              (circle,starts,ends))
    check_roster(c, c.execute("SELECT count(*) FROM memberships WHERE active").fetchone()[0])


def exclude_founding(c):
    # The founding-fund fixture remains available outside the selected pilot.
    if c.execute("PRAGMA user_version").fetchone()[0] >= 5 and preset(c)["circle"]:
        raise DomainError("This pilot is limited to one private circle and its selected agreement.",409)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from pathlib import Path
    from .db import Database
    parser = ArgumentParser(description="Pin one unfunded synthetic shared pilot. Times are Unix seconds.")
    parser.add_argument("database",type=Path)
    parser.add_argument("circle")
    parser.add_argument("starts",type=int)
    parser.add_argument("ends",type=int)
    args = parser.parse_args()
    db = Database(args.database.resolve(strict=True))
    db.initialize()
    with db.transaction(True) as c:
        configure_pilot(c,args.circle,args.starts,args.ends)
        print(dict(preset(c)))
