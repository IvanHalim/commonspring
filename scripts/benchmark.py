"""Bounded single-host mixed workload; the only provider is a disconnected fixture."""
import argparse
import json
import os
import platform
import resource
import sqlite3
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commonspring.domain import DomainError
from commonspring.provider import digest,iso
from commonspring.recovery import backup,restore
from cryptography.fernet import Fernet
from tests.provider_fixture import World
from tests.support import PASSWORD_HASH


def latency(values):
    ordered=sorted(values)
    return {k:round(ordered[min(len(ordered)-1,int((len(ordered)-1)*p))],3) for k,p in (("p50_ms",.5),("p95_ms",.95))}


def seed(w,n):
    now=w.clock()
    with w.db.transaction(True) as c:
        for j in range(5,n):
            c.execute("INSERT INTO users VALUES(?,?,?,?,?)",(f"u{j}","Synthetic member",f"m{j}@example.test",PASSWORD_HASH,now-90*86400))
        group=0
        for j in range(n):
            if j%25==0:
                cid="history-"+str(group)
                group+=1
                c.execute("INSERT INTO circles VALUES(?,?,?,?,?,?,?,?,?,?,?)",(cid,"Synthetic group","Private benchmark circle",50000,0,5000000,50,75,48,50,now-90*86400))
                c.execute("INSERT INTO governance VALUES(?,1)",(cid,))
                from commonspring.agreements import snapshot
                snapshot(c,c.execute("SELECT * FROM circles WHERE id=?",(cid,)).fetchone(),2)
            member=w.members[j] if j<5 else f"u{j}"
            c.execute("INSERT INTO memberships VALUES(?,?,?,?,?,?)",(cid,member,"member" if j%25 else "steward",1,now-90*86400,now-90*86400))
            for m in range(3):
                stamp=now-(1+30*m)*86400+j%600
                key=f"cs-history-{j}-{m}"
                amount=(1,50000,1000000)[j%3]
                ext="txn-"+key
                c.execute("""INSERT INTO intents(id,kind,circle_id,owner,amount,client_key,policy,fee_cap,digest,state,remote_id,paid_at,created,sent,due)
                    VALUES(?,'collection',?,?,?,'history-'||?,0,0,?,'confirmed',?,?,?,?,?)""",(key,cid,member,amount,key,digest(key),"fx-"+key,stamp,stamp,stamp,now))
                e=dict(id=ext,kind="collection",gross=amount,fee=0,occurred=stamp,settled=True)
                c.execute("INSERT INTO movements VALUES(?,?,'collection',?,0,?,?,NULL,?)",(ext,key,amount,stamp,stamp,digest(e)))
                c.execute("INSERT INTO source_contributions VALUES(?,?,?,strftime('%Y-%m',?,'unixepoch'),?,?,?)",(key,cid,member,stamp,amount,amount,"fixture"))
                w.remote.rows[ext]=dict(id=ext,type="PAYMENT",reference_id=key,product_id="fx-"+key,currency="IDR",business_id=w.remote.account,amount=amount,
                    cashflow="MONEY_IN",fee={"xendit_fee":0,"value_added_tax":0},status="SUCCESS",settlement_status="SETTLED",created=iso(stamp),updated=iso(stamp))


def size(db):
    return sum(p.stat().st_size for p in Path(db.path).parent.glob(Path(db.path).name+"*"))


