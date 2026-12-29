"""Fixture-only source holds bound to each signed parent, with read-back recovery.

A child timeout never authorizes another debit. The authoritative test account
must confirm every child, or release every accepted hold before cancellation.
"""
from .domain import DomainError
from .provider import digest, reference


def prepare(c, transfer, rows, parent):
    for r in rows:
        key = digest([transfer, r["id"]])
        proof = digest([parent, r["id"], r["term"], r["owner"], r["kind"], r["amount"]])
        c.execute("INSERT INTO source_claims VALUES(?,?,?,?,'prepared',NULL)",
                  (key, transfer, r["id"], proof))


def _event(c, key, state, proof, now):
    c.execute("UPDATE source_claims SET state=?,proof=? WHERE id=?", (state, proof, key))
    c.execute("INSERT INTO claim_events(claim,state,proof,at) VALUES(?,?,?,?)", (key, state, proof, now))


def _check(proof, expected):
    if (not isinstance(proof, dict) or proof.get("state") not in {"secured","failed","released","captured"}
            or any(proof.get(k) != v for k,v in expected.items())):
        raise DomainError("The source proof requires reconciliation.", 409)
    return proof["state"]


def _sources(c, transfer):
    return c.execute("""SELECT b.*,a.amount,a.owner,a.kind,a.term FROM source_claims b JOIN allocations a
        ON a.id=b.allocation WHERE b.transfer=? ORDER BY a.owner,a.kind""", (transfer,)).fetchall()


def _identity(i, row):
    return dict(id=row["id"], parent=reference(i), binding=row["binding"], amount=row["amount"],
                owner=row["owner"], kind=row["kind"], term=row["term"])


def _abort(pay, i, transfer):
    """Accept only conclusively failed or released holds, never a missing acknowledgement."""
    from . import money
    with pay.s.db.transaction(True) as c:
        if c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (transfer,)).fetchone():
            raise DomainError("A payout may have left the account.", 409)
        c.execute("INSERT OR IGNORE INTO batch_cancellations VALUES(?,?)", (transfer,pay.s.now()))
        rows = _sources(c, transfer)
    for row in rows:
        if row["state"] in ("failed", "released", "prepared"):
            continue
        expected = _identity(i, row)
        current = pay.p.lookup_source(row["id"])
        if not current:
            return False
        if _check(current, expected) == "secured":
            pay.p.release_source(expected)
            current = pay.p.lookup_source(row["id"])
        if _check(current, expected) not in ("failed", "released"):
            raise DomainError("The source hold has not cleared.", 409)
        with pay.s.db.transaction(True) as c:
            _event(c, row["id"], current["state"], digest(current), pay.s.now())
    with pay.s.db.transaction(True) as c:
        if c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (transfer,)).fetchone():
            raise DomainError("A payout may have left the account.", 409)
        c.execute("UPDATE intents SET state='failed' WHERE id=?", (i["id"],))
        money.provider_state(c, money.binding(c,i["id"]), "failed", pay.s.now())
    return False


