"""Appoint external synthetic staff once, before a circle's first v6 agreement."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring import independent
from commonspring.db import Database


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--circle", required=True, help="Synthetic circle ID")
    for duty in independent.DUTIES:
        parser.add_argument("--" + duty, required=True, help="Existing synthetic account email")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Choose the existing local simulation database.")
    db = Database(args.database)
    with db.transaction(True) as c:
        if c.execute("PRAGMA user_version").fetchone()[0] != 6 or not c.execute(
                "SELECT 1 FROM environment WHERE mode='simulation' AND restored IS NULL").fetchone():
            parser.error("Choose a schema 6, current simulation database.")
        actors = []
        for duty in independent.DUTIES:
            account = c.execute("SELECT id FROM users WHERE email=?", (getattr(args, duty).lower(),)).fetchone()
            if not account:
                parser.error("Register the synthetic " + duty + " account first.")
            actors.append(account[0])
        independent.configure(c, args.circle, *actors, int(time.time()))
    print("Five synthetic staff appointed. Check coverage before activation.")


if __name__ == "__main__":
    main()
