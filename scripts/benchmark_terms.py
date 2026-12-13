"""Small two-sided funding workload. No network calls or user databases."""
import json
from pathlib import Path
import platform
import resource
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, process_time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.benchmark import latency, seed, size
from tests.provider_fixture import World
from tests.test_terms import activate
from commonspring import terms, support, money
from commonspring.schemas import Vote


def measure(members, operations=120):
    with tempfile.TemporaryDirectory() as temp:
        w = World(temp)
        seed(w, members)
        before = size(w.db)
        activate(w, circle=w.cid)
        w.clock.value = terms.anniversary(w.clock())
        term = activate(w, circle=w.cid, arrangement="hybrid", personal_pct=80, veto=True, commits=["bob", "eve"])
        for person in ("dan", "bob"):
            key = money.deposit(w.s,w.pay,person,term,100_000,"benchmark-funds")["id"]
            w.cycle()
            w.remote.settle(key)
            w.pay.ingest(w.remote._token,w.remote.objects[key])
            w.cycle()
        run = w.recon.run(full=True, pages=100)
        while run["state"] == "scanning":
            run = w.recon.run(full=True, pages=100)
        assert run["state"] == "matched"
        need = support.open_need(w.s, "dan", term, support.Application(category="Housing", period="2028-01",
            summary="Fictional housing need.", evidence="Synthetic lease statement.", target=50_000,
            own=10_000, grant_amount=20_000, minimum=20_000, deadline=w.clock()+7*86400))["id"]
        support.step(w.s, "alice", need, "verify", support.Verification(result="verify", reason="Synthetic lease checked."))
        for actor in w.members:
            if actor != "dan":
                support.step(w.s, actor, need, "vote", Vote(choice="no" if actor == "eve" else "yes"))
        support.step(w.s, "alice", need, "close")
        tags = ("pledge", "money", "agreement", "support", "veto_retry", "dashboard")
        def operation(number):
            name = tags[number%len(tags)]
            start = perf_counter()
            if name == "pledge":
                money.pledge(w.s, "bob", need, 10_000, f"command-{number}")
            elif name == "money":
                money.view(w.s, w.pay, "bob", term)
            elif name == "agreement":
                terms.page(w.s, "dan", term=term)
            elif name == "support":
                support.page(w.s, "bob", term)
            elif name == "veto_retry":
                support.step(w.s, "eve", need, "veto", support.Reason(reason="Synthetic blocker exercise."))
            else:
                w.s.circle_detail("alice", w.cid)
            return name, (perf_counter()-start)*1000

        start, cpu = perf_counter(), process_time()
        with ThreadPoolExecutor(8) as pool:
            samples = list(pool.map(operation, range(operations)))
        elapsed, cpu = perf_counter()-start, process_time()-cpu
        assert money.view(w.s, w.pay, "bob", term)["available"] == 70_000
        dest = w.pay.destination("dan", w.cid, "1234567890", "Synthetic member")
        w.pay.review_destination("alice", w.cid, dest["id"])
        order = money.finalize(w.s, w.pay, "dan", need)
        assert order["amount"] == 20_000
        for who in ("alice","cara"):
            money.sign(w.s,w.pay,who,order["id"],order["digest"])
        w.cycle()
        w.remote.settle(order["intent"])
        w.pay.ingest(w.remote._token,w.remote.objects[order["intent"]])
        w.cycle()
        with w.db.transaction() as c:
            assert c.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM payment_orders WHERE state='paid'").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM ownership_entries WHERE kind='gift'").fetchone()[0] == 1
        assert w.funds()["balance"] == 0 and w.remote.sends == 3
        assert money.view(w.s,w.pay,"bob",term)["shared_available"] == 40_000
        return dict(members=members, operations=operations, workers=8, elapsed_s=round(elapsed,4), cpu_s=round(cpu,4),
                    ops_per_s=round(operations/elapsed,2), db_growth_bytes=size(w.db)-before,
                    peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/
                                   (1024**2 if sys.platform=="darwin" else 1024),2),
                    latency={name:latency([t for tag,t in samples if tag==name]) for name in tags},
                    checked="one exercise, two receipts, one payout, one gift, correct shared and personal balances")


if __name__ == "__main__":
    print(json.dumps(dict(platform=platform.platform(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
        scenarios=[measure(n) for n in (100,1000,10000)]),indent=2))
