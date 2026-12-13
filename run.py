"""Run: python run.py --demo. Defaults to localhost and simulated money."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Commonspring v0.4 — simulated mutual aid")
    parser.add_argument("--demo", action="store_true", help="Seed synthetic examples in an empty database (once).")
    parser.add_argument("--database")
    parser.add_argument("--mode",choices=("simulation","xendit-test"),default="simulation")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--secure-cookie", action="store_true", help="Set Secure on session cookies when using HTTPS.")
    args = parser.parse_args()
    from commonspring.app import create_app
    import uvicorn
    if args.mode!="simulation" and not args.database:
        parser.error("Choose a separate explicit sandbox database")
    app = create_app(args.database or str(Path(__file__).parent/"data"/"commonspring.sqlite3"), demo=args.demo, secure_cookie=args.secure_cookie,mode=args.mode)
    print(f"Commonspring v0.4 • {args.mode} • http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info",access_log=False)


if __name__ == "__main__":
    main()
