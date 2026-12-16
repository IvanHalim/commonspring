"""Plaintext copies for unprotected, synthetic simulation migration only."""

import argparse
import os
from pathlib import Path
import sqlite3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination')
    parser.add_argument('--database', default='data/commonspring.sqlite3')
    args = parser.parse_args()
    source, destination = Path(args.database).resolve(), Path(args.destination).resolve()
    if not source.is_file():
        raise SystemExit('Source database does not exist.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents accidentally replacing a previous backup.
    try:
        with os.fdopen(os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb"):
            pass
    except FileExistsError:
        raise SystemExit('Destination already exists. Choose a new backup filename.') from None
    try:
        src = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
        dst = sqlite3.connect(destination)
        try:
            if src.execute("SELECT 1 FROM sqlite_master WHERE name='environment'").fetchone() and src.execute("SELECT mode FROM environment").fetchone()[0]!="simulation":
                raise ValueError("Use scripts/recovery.py for protected provider backups.")
            if src.execute("PRAGMA user_version").fetchone()[0] >= 5 and src.execute(
                    "SELECT seq FROM recovery_state").fetchone()[0]:
                raise ValueError("Protected histories require scripts/recovery.py backup.")
            src.backup(dst)
            dst.execute("PRAGMA foreign_keys=ON")
            if dst.execute("PRAGMA user_version").fetchone()[0] >= 4:
                # Even a snapshot with no terms might predate a later commitment.
                dst.execute("UPDATE environment SET restored=unixepoch(),cleared=NULL")
                dst.execute("DELETE FROM sessions")
                if dst.execute("PRAGMA user_version").fetchone()[0] >= 5:
                    dst.execute("DELETE FROM factor_fragments")
                    dst.execute("UPDATE reconstructions SET completed=unixepoch() WHERE completed IS NULL")
                dst.commit()
            if dst.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Backup contains inconsistent records.")
            result = dst.execute('PRAGMA integrity_check').fetchone()[0]
            if result != 'ok':
                raise RuntimeError(f'Backup integrity check: {result}')
        finally:
            src.close()
            dst.close()
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    print(f'Backup created: {destination.name}')


if __name__ == '__main__':
    main()
