"""Rebuild the synthetic comparison retained in docs."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commonspring.simulation import compare_terms

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=42)
    print(json.dumps(compare_terms(cli.parse_args().seed), indent=2))
