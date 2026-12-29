"""Encrypted SQLite snapshots and opt-in synchronous recovery checkpoints.

A complete checkpoint is the SQLite image under the application write lock
and a separate, authenticated receipt created only after SQLite commits.
The protected service never acknowledges a write without both. Missing
receipts require investigation, never inferred completion.
"""
import hashlib
import json
import os
import sqlite3
import tempfile
import time
import zlib
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from .domain import DomainError

LIMIT = 128 * 1024**2


def keys(value):
    raw = value.decode("ascii") if isinstance(value, bytes) else value
    return [k.strip() for k in raw.split(",") if k.strip()]


def keyring(value):
    return MultiFernet([Fernet(k) for k in keys(value)])


def protect(path):
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")


def _sync_dir(directory):
    if os.name != "nt":
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _publish(path, data):
    path = Path(path)
    # Publish only an already-synchronized file. A concurrent writer cannot
    # observe a partial receipt, and an existing path can never be replaced.
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        stage = Path(staging)/"complete"
        with protect(stage) as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(stage, path)
        _sync_dir(path.parent)


def check(c):
    if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or c.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Backup failed database integrity checks.")


def _bounded(c):
    if c.execute("PRAGMA page_count").fetchone()[0] * c.execute("PRAGMA page_size").fetchone()[0] > LIMIT:
        raise ValueError("Protected backup exceeds the 128 MiB single-file limit.")


def backup(source, destination, key):
    source = Path(source).resolve(strict=True)
    with tempfile.TemporaryDirectory() as folder:
        snapshot = Path(folder)/"snapshot"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src, closing(sqlite3.connect(snapshot)) as dst:
            _bounded(src)
            src.backup(dst)
            _bounded(dst)
            check(dst)
        _publish(destination, keyring(key).encrypt(snapshot.read_bytes()))


def _read(path, limit=180*1024**2):
    path = Path(path)
    if path.stat().st_size > limit:
        raise ValueError("Recovery evidence exceeds configured size.")
    return path.read_bytes()


def _snapshot(source, key):
    plain = keyring(key).decrypt(_read(source))
    if len(plain) > LIMIT:
        raise ValueError("Snapshot exceeds the 128 MiB limit.")
    return plain


def rotate(source, destination, old_key, new_key):
    """Rewrap a portable backup at a new path. Old evidence remains immutable."""
    _publish(destination, keyring(new_key).encrypt(_snapshot(source, old_key)))


def _stage(path, image):
    _publish(path, image)
    with closing(sqlite3.connect(path)) as c:
        check(c)
        c.execute("PRAGMA journal_mode=DELETE")
        if c.execute("PRAGMA user_version").fetchone()[0] not in (3, 4, 5, 6):
            raise ValueError("Upgrade a separate historical simulation copy before using protected restore.")


def restore(source, destination, key, now=None):
    """A standalone backup always remains under agreement quarantine."""
    target = Path(destination).resolve()
    if target.exists() or any(Path(str(target)+ext).exists() for ext in ("-wal","-shm","-journal")):
        raise FileExistsError("Restore requires a new destination.")
    now = int(time.time()) if now is None else now
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder)/"restored"
        _stage(stage, _snapshot(source, key))
        with closing(sqlite3.connect(stage)) as c:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("UPDATE environment SET restored=?,cleared=NULL", (now,))
            c.execute("""INSERT OR IGNORE INTO restore_requests SELECT id FROM requests WHERE status IN ('voting','approved','unfunded')""")
            c.execute("DELETE FROM sessions")
            if c.execute("PRAGMA user_version").fetchone()[0] >= 5:
                c.execute("UPDATE reconstructions SET completed=? WHERE completed IS NULL", (now,))
                c.execute("DELETE FROM factor_fragments")
            c.execute("UPDATE actions SET state='stale' WHERE state='pending'")
            c.execute("""UPDATE intents SET state='uncertain',sent=COALESCE(sent,?),due=?
                         WHERE state IN ('queued','draft','uncertain','pending','settling','return_pending')""", (now,now))
            c.execute("UPDATE runs SET state='incomplete' WHERE state='scanning'")
            c.execute("INSERT OR REPLACE INTO pauses VALUES('account','Restored copy requires full provider reconciliation','restore',?)", (now,))
            c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('restore','restored; outgoing paused','account',?)", (now,))
            c.commit()
            check(c)
        os.link(stage, target)
        _sync_dir(target.parent)


