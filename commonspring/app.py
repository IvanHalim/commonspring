"""Same-origin JSON API and bundled browser UI."""

import csv
import hmac
import io
import logging
import os
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .db import Database
from .demo import ACCOUNTS, is_demo, seed_demo
from .schemas import (AidRequest, CircleCreate, Comment, Contribution, InvitePreview, Join, Login,
                      Register, Reversal, Simulation, Vote)
from .services import DomainError, Service
from .simulation import simulate

STATIC = Path(__file__).with_name("static")
COOKIE = "commonspring_session"


def create_app(database_path=None, demo=False, clock=None, secure_cookie=False):
    db = Database(database_path or os.environ.get("COMMONSPRING_DATABASE", "data/commonspring.sqlite3"))
    db.initialize()
    service = Service(db, clock=clock)
    if demo:
        seed_demo(service)
    app = FastAPI(title="Commonspring", version=__version__, docs_url=None,
                  redoc_url=None, openapi_url="/api/openapi.json")
    app.state.db, app.state.service = db, service
    allowed = ["localhost", "127.0.0.1", "[::1]", "testserver"]
    allowed += [s.strip() for s in os.environ.get("COMMONSPRING_ALLOWED_HOSTS", "").split(",") if s.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed)

    @app.exception_handler(DomainError)
    async def domain_error(request, exc):
        return JSONResponse({"error": str(exc)}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        # Never echo input values (in particular passwords/private request details).
        fields = [".".join(str(part) for part in error["loc"][1:]) + ": " + error["msg"] for error in exc.errors()]
        return JSONResponse({"error": "Please check the form.", "fields": fields}, status_code=422)

    @app.exception_handler(sqlite3.OperationalError)
    async def database_busy(request, exc):
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            return JSONResponse({"error": "The fund is processing another change. Please retry."}, status_code=503)
        logging.getLogger("commonspring").exception("Database operation failed")
        return JSONResponse({"error": "A database error occurred. Check the server log."}, status_code=500)

    @app.middleware("http")
    async def security_headers(request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            if origin:
                try:
                    parsed = urlsplit(origin)
                    same_origin = (parsed.scheme, parsed.netloc) == (request.url.scheme, request.url.netloc)
                except ValueError:
                    same_origin = False
                if not same_origin:
                    return JSONResponse({"error": "Cross-origin changes are not allowed."}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"error": "Cross-site changes are not allowed."}, status_code=403)
            if request.url.path.startswith("/api/"):
                if "application/json" not in request.headers.get("content-type", ""):
                    return JSONResponse({"error": "Send changes as JSON."}, status_code=415)
                body = await request.body()
                if len(body) > 65_536:
                    return JSONResponse({"error": "Request body is too large."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'; object-src 'none'"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
        return response

    def auth(request: Request):
        session = service.session(request.cookies.get(COOKIE))
        if not session:
            raise DomainError("Please sign in to continue.", 401)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            supplied = request.headers.get("X-CSRF-Token", "")
            if not hmac.compare_digest(supplied, session["csrf_token"]):
                raise DomainError("Your session needs refreshing. Reload the page and try again.", 403)
        return session["user"]

    def signed_in(user, old_token=None, status_code=200):
        if old_token:
            service.logout(old_token)
        token, csrf = service.create_session(user["id"])
        response = JSONResponse({"user": user, "csrf_token": csrf}, status_code=status_code)
        response.set_cookie(COOKIE, token, httponly=True, secure=secure_cookie,
                            samesite="strict", max_age=12 * 3600, path="/")
        return response

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__, "money_mode": "simulation"}

    @app.get("/api/meta")
    def meta():
        demo_mode = is_demo(db)
        return {"version": __version__, "demo": demo_mode,
                "demo_accounts": ACCOUNTS if demo_mode else [], "money_mode": "simulation"}

    @app.post("/api/register", status_code=201)
    def register(data: Register, request: Request):
        return signed_in(service.register(data), request.cookies.get(COOKIE), status_code=201)

    @app.post("/api/login")
    def login(data: Login, request: Request):
        return signed_in(service.login(data.email, data.password), request.cookies.get(COOKIE))

    @app.get("/api/me")
    def me(request: Request):
        session = service.session(request.cookies.get(COOKIE))
        if not session:
            raise DomainError("Please sign in to continue.", 401)
        return session

    @app.post("/api/logout")
    def logout(request: Request, user=Depends(auth)):
        service.logout(request.cookies[COOKIE])
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE, path="/")
        return response

    @app.get("/api/circles")
    def circles(user=Depends(auth)):
        return service.circles(user["id"])

    @app.post("/api/circles", status_code=201)
    def create_circle(data: CircleCreate, user=Depends(auth)):
        return service.create_circle(user["id"], data)

    @app.get("/api/circles/{circle_id}")
    def circle_detail(circle_id: str, user=Depends(auth)):
        return service.circle_detail(user["id"], circle_id)

    @app.post("/api/circles/{circle_id}/invites")
    def invite(circle_id: str, user=Depends(auth)):
        return service.create_invite(user["id"], circle_id)

    @app.post("/api/invites/preview")
    def invite_preview(data: InvitePreview, user=Depends(auth)):
        # Keep the bearer invitation out of request URLs and ordinary access logs.
        return service.invite_preview(data.token)

    @app.post("/api/join")
    def join(data: Join, user=Depends(auth)):
        return service.join(user["id"], data.token)

    @app.post("/api/circles/{circle_id}/members/{target_id}/promote")
    def promote(circle_id: str, target_id: str, user=Depends(auth)):
        return service.promote(user["id"], circle_id, target_id)

    @app.post("/api/circles/{circle_id}/leave")
    def leave(circle_id: str, user=Depends(auth)):
        return service.leave(user["id"], circle_id)

    @app.post("/api/circles/{circle_id}/contributions", status_code=201)
    def contribute(circle_id: str, data: Contribution, user=Depends(auth)):
        return service.contribute(user["id"], circle_id, data.amount, data.reference)

    @app.post("/api/circles/{circle_id}/requests", status_code=201)
    def create_request(circle_id: str, data: AidRequest, user=Depends(auth)):
        return service.create_request(user["id"], circle_id, data)

    @app.get("/api/requests/{request_id}")
    def request_detail(request_id: str, user=Depends(auth)):
        return service.request_detail(user["id"], request_id)

    @app.post("/api/requests/{request_id}/vote")
    def vote(request_id: str, data: Vote, user=Depends(auth)):
        return service.vote(user["id"], request_id, data.choice)

    @app.post("/api/requests/{request_id}/finalize")
    def finalize(request_id: str, user=Depends(auth)):
        return service.finalize(user["id"], request_id)

    @app.post("/api/requests/{request_id}/fund")
    def fund(request_id: str, user=Depends(auth)):
        return service.reserve_funds(user["id"], request_id)

    @app.post("/api/requests/{request_id}/pay")
    def pay(request_id: str, user=Depends(auth)):
        return service.pay(user["id"], request_id)

    @app.post("/api/requests/{request_id}/withdraw")
    def withdraw(request_id: str, user=Depends(auth)):
        return service.withdraw(user["id"], request_id)

    @app.post("/api/requests/{request_id}/comments", status_code=201)
    def comment(request_id: str, data: Comment, user=Depends(auth)):
        return service.comment(user["id"], request_id, data.body, data.audience)

    @app.post("/api/circles/{circle_id}/ledger/{entry_id}/reverse")
    def reverse(circle_id: str, entry_id: str, data: Reversal, user=Depends(auth)):
        return service.reverse(user["id"], circle_id, entry_id, data.reason)

    @app.get("/api/circles/{circle_id}/ledger.csv")
    def export_ledger(circle_id: str, user=Depends(auth)):
        rows = service.ledger(user["id"], circle_id)
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        fields = ["id", "created_at", "kind", "amount", "subject_name", "request_id", "reversal_of", "reason"]
        writer.writerow(fields)
        for row in rows:
            values = []
            for key in fields:
                value = row.get(key) or ""
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                    value = "'" + value
                values.append(value)
            writer.writerow(values)
        return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="commonspring-ledger.csv"'})

    @app.post("/api/circles/{circle_id}/reminders")
    def reminders(circle_id: str, user=Depends(auth)):
        return service.reminders(user["id"], circle_id)

    @app.get("/api/notifications")
    def notifications(user=Depends(auth)):
        return service.notifications(user["id"])

    @app.post("/api/notifications/read")
    def read_notifications(user=Depends(auth)):
        return service.read_notifications(user["id"])

    @app.post("/api/simulate")
    def simulation(data: Simulation, user=Depends(auth)):
        return simulate(data)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
