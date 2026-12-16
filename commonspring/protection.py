"""Authenticator enrollment, challenge throttling and narrow session proofs."""
import base64
import hashlib
import hmac
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from .domain import DomainError, uid
from .db import write_checks
from .recovery import keyring
from .security import hash_token, hash_password, verify_password


class Protection:
    def __init__(self, service, key=None):
        self.s = service
        self.external = key or os.environ.get("COMMONSPRING_FIELD_KEY")

    def cipher(self):
        key = self.external
        if not key:
            if self.s.db.mode != "simulation":
                raise RuntimeError("Set COMMONSPRING_FIELD_KEY using a separately protected Fernet key.")
            path = Path(self.s.db.path + ".field-key")
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                key = path.read_bytes()
            else:
                key = Fernet.generate_key()
                with os.fdopen(fd, "wb") as stream:
                    stream.write(key)
        return keyring(key)

    def encrypt(self, value):
        return self.cipher().encrypt(value.encode())

    def decrypt(self, value):
        return self.cipher().decrypt(value).decode()

    def private_text(self, value):
        # Pre-upgrade history remains in its original SQLite TEXT storage.
        return self.decrypt(value) if isinstance(value, bytes) else value

    def guard(self, user, token):
        """Keep a revoked session from authorizing a change after a lock wait."""
        guards = write_checks.get()
        if guards is not None:
            def check(c):
                if not c.execute("SELECT 1 FROM sessions WHERE user_id=? AND token_hash=? AND expires_at>?",
                                 (user, hash_token(token), self.s.now())).fetchone():
                    raise DomainError("Session ended. Please sign in again.", 401)
            guards.append(check)

    def password(self, user, password):
        with self.s.db.transaction() as c:
            row = c.execute("SELECT email FROM users WHERE id=?", (user,)).fetchone()
        self.s.login(row[0], password)

    def enabled(self, user):
        with self.s.db.transaction() as c:
            return bool(c.execute("SELECT 1 FROM factors WHERE user_id=? AND active=1", (user,)).fetchone())

    def start(self, user, password):
        self.password(user,password)
        secret = base64.b32encode(secrets.token_bytes(20)).decode()
        with self.s.db.transaction(True) as c:
            if c.execute("SELECT 1 FROM factors WHERE user_id=? AND active=1", (user,)).fetchone():
                raise DomainError("Verify and replace the existing authenticator first.",409)
            c.execute("""INSERT INTO factors(user_id,secret,enrolled) VALUES(?,?,?) ON CONFLICT(user_id)
                         DO UPDATE SET secret=excluded.secret,enrolled=excluded.enrolled,last_step=-1""",
                      (user,self.encrypt(secret),self.s.now()))
        return {"secret":secret,"digits":6,"seconds":30}

    @staticmethod
    def code(secret, step):
        generator = TOTP(base64.b32decode(secret),6,hashes.SHA1(),30)
        return generator.generate(step*30).decode()

    def verify(self, user, code, *, enroll=False, recovery=False, reset=False, token=None, bind=False):
        result = None
        with self.s.db.transaction(True) as c:
            now = self.s.now()
            limit = c.execute("SELECT * FROM factor_attempts WHERE user_id=?", (user,)).fetchone()
            if limit and limit["since"]>now-900 and limit["failures"]>=6:
                raise DomainError("Too many authenticator attempts. Wait 15 minutes.",429)
            row = c.execute("SELECT * FROM factors WHERE user_id=?", (user,)).fetchone()
            if not recovery and self._reported_lost(c,user):
                raise DomainError("Use independent recovery. The previous authenticator is disabled.",401)
            step = None
            valid = False
            if row and bool(row["active"]) != enroll and (not enroll or row["enrolled"]>=now-600):
                if recovery:
                    valid = bool(c.execute("DELETE FROM recovery_codes WHERE user_id=? AND digest=?",
                                           (user,hash_token(code))).rowcount)
                    if not valid and len(code) == 64:
                        valid = bool(c.execute("""DELETE FROM factor_fragments
                            WHERE target=? AND first_hash=? AND second_hash=? AND expires>?""",
                            (user,hash_token(code[:32]),hash_token(code[32:]),now)).rowcount)
                elif code.isascii() and code.isdigit() and len(code)==6:
                    secret = self.decrypt(row["secret"])
                    step = next((k for k in (now//30,now//30-1,now//30+1) if k>row["last_step"]
                                 and hmac.compare_digest(self.code(secret,k),code)),None)
                    valid = step is not None
            if valid:
                c.execute("DELETE FROM factor_attempts WHERE user_id=?", (user,))
                if recovery or reset:
                    self.invalidate(c,user)
                    c.execute("DELETE FROM factors WHERE user_id=?", (user,))
                    c.execute("DELETE FROM recovery_codes WHERE user_id=?", (user,))
                    if self._reported_lost(c,user):
                        c.execute("DELETE FROM factor_quarantine WHERE target=?", (user,))
                    result = {"recovered":True}
                else:
                    c.execute("UPDATE factors SET last_step=?,active=1 WHERE user_id=?", (step,user))
                    result = {"verified":True}
                    if bind:
                        result["factor"] = hashlib.sha256(row["secret"]).digest()
                    if enroll:
                        self.invalidate(c,user,token)
                        codes = [secrets.token_hex(16) for _ in range(8)]
                        c.executemany("INSERT INTO recovery_codes VALUES(?,?)", [(user,hash_token(v)) for v in codes])
                        result["recovery_codes"] = codes
                    if token:
                        c.execute("UPDATE session_proof SET stepped=? WHERE token_hash=?", (now,hash_token(token)))
            else:
                c.execute("""INSERT INTO factor_attempts VALUES(?,?,1) ON CONFLICT(user_id) DO UPDATE SET
                    failures=CASE WHEN since<=? THEN 1 ELSE failures+1 END,
                    since=CASE WHEN since<=? THEN excluded.since ELSE since END""",(user,now,now-900,now-900))
        if result is None:
            raise DomainError("The authenticator or recovery code is invalid, expired, or already used.",401)
        return result

    def change_password(self,user,password,new_password,code):
        self.password(user,password)
        if password==new_password:
            raise DomainError("Choose a different password.")
        factor = self.verify(user,code,bind=True)["factor"] if self.enabled(user) else None
        replacement=hash_password(new_password)
        with self.s.db.transaction(True) as c:
            current=c.execute("SELECT password_hash FROM users WHERE id=?",(user,)).fetchone()[0]
            self.check_factor(c, user, factor)
            if not verify_password(password,current):
                raise DomainError("Credentials changed. Sign in again.",401)
            c.execute("UPDATE users SET password_hash=? WHERE id=?",(replacement,user))
            self.invalidate(c,user)
        return {"changed":True}

    @staticmethod
    def _reported_lost(c, user):
        return c.execute("PRAGMA user_version").fetchone()[0] >= 5 and bool(c.execute(
            "SELECT 1 FROM factor_quarantine WHERE target=?", (user,)).fetchone())

    @staticmethod
    def check_factor(c, user, expected):
        row = c.execute("SELECT secret FROM factors WHERE user_id=? AND active=1", (user,)).fetchone()
        if Protection._reported_lost(c,user) or (hashlib.sha256(row[0]).digest() if row else None) != expected:
            raise DomainError("Account protection changed. Sign in again.", 401)

    def invalidate(self,c,user,keep=None):
        c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash!=?",(user,hash_token(keep) if keep else ""))
        c.execute("""UPDATE intents SET state='stale' WHERE sent IS NULL AND id IN
                     (SELECT intent FROM approvals WHERE signer=?) AND state IN ('draft','queued')""",(user,))
        c.execute("""UPDATE actions SET state='stale' WHERE state='pending' AND id IN
                     (SELECT action_id FROM signatures WHERE signer=?)""",(user,))
        c.execute("DELETE FROM fee_approvals WHERE signer=?",(user,))
        c.execute("DELETE FROM correction_signatures WHERE signer=?",(user,))
        c.execute("UPDATE destinations SET reviewer=NULL WHERE reviewer=?",(user,))
        c.execute("INSERT INTO ops_log(actor,action,scope,at) VALUES(?,'credentials changed','account',?)",(user,self.s.now()))

    def require(self, user, token):
        def verify_session(c):
            proof = c.execute("""SELECT p.stepped FROM session_proof p JOIN sessions s USING(token_hash)
                JOIN factors f ON f.user_id=s.user_id AND f.active=1 WHERE s.user_id=? AND s.token_hash=?
                AND s.expires_at>?""",(user,hash_token(token),self.s.now())).fetchone()
            if not proof or proof[0] is None or proof[0]<self.s.now()-300:
                raise DomainError("Open Account security and verify your authenticator for this action (5 minutes).",403)

        with self.s.db.transaction() as c:
            verify_session(c)
        # Re-read the same session proof after any wait for the writer lock.
        guards = write_checks.get()
        if guards is not None:
            guards.append(verify_session)

    def sessions(self,user,token):
        with self.s.db.transaction(True) as c:
            for row in c.execute("SELECT token_hash,expires_at FROM sessions WHERE user_id=? AND expires_at>?",(user,self.s.now())):
                c.execute("INSERT OR IGNORE INTO session_proof VALUES(?,?,?,NULL)",(row[0],uid(),row[1]-43200))
            return [dict(r) for r in c.execute("""SELECT public_id AS id,issued,expires_at,token_hash=? AS current
                FROM session_proof JOIN sessions USING(token_hash) WHERE user_id=? AND expires_at>?
                ORDER BY issued DESC LIMIT 50""",(hash_token(token),user,self.s.now()))]

    def revoke(self,user,session):
        with self.s.db.transaction(True) as c:
            count=c.execute("""DELETE FROM sessions WHERE user_id=? AND token_hash IN
                (SELECT token_hash FROM session_proof WHERE public_id=?)""",(user,session)).rowcount
            if not count:
                raise DomainError("Session not found.",404)
        return {"revoked":True}