def _state(c):
    return c.execute("SELECT lineage,seq,previous,at,field_probe FROM recovery_state").fetchone()


def _location():
    if not os.environ["COMMONSPRING_RECOVERY_DIR"]:
        raise ValueError("Recovery directory required.")
    root = Path(os.environ["COMMONSPRING_RECOVERY_DIR"]).resolve(strict=True)
    backup_keys = os.environ["COMMONSPRING_BACKUP_KEY"]
    field_keys = os.environ["COMMONSPRING_FIELD_KEY"]
    if not root.is_dir() or set(keys(backup_keys)) & set(keys(field_keys)):
        raise ValueError("Separate protected checkpoint storage and key sets required.")
    return root, keyring(backup_keys), keyring(field_keys)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _path(root, seq, suffix):
    return root/f"{seq:016d}.{suffix}"


def _receipt(root, cipher, lineage, seq, previous=None):
    stamp = _path(root, seq, "ack")
    signed = _read(stamp, 2048)
    receipt = json.loads(cipher.decrypt(signed))
    if (receipt["lineage"] != lineage or receipt["seq"] != seq
            or (previous is not None and receipt["previous"] != previous)
            or receipt["image"] != _sha(_read(_path(root, seq, "db")))):
        raise ValueError("Conflicting recovery evidence.")
    return _sha(signed)


def _probe(fields, probe, lineage):
    if probe and fields.decrypt(probe) != lineage.encode():
        raise ValueError("Field keys do not match recovered database.")


def _checkpoint(c, state, changed):
    root, cipher, fields = _location()
    lineage, seq, prior, _, probe = state
    previous = ""
    if seq:
        _probe(fields, probe, lineage)
        # The preceding writer can be between db commit and receipt publication.
        for _ in range(20):
            if _path(root, seq, "ack").exists():
                break
            time.sleep(.01)
        previous = _receipt(root, cipher, lineage, seq, prior)
    if c.execute("SELECT restored IS NOT NULL FROM environment").fetchone()[0] and not c.execute(
            "SELECT 1 FROM reconstructions WHERE completed IS NULL").fetchone():
        raise ValueError("Snapshot-only copies cannot extend recovery history.")
    if _path(root, seq+1, "db").exists() or _path(root, seq+1, "ack").exists():
        raise ValueError("Recovery history is ahead of this primary.")
    if not changed:
        c.commit()
        return
    seq += 1
    now = int(time.time())
    c.execute("UPDATE recovery_state SET seq=?,previous=?,at=?,field_probe=?",
              (seq, previous, now, probe or fields.encrypt(lineage.encode())))
    _bounded(c)
    # Serialize from this writer, not a second connection observing pre-commit state.
    image = cipher.encrypt(zlib.compress(c.serialize(), 1))
    _publish(_path(root, seq, "db"), image)
    ack = dict(lineage=lineage, seq=seq, image=_sha(image), previous=previous, at=now)
    token = cipher.encrypt(json.dumps(ack, sort_keys=True).encode())
    c.commit()
    _publish(_path(root, seq, "ack"), token)


def durable_commit(c, *, changed=True):
    """Fail closed on disabled protection or damaged/offline evidence storage."""
    if c.execute("PRAGMA user_version").fetchone()[0] not in (5, 6):
        c.commit()
        return
    state = _state(c)
    if not state[1] and not os.getenv("COMMONSPRING_RECOVERY_DIR"):
        c.commit()
        return
    try:
        _checkpoint(c, state, changed)
    except (ValueError, OSError, KeyError, InvalidToken, sqlite3.Error, zlib.error) as exc:
        raise DomainError("Recovery evidence unavailable. Stop writes and verify history before retrying.", 503) from exc


def witness(source):
    """Return the receipt fingerprint to be independently retained before loss."""
    path = Path(source).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as c:
        lineage, seq, previous, _, probe = _state(c)
    root, cipher, fields = _location()
    _probe(fields, probe, lineage)
    return _receipt(root, cipher, lineage, seq, previous)


def verified_tip(c):
    lineage, seq, previous, at, probe = _state(c)
    if seq:
        root, cipher, fields = _location()
        _probe(fields, probe, lineage)
        _receipt(root, cipher, lineage, seq, previous)
        if _path(root, seq+1, "db").exists():
            raise ValueError("Ahead or interrupted checkpoint.")
        return at
    return None


