"""Protected portable backups and fail-closed restoration into a new path."""
import os
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from cryptography.fernet import Fernet


def protect(path):
    return os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb")


def check(c):
    if c.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or c.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Backup failed database integrity checks.")


def backup(source,destination,key):
    source=Path(source).resolve(strict=True)
    with tempfile.TemporaryDirectory() as folder:
        snapshot=Path(folder)/"snapshot"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src,closing(sqlite3.connect(snapshot)) as dst:
            src.backup(dst)
            check(dst)
        if snapshot.stat().st_size>128*1024**2:
            raise ValueError("Protected backup exceeds the measured 128 MiB single-file limit.")
        sealed=Fernet(key).encrypt(snapshot.read_bytes())
        with protect(destination) as out:
            out.write(sealed)
            out.flush()
            os.fsync(out.fileno())


def restore(source,destination,key,now=None):
    target=Path(destination).resolve()
    if target.exists():
        raise FileExistsError("Restore requires a new destination.")
    now=int(time.time()) if now is None else now
    if Path(source).stat().st_size>180*1024**2:
        raise ValueError("Backup exceeds configured size.")
    plain=Fernet(key).decrypt(Path(source).read_bytes())
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage=Path(folder)/"restored"
        with protect(stage) as f:
            f.write(plain)
        with closing(sqlite3.connect(stage)) as c:
            check(c)
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA journal_mode=DELETE")
            if c.execute("PRAGMA user_version").fetchone()[0] not in (3,4):
                raise ValueError("Upgrade a separate historical simulation copy before using protected restore.")
            c.execute("UPDATE environment SET restored=?,cleared=NULL",(now,))
            c.execute("""INSERT OR IGNORE INTO restore_requests SELECT id FROM requests WHERE status IN ('voting','approved','unfunded')""")
            c.execute("DELETE FROM sessions")
            c.execute("UPDATE actions SET state='stale' WHERE state='pending'")
            c.execute("""UPDATE intents SET state='uncertain',sent=COALESCE(sent,?),due=?
                         WHERE state IN ('queued','draft','uncertain','pending','settling','return_pending')""",(now,now))
            c.execute("UPDATE runs SET state='incomplete' WHERE state='scanning'")
            c.execute("INSERT OR REPLACE INTO pauses VALUES('account','Restored copy requires full provider reconciliation','restore',?)",(now,))
            c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('restore','restored; outgoing paused','account',?)",(now,))
            c.commit()
            check(c)
        os.link(stage,target)  # atomic exclusive publish on the same filesystem