def secure(pay, i, transfer):
    """Return true only to the worker holding the first parent send claim."""
    from . import money
    with pay.s.db.transaction() as c:
        rows = _sources(c, transfer)
        compensating = c.execute("SELECT 1 FROM batch_cancellations WHERE transfer=?", (transfer,)).fetchone()
        try:
            money._validate(pay.s, pay, c, money._order(c, transfer), pay.s.now(), dispatch=True, secured=True)
        except DomainError:
            compensating = True
    if compensating:
        return _abort(pay, i, transfer)
    if not rows or sum(r["amount"] for r in rows) != i["amount"]:
        raise DomainError("Missing source manifest.", 409)
    for row in rows:
        if row["state"] in ("failed", "released"):
            return _abort(pay, i, transfer)
        expected = _identity(i, row)
        with pay.s.db.transaction(True) as c:
            if c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (transfer,)).fetchone():
                return False
            if c.execute("SELECT 1 FROM batch_cancellations WHERE transfer=?", (transfer,)).fetchone():
                return False
            live = c.execute("SELECT state FROM source_claims WHERE id=?", (row["id"],)).fetchone()[0]
            if live == "prepared":
                _event(c, row["id"], "unknown", None, pay.s.now())
        if live == "prepared":
            pay.p.secure_source(expected)
        result = pay.p.lookup_source(row["id"])
        if result is None:
            return False
        status = _check(result, expected)
        if status not in ("secured", "failed") or live == "secured" and status != "secured":
            raise DomainError("Source evidence changed.", 409)
        with pay.s.db.transaction(True) as c:
            if c.execute("""SELECT 1 FROM batch_dispatch WHERE transfer=?
                    UNION ALL SELECT 1 FROM batch_cancellations WHERE transfer=?""", (transfer,transfer)).fetchone():
                return False
            if live != status:
                _event(c, row["id"], status, digest(result), pay.s.now())
        if status == "failed":
            return _abort(pay, i, transfer)
    with pay.s.db.transaction(True) as c:
        if c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (transfer,)).fetchone():
            return False
        if c.execute("SELECT 1 FROM batch_cancellations WHERE transfer=?", (transfer,)).fetchone():
            return False
        order = money._order(c, transfer)
        if money._term(c, order["term"])["policy_version"] == 6:
            from . import support
            support.tick(c, pay.s.now())
        try:
            money._validate(pay.s, pay, c, order, pay.s.now(), dispatch=True, secured=True)
            if not pay._open(c, i["circle_id"]):
                return False
        except DomainError:
            pass  # cancel only after this writer transaction closes
        else:
            c.execute("INSERT INTO batch_dispatch VALUES(?,?)", (transfer, pay.s.now()))
            return True
    return _abort(pay, i, transfer)


def verify(pay, c, i, transfer, expected):
    """Require read-back evidence against each original allocation at terminal posting."""
    rows = _sources(c, transfer)
    if not rows or sum(r["amount"] for r in rows) != i["amount"]:
        raise DomainError("Incomplete source evidence.", 409)
    for row in rows:
        proof = pay.p.lookup_source(row["id"])  # disconnected adapter only
        if _check(proof, _identity(i, row)) != expected:
            raise DomainError("A source outcome requires investigation.", 409)
        _event(c, row["id"], expected, digest(proof), pay.s.now())


def verify_interrupted(pay, c, i, transfer):
    """Read-only at the custodian during independently reviewed reconstruction.

    Every attempted hold must have positive external evidence. Previously unseen
    children require a durable prepared (never attempted) marker. This is safe
    only before a parent dispatch marker exists. Never post or release remotely.
    """
    if not pay.supports_member_accounts() or i["sent"] is None or i["kind"] != "payout":
        return False
    if (c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (transfer,)).fetchone()
            or pay.p.lookup(i) is not None):
        return False
    rows = _sources(c, transfer)
    if not rows or sum(r["amount"] for r in rows) != i["amount"]:
        raise DomainError("Incomplete source manifest in reconstruction.", 409)
    for row in rows:
        result = pay.p.lookup_source(row["id"])
        if row["state"] == "prepared":
            if result is not None:
                raise DomainError("An unclaimed source has external evidence.", 409)
            continue
        if result is None:
            return False
        status = _check(result, _identity(i,row))
        released = status == "released" and c.execute(
            "SELECT 1 FROM batch_cancellations WHERE transfer=?", (transfer,)).fetchone()
        if status not in ("secured", "failed", "released") or (
                row["state"] not in ("unknown",status) and not (released and row["state"] == "secured")):
            raise DomainError("Reconstructed source evidence conflicts with the checkpoint.", 409)
        if row["state"] != status:
            _event(c, row["id"], status, digest(result), pay.s.now())
    return True