def verify_rebuilt(c, row):
    """Revalidate continuity through each sign-off, including later evidence."""
    lineage, seq, _, _, probe = _state(c)
    try:
        root, cipher, fields = _location()
        _probe(fields, probe, lineage)
        if seq < row["checkpoint"] or sum(1 for _ in root.iterdir()) != 2*seq:
            raise ValueError("Incomplete recovery history.")
        previous = ""
        for i in range(1, seq+1):
            previous = _receipt(root, cipher, lineage, i, previous)
            if i == row["checkpoint"] and previous != row["witness"]:
                raise ValueError("Independent recovery witness mismatch.")
    except (ValueError, KeyError, OSError, InvalidToken) as exc:
        raise DomainError("Verify the complete checkpoint history before resuming.", 409) from exc


def reconstruct(snapshot, destination, witness_hash, now=None):
    """Validate the externally witnessed history, then publish a paused copy.

    A separately retained receipt hash is mandatory to detect suffix truncation.
    This offline command cannot authorize resumption. The latest full checkpoint
    includes all receipts, approvals, votes, holds and submission markers.
    """
    root, cipher, fields = _location()
    target = Path(destination).resolve()
    now = int(time.time()) if now is None else now
    if target.exists() or any(Path(str(target)+ext).exists() for ext in ("-wal","-shm","-journal")):
        raise FileExistsError("Restore requires a new destination.")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        base = Path(folder)/"snapshot"
        _stage(base, _snapshot(snapshot, os.environ["COMMONSPRING_BACKUP_KEY"]))
        with closing(sqlite3.connect(base)) as c:
            lineage, seq, prior, _, probe = _state(c)
            _probe(fields, probe, lineage)
            environment = c.execute("SELECT mode,account FROM environment").fetchone()
        entries = sum(1 for _ in root.iterdir())
        tip = entries//2
        if not seq or tip < seq or entries != 2*tip:
            raise ValueError("Incomplete recovery history.")
        previous = ""
        for i in range(1, tip+1):
            if i == seq and previous != prior:
                raise ValueError("Snapshot does not descend from this history.")
            before = previous
            previous = _receipt(root, cipher, lineage, i, previous)
        if previous != witness_hash:
            raise ValueError("Latest evidence does not match the independent witness.")
        stage = Path(folder)/"reconstructed"
        stream = zlib.decompressobj()
        image = stream.decompress(cipher.decrypt(_read(_path(root, tip, "db"))), LIMIT+1)
        if len(image) > LIMIT or not stream.eof or stream.unused_data:
            raise ValueError("Invalid SQLite checkpoint.")
        _stage(stage, image)
        with closing(sqlite3.connect(stage)) as c:
            c.execute("PRAGMA foreign_keys=ON")
            current = _state(c)
            _probe(fields, current[4], lineage)
            if (current[:3] != (lineage, tip, before)
                    or c.execute("SELECT mode,account FROM environment").fetchone() != environment):
                raise ValueError("Checkpoint identity mismatch.")
            c.execute("UPDATE environment SET restored=?,cleared=NULL", (now,))
            c.execute("DELETE FROM sessions")
            c.execute("UPDATE runs SET state='incomplete' WHERE state='scanning'")
            c.execute("""UPDATE intents SET state='uncertain',due=? WHERE sent IS NOT NULL
                         AND state IN ('pending','uncertain','settling','return_pending')""", (now,))
            # Never overwrite an existing account freeze, including an emergency.
            c.execute("""INSERT OR IGNORE INTO pauses VALUES
                      ('account','Recovery requires two independent reviews','reconstruction',?)""", (now,))
            c.execute("UPDATE reconstructions SET completed=? WHERE completed IS NULL", (now,))
            c.execute("""INSERT INTO reconstructions(checkpoint,witness,started,previous_run)
                         SELECT ?,?,?,COALESCE(MAX(rowid),0) FROM runs""", (tip, previous, now))
            c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES('recovery','history reconstructed; outgoing paused','account',?)", (now,))
            c.commit()
            check(c)
        os.link(stage, target)
        _sync_dir(target.parent)
    return tip


def reconstructed(c):
    return bool(c.execute("SELECT 1 FROM reconstructions WHERE completed IS NULL").fetchone())


def lookup_allowed(c, intent):
    """Permit lookup of an existing reference during authenticated recovery."""
    return intent["sent"] is not None and reconstructed(c)
