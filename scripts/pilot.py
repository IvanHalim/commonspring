"""Loopback-only HTTPS rehearsal entry point for one protected synthetic simulation."""
import argparse
import os
from pathlib import Path
import sys
import time

from fastapi.responses import JSONResponse
import uvicorn

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commonspring.app import create_app
from commonspring import operations, recovery
from commonspring.worker import tick


def rehearsal():
    creds = Path(os.environ["CREDENTIALS_DIRECTORY"])
    for label in ("field","backup"):
        os.environ[f"COMMONSPRING_{label.upper()}_KEY"] = (creds/label).read_text().strip()
    recovery._location()
    os.environ["COMMONSPRING_ALLOWED_HOSTS"] = "circle.test"
    path = Path(os.environ["COMMONSPRING_DATABASE"]).resolve(strict=True)
    roles = operations.roles_from_file(os.environ["COMMONSPRING_ROLES"])
    app = create_app(path,secure_cookie=True)
    with app.state.db.transaction() as c:
        limit = c.execute("SELECT circle,model FROM pilot_limits").fetchone()
        if tuple(limit) != (roles["circle"],"shared") or not operations.appointments(c,roles):
            raise RuntimeError("Configure the rehearsal circle, limits and independent appointments first.")
        if not recovery.verified_tip(c):
            raise RuntimeError("Require a current protected checkpoint before rehearsal.")

    @app.middleware("http")
    async def origin(request, call_next):
        if request.url.scheme != "https" or request.headers.get("host") != "circle.test":
            return JSONResponse({"error":"Use the private HTTPS host."},403)
        if request.method not in ("GET","HEAD") and request.headers.get("origin")!="https://circle.test":
            return JSONResponse({"error":"The private HTTPS origin is required."},403)
        if request.url.path in ("/api/register","/api/provider/callback"):
            return JSONResponse({"error":"Closed synthetic rehearsal."},403)
        return await call_next(request)
    return app, roles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("serve","worker","check"))
    args = parser.parse_args()
    app, roles = rehearsal()
    state = app.state
    if args.command == "serve":
        uvicorn.run(app,host="127.0.0.1",port=8010,access_log=False,proxy_headers=True,
                    forwarded_allow_ips="127.0.0.1",server_header=False)
    elif args.command == "worker":
        while True:
            tick(state.service,state.payments,state.recon)
            time.sleep(5)
    else:
        summary = operations.health(state.service,roles)
        if (summary["worker_stale"] or not summary["backup_ok"] or summary["paused"] or
                any(summary[k] for k in ("uncertain","differences","overdue_votes","overdue_funding",
                                         "overdue_reviews","unresolved_releases"))):
            raise SystemExit("Review the protected operator dashboard.")
        print("Rehearsal checks clear.")


if __name__ == "__main__":
    main()
