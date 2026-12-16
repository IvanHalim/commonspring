"""Protected snapshots, offline key rotation and witnessed reconstruction."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring import recovery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "restore", "rotate", "witness", "reconstruct"])
    parser.add_argument("source")
    parser.add_argument("destination", nargs="?")
    parser.add_argument("--witness", help="independently retained latest receipt fingerprint")
    args = parser.parse_args()
    key = os.getenv("COMMONSPRING_BACKUP_KEY")
    if not key:
        parser.error("Set COMMONSPRING_BACKUP_KEY separately from the database and field key.")
    if args.operation == "witness":
        print(recovery.witness(args.source))
        return
    if not args.destination:
        parser.error("Choose a new destination.")
    if args.operation == "rotate":
        replacement = os.getenv("COMMONSPRING_NEXT_BACKUP_KEY")
        if not replacement:
            parser.error("Inject COMMONSPRING_NEXT_BACKUP_KEY.")
        recovery.rotate(args.source, args.destination, key, replacement)
    elif args.operation == "reconstruct":
        if not args.witness:
            parser.error("Obtain the independent witness first.")
        recovery.reconstruct(args.source, args.destination, args.witness)
    else:
        operation = recovery.backup if args.operation == "backup" else recovery.restore
        operation(args.source, args.destination, key)
    print(f"Protected {args.operation} complete.")


if __name__ == "__main__":
    main()
