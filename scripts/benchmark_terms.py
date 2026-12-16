"""Exercise the member-owned grant path in simulation and a disconnected provider fixture."""
import json
import os
from pathlib import Path
import platform
import resource
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, process_time
from unittest.mock import patch

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.benchmark import latency, seed, size
from tests.provider_fixture import World
from tests.support import PASSWORD_HASH
from tests.test_terms import activate
from commonspring import limits, money, recovery, support, terms
from commonspring.schemas import Vote


def compare(w):
    result = w.recon.run(full=True, pages=100)
    while result["state"] == "scanning":
        result = w.recon.run(full=True, pages=100)
    assert result["state"] == "matched", result


def confirm(w, key):
    if w.db.mode == "simulation":
        return
    w.cycle()
    w.remote.settle(key)
    w.pay.ingest(w.remote._token, w.remote.objects[key])
    w.cycle()


def cohort(w, members):
    # Introduce the third steward via a real appointment ballot before new admissions.
    w.ballot("appoint", target="eve")
    if members > 10:
        seed(w, members)
    else:
        with w.db.transaction(True) as c:
            c.executemany("INSERT INTO users VALUES (?,?,?,?,?)", [
                (f"u{i}", "Synthetic member", f"m{i}@example.test", PASSWORD_HASH, w.clock()) for i in range(5,10)])
    for j in range(5, 10):
        user = f"u{j}"
        w.s.join(user, w.s.create_invite("alice", w.cid)["token"], 3)
        w.members.append(user)
    start, end = w.clock()+60, w.clock()+30*terms.DAY
    if members == 10:
        with w.db.transaction(True) as c:
            limits.configure_pilot(c, w.cid, start, end)
    term = activate(w, circle=w.cid, starts=start, ends=end, grant_cap=200_000)
    w.clock.value = start
    return term, end


def measure(members, operations=120, checkpointed=False):
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
        # Never append benchmark images to an operator's recovery history.
        os.environ.pop("COMMONSPRING_RECOVERY_DIR", None)
        w = World(temp, mode="simulation" if members==10 else "fixture")
        history = Path(temp)/"independent-history-fixture"
        if checkpointed:
            history.mkdir()
            os.environ.update(COMMONSPRING_RECOVERY_DIR=str(history),
                              COMMONSPRING_BACKUP_KEY=Fernet.generate_key().decode(),
                              COMMONSPRING_FIELD_KEY=w.key.decode())
        term, end = cohort(w, members)
        before = size(w.db)
        for person in w.members:
            confirm(w, money.deposit(w.s, w.pay, person, term, 100_000, "benchmark-funds")["id"])
        confirm(w, money.deposit(w.s, w.pay, "bob", term, 20_000, "gift-wallet", top_up=True)["id"])
        assert money.view(w.s, w.pay, "bob", term)["shared_total"] == 1_000_000
        need = support.open_need(w.s, "dan", term, support.Application(category="Housing", period="2027-01",
            summary="Fictional housing need.", evidence="Synthetic lease statement.", target=200_000,
            grant_amount=200_000, minimum=200_000, deadline=w.clock()+14*terms.DAY))["id"]
        opening = perf_counter()
        support.step(w.s, "alice", need, "verify", support.Verification(result="verify", reason="Synthetic lease checked."))
        opening_ms = (perf_counter()-opening)*1000
        for actor in ("alice","bob","cara","u5","u6"):
            support.step(w.s, actor, need, "vote", Vote(choice="no" if actor == "u6" else "yes"))
        support.step(w.s, "eve", need, "opt-out")
        tags = ("pledge", "money", "agreement", "support", "opt_out_retry", "dashboard")

        def operation(number):
            name = tags[number%len(tags)]
            start = perf_counter()
            if name == "pledge":
                money.pledge(w.s, "bob", need, 20_000, f"command-{number}")
            elif name == "money":
                money.view(w.s, w.pay, "bob", term)
            elif name == "agreement":
                terms.page(w.s, "dan", term=term)
            elif name == "support":
                support.page(w.s, "bob", term)
            elif name == "opt_out_retry":
                support.step(w.s, "eve", need, "opt-out")
            else:
                w.s.circle_detail("alice", w.cid)
            return name, (perf_counter()-start)*1000

        start, cpu = perf_counter(), process_time()
        with ThreadPoolExecutor(8) as pool:
            samples = list(pool.map(operation, range(operations)))
        elapsed, cpu = perf_counter()-start, process_time()-cpu
        assert money.view(w.s, w.pay, "bob", term)["available"] == 0
        w.clock.advance(9*terms.DAY)
        result = support.page(w.s, "dan", term)["items"][0]
        assert result["decision"] == "approved" and result["did_not_vote"] == 4
        if w.db.mode=="fixture":
            compare(w)
            dest = w.pay.destination("dan", w.cid, "1234567890", "Synthetic member")
            w.pay.review_destination("alice", w.cid, dest["id"])
        payment = perf_counter()
        order = money.finalize(w.s, w.pay, "dan", need)
        assert order["amount"] == 200_000
        for who in ("alice","cara"):
            money.sign(w.s,w.pay,who,order["id"],order["digest"])
        if w.db.mode=="fixture":
            confirm(w, order["intent"])
        payment_ms = (perf_counter()-payment)*1000
        if w.db.mode=="fixture":
            compare(w)
        with w.db.transaction() as c:
            assert c.execute("SELECT COUNT(*) FROM allowances WHERE state='spent'").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM payment_orders WHERE state='paid'").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM allocations WHERE kind='gift' AND state='paid'").fetchone()[0] == 1
        assert w.funds()["balance"] == 0
        if w.db.mode=="fixture":
            assert w.remote.sends == 12 and w.remote.source_attempts == 10
        assert money.view(w.s,w.pay,"bob",term)["shared_available"] == 820_000
        w.clock.value = end
        closure = perf_counter()
        with w.db.transaction(True) as c:
            support.tick(c,w.clock())
        closure_ms = (perf_counter()-closure)*1000
        for member in w.members:
            view = money.view(w.s,w.pay,member,term)
            assert view["available"] == view["released"] == (100_000 if member=="eve" else 80_000)
            assert view["committed"] == 0
        if checkpointed:
            assert recovery.witness(w.db.path)
        return dict(members=members, active_members=10, preset="pilot" if members==10 else "standard",
                    operations=operations, workers=8, elapsed_s=round(elapsed,4), cpu_s=round(cpu,4),
                    ops_per_s=round(operations/elapsed,2), db_growth_bytes=size(w.db)-before, db_bytes=size(w.db),
                    checkpointed=checkpointed, checkpoints=len(list(history.glob("*.ack"))),
                    recovery_bytes=sum(p.stat().st_size for p in history.glob("*")),
                    opening_ms=round(opening_ms,3), payment_ms=round(payment_ms,3), closure_ms=round(closure_ms,3),
                    peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/
                                   (1024**2 if sys.platform=="darwin" else 1024),2),
                    latency={name:latency([t for tag,t in samples if tag==name]) for name in tags},
                    checked="4 yes, 1 no, 4 missing, one opt-out, nine assessments + gift, one paid order and exact releases")


if __name__ == "__main__":
    print(json.dumps(dict(platform=platform.platform(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
        scenarios=[measure(10),measure(10,checkpointed=True),*(measure(n) for n in (100,1000,10000))]),indent=2))
