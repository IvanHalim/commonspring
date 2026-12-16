"""Schema 4 blockers. The same read-only report runs again under the upgrade lock."""
from contextlib import closing
from pathlib import Path
import sqlite3


def blockers(c):
    if c.execute("PRAGMA user_version").fetchone()[0] != 4:
        return []
    checks = (
        ("agreement", "SELECT id,id,state FROM terms WHERE state IN ('draft','proposed','ready','active')"),
        ("request", "SELECT term,id,status FROM needs WHERE status IN ('open','draft','finalized','submitted','uncertain')"),
        ("transfer", "SELECT term,id,state FROM payment_orders WHERE state NOT IN ('paid','reversed','cancelled','failed')"),
        ("allocation", "SELECT term,id,state FROM allocations WHERE state NOT IN ('paid','reversed','released')"),
        ("payment evidence", """SELECT x.term,i.id,i.state FROM term_intents x JOIN intents i ON i.id=x.intent
          WHERE i.state NOT IN ('confirmed','refunded','returned','failed') AND (i.sent IS NOT NULL OR i.state!='stale')"""),
        ("personal claim", "SELECT term,'member funds',balance FROM ownership_totals WHERE owner!='' AND balance!=0"),
        ("open review", """SELECT l.term,c.id,c.stage FROM review_links l JOIN cases c ON c.id=l.case_id
          WHERE c.stage!='closed' AND c.remedy IN ('invalid_veto','invalid_award')"""),
        ("hold", "SELECT n.term,h.case_id,h.at FROM safety_holds h JOIN needs n ON n.id=h.need WHERE h.released IS NULL"),
    )
    return [f"{term} / {name} {key} ({state})" for name, sql in checks for term, key, state in c.execute(sql)]


def preflight(c):
    issues = blockers(c)
    if issues:
        raise RuntimeError("Upgrade blocked. In the isolated prior release reconcile original instructions, "
                           "resolve obligations and close or explicitly transition before retrying.\n" + "\n".join(issues))


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("database", type=Path)
    with closing(sqlite3.connect(cli.parse_args().database.resolve(strict=True).as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        try:
            preflight(db)
        except RuntimeError as err:
            cli.exit(1, str(err)+"\n")
        print("No schema 4 cutover blockers detected. Inspect the backup and stop other writers before migration.")