def scenario(n,operations):
    with tempfile.TemporaryDirectory() as temp:
        start=time.monotonic()
        w=World(temp)
        empty=size(w.db)
        seed(w,n)
        before=size(w.db)
        w.collect(100000)
        # Keep a provider snapshot at the prior checkpoint so the measured incremental run
        # has a real preceding comparison. Include a multi-page historical scan in setup.
        first=w.recon.run(full=True,pages=100)
        while first["state"]=="scanning":
            first=w.recon.run(full=True,pages=100)
        assert first["state"]=="matched",first
        req,i=w.payout(3000)
        queries={}
        with w.db.transaction() as c:
            for tag,index in (("scan","NOT INDEXED"),("indexed","INDEXED BY source_member_month")):
                samples=[]
                for _ in range(30):
                    t=time.perf_counter()
                    c.execute("SELECT SUM(remaining) FROM source_contributions "+index+" WHERE member=? AND period=?",("bob","2027-01")).fetchone()
                    samples.append((time.perf_counter()-t)*1000)
                queries[tag]=latency(samples)
        t=time.monotonic()
        cpu=time.process_time()
        start_calls=w.remote.calls
        def operation(k):
            tag=('dashboard','credit','payment request','duplicate callback','approved payout worker','write lock probe')[k%6]
            timer=time.perf_counter()
            busy=False
            if tag=='dashboard':
                w.s.circle_detail('alice',w.cid if k%12 else 'history-0')
            elif tag=='credit':
                w.s.participation(w.members[k%5])
            elif tag=='payment request':
                w.pay.collection('bob',w.cid,7,'load-'+str(k))
            elif tag=='duplicate callback':
                ref=next(key for key in w.remote.objects if key!=i['id'])
                w.pay.ingest(w.remote._token,w.remote.objects[ref])
            elif tag=='approved payout worker':
                w.pay.work()
            else:
                with w.db.transaction() as c:
                    c.execute('PRAGMA busy_timeout=0')
                    try:
                        c.execute("UPDATE settings SET value=value WHERE key='bench'")
                    except sqlite3.OperationalError as exc:
                        if 'locked' not in str(exc):
                            raise
                        busy=True
            return tag,(time.perf_counter()-timer)*1000,busy
        timings={}
        errors=busy=0
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures=[pool.submit(operation,k) for k in range(operations)]
            for f in futures:
                try:
                    tag,ms,contended=f.result()
                    timings.setdefault(tag,[]).append(ms)
                    busy+=int(contended)
                except Exception:
                    errors+=1
        mixed=time.monotonic()-t
        w.cycle(operations+20)
        w.remote.settle(i["id"],10)
        w.pay.ingest(w.remote._token,w.remote.objects[i["id"]])
        w.cycle(operations+20)
        rt=time.perf_counter()
        run=w.recon.run(pages=100)
        while run["state"]=="scanning":
            run=w.recon.run(pages=100)
        recon_seconds=time.perf_counter()-rt
        with w.db.transaction() as c:
            payouts=c.execute("SELECT COUNT(*) FROM movements WHERE kind='payout' AND intent=?",(i["id"],)).fetchone()[0]
            backlog=c.execute("SELECT COUNT(*) FROM intents WHERE state NOT IN ('confirmed','failed')").fetchone()[0]
            assert payouts==1 and w.funds()["balance"]==96990 and w.funds()["committed"]==0 and run["state"]=="matched"
            assert c.execute("SELECT count(*) FROM inbox WHERE state='queued'").fetchone()[0]==0
        try:
            w.s.circle_detail("bob","history-"+str(n//25-1))
            raise AssertionError("Cross-circle read allowed")
        except DomainError:
            pass
        key=Fernet.generate_key()
        t_restore=time.monotonic()
        backup(w.db.path,Path(temp)/"sealed",key)
        backup_seconds=time.monotonic()-t_restore
        t_restore=time.monotonic()
        restore(Path(temp)/"sealed",Path(temp)/"restored",key,w.clock())
        restored_seconds=time.monotonic()-t_restore
        with sqlite3.connect(Path(temp)/"restored") as restored:
            assert restored.execute("SELECT COUNT(*) FROM movements WHERE kind='payout'").fetchone()[0]==1
            assert restored.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]>0
            assert restored.execute("SELECT COUNT(*) FROM memberships WHERE active AND role='steward'").fetchone()[0]>=2
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return dict(members=n,circles=n//25+1,history_rows=3*n,setup_and_run_s=round(time.monotonic()-start,3),mixed_s=round(mixed,3),
             operations=operations,workers=8,latency={k:latency(v) for k,v in timings.items()},mixed_ops_per_s=round(operations/mixed,2),errors=errors,
             immediate_lock_conflicts=busy,lock_probes=operations//6,cpu_s_since_mix=round(time.process_time()-cpu,3),process_peak_mib=round(rss/(1024**2 if sys.platform=="darwin" else 1024),2),
             seed_growth_bytes=before-empty,end_db_bytes=size(w.db),provider_calls_since_mix=w.remote.calls-start_calls,unsettled_collections=backlog,payouts=payouts,
             reconciliation_s=round(recon_seconds,3),statement_pages=run["pages"],historical_pages=first["pages"],query_comparison=queries,
             backup_s=round(backup_seconds,3),restore_s=round(restored_seconds,3),invariants="cash, reservation, single payout, inbox, cross-circle access and restored history checked")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--members",nargs="+",type=int,default=[100,1000,10000])
    p.add_argument("--operations",type=int,default=120)
    a=p.parse_args()
    if any(n<50 or n>10000 or n%25 for n in a.members) or not 12<=a.operations<=1200:
        p.error("Use 50–10000 members in groups of 25 and 12–1200 operations.")
    print(json.dumps(dict(platform=platform.platform(),machine=platform.machine(),cpu_count=os.cpu_count(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
        scenarios=[scenario(n,a.operations) for n in a.members]),indent=2))
