"""Encrypted backup and restore. Keys come from separately managed environment variables."""
import argparse
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commonspring.recovery import backup,restore

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["backup","restore"])
    p.add_argument("source")
    p.add_argument("destination")
    a=p.parse_args()
    key=os.getenv("COMMONSPRING_BACKUP_KEY")
    if not key:
        p.error("Set COMMONSPRING_BACKUP_KEY separately from the database and field key.")
    (backup if a.operation=="backup" else restore)(a.source,a.destination,key)
    print("Protected "+a.operation+" complete.")
