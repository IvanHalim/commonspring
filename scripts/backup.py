"""Consistent online SQLite backup; never overwrite an existing destination."""

import argparse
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
        with destination.open('xb'):
            pass
    except FileExistsError:
        raise SystemExit('Destination already exists. Choose a new backup filename.') from None
    try:
        src = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
        dst = sqlite3.connect(destination)
        try:
            if src.execute("SELECT 1 FROM sqlite_master WHERE name='environment'").fetchone() and src.execute("SELECT mode FROM environment").fetchone()[0]!="simulation":
                raise ValueError("Use scripts/recovery.py for protected provider backups.")
            src.backup(dst)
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
