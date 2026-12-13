"""Run bounded bookkeeping and provider work against the explicitly selected database."""
import argparse
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commonspring.app import create_app
from commonspring.worker import tick

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database",required=True)
    p.add_argument("--mode",choices=("simulation","xendit-test"),default="simulation")
    p.add_argument("--once",action="store_true")
    p.add_argument("--reconcile",action="store_true",help="Run a full account window, resuming persisted pagination.")
    a=p.parse_args()
    st=create_app(a.database,mode=a.mode).state
    if a.reconcile:
        print({k:v for k,v in st.recon.run(full=True).items() if k in ("id","state","pages","seen","complete")})
    else:
        while True:
            tick(st.service,st.payments,st.recon)
            if a.once:
                break
            time.sleep(5)
