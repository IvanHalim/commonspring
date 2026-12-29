"""v0.2 HTTP entry points. Domain methods own permissions and serialization."""
import json

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from . import agreements
from .schemas import (Acceptance, Body, CaseFile, CircleDraft, ConflictRuling, Decision, Empty, Post,
                      PostStatus, Profile, Signed, Statement, Urgency, Volunteer)


def add_routes(app, service, auth, sensitive):
    router = APIRouter(prefix="/api")
    page_arg = Query(1, ge=1, le=100000)

    @router.post("/agreement-preview")
    def preview(data: CircleDraft, version:int=Query(2,ge=2,le=3), user=Depends(auth)):
        return agreements.document(data.model_dump(),version,service.db.mode)

    @router.get("/case-channels")
    def channels(user=Depends(auth)):
        return service.channels(user["id"])

    @router.get("/circles/{circle}/agreements/{version}")
    def agreement(circle: str, version: int, download: bool=False, user=Depends(auth)):
        doc = service.agreement(user["id"], circle, version)
        if not download:
            return doc
        from datetime import datetime, timezone
        timestamps = ", ".join(datetime.fromtimestamp(t, timezone.utc).isoformat() for t in doc["accepted_at"])
        lines = [doc["name"], f"Agreement version {version}", doc["purpose"], doc["limits"], doc["summary"],
                 *doc["rules"], "Your recorded acceptance (UTC) — " + (timestamps or "pending")]
        return Response("\n\n".join(lines)+"\n", media_type="text/plain",
                        headers={"Content-Disposition": f'attachment; filename="commonspring-agreement-v{version}.txt"'})

    @router.post("/circles/{circle}/accept")
    def accept(circle: str, data: Acceptance, user=Depends(auth)):
        return service.accept(user["id"], circle, data.version)

    @router.post("/circles/{circle}/nominations/{nomination}/endorse")
    def endorse(circle: str, nomination: str, data: Empty, user=Depends(auth)):
        from .domain import DomainError
        raise DomainError("Use a noticed governance ballot for appointments.",409)

    @router.get("/circles/{circle}/actions")
    def actions(circle: str, user=Depends(auth)):
        return service.actions(user["id"], circle)

    @router.post("/actions/{action}/approve")
    def approve(action: str, data: Signed, user=Depends(sensitive)):
        return service.authorize(user["id"], action, data.digest)

    @router.post("/actions/{action}/execute")
    def execute(action: str, data: Signed, user=Depends(sensitive)):
        return service.authorize(user["id"], action, data.digest, execute=True)

    @router.get("/profile")
    def own_profile(user=Depends(auth)):
        return service.profile(user["id"])

    @router.post("/profile")
    def edit(data: Profile, user=Depends(auth)):
        return service.edit_profile(user["id"], data)

    @router.get("/circles/{circle}/profiles/{target}")
    def profile(circle: str, target: str, user=Depends(auth)):
        return service.profile(user["id"], circle, target)

    @router.get("/circles/{circle}/feed")
    def feed(circle: str, page: int=page_arg, user=Depends(auth)):
        return service.feed(user["id"], circle, page)

    @router.post("/circles/{circle}/feed", status_code=201)
    def post(circle: str, data: Post, user=Depends(auth)):
        return service.publish(user["id"], circle, data.body, data.kind)

    @router.get("/circles/{circle}/posts/{item}")
    def post_view(circle: str, item: str, page: int=page_arg, user=Depends(auth)):
        return service.feed(user["id"], circle, page, item)

    @router.post("/circles/{circle}/posts/{item}/comments", status_code=201)
    def comment(circle: str, item: str, data: Body, user=Depends(auth)):
        return service.publish(user["id"], circle, data.body, "comment", item)

    @router.post("/circles/{circle}/content/{item}/edit")
    def edit_item(circle: str, item: str, data: Body, user=Depends(auth)):
        return service.change_content(user["id"], circle, item, "edit", data.body)

    @router.post("/circles/{circle}/content/{item}/status")
    def status(circle: str, item: str, data: PostStatus, user=Depends(auth)):
        return service.change_content(user["id"], circle, item, "status", data.status)

    @router.post("/circles/{circle}/content/{item}/delete")
    def delete_item(circle: str, item: str, data: Empty, user=Depends(auth)):
        return service.change_content(user["id"], circle, item, "delete")

    @router.post("/circles/{circle}/content/{item}/thank")
    def thank(circle: str, item: str, data: Empty, user=Depends(auth)):
        return service.change_content(user["id"], circle, item, "thank")

    @router.post("/circles/{circle}/reviewers/me")
    def reviewer(circle: str, data: Volunteer, user=Depends(auth)):
        return service.volunteer(user["id"], circle, data.enrolled)

    @router.post("/circles/{circle}/cases", status_code=201)
    def file_case(circle: str, data: CaseFile, user=Depends(auth)):
        return service.file_case(user["id"], circle, data)

    @router.get("/cases")
    def list_cases(page: int=page_arg, user=Depends(auth)):
        return service.list_cases(user["id"], page)

    @router.get("/cases/{case}")
    def detail(case: str, download: bool=False, user=Depends(auth)):
        item = service.case_detail(user["id"], case)
        if download:
            return Response(json.dumps(item, indent=2, ensure_ascii=False), media_type="application/json",
                            headers={"Content-Disposition": 'attachment; filename="commonspring-private-case.json"'})
        return item

    def step_handler(step, model):
        def handle(case: str, data: model, request: Request, user=Depends(auth)):
            if step in ("hold", "release", "decide", "complete", "triage", "rule-conflict"):
                with service.db.transaction() as conn:
                    if service._case(conn, case)["link_kind"] in ("need", "term"):
                        sensitive(request, user)
            return service.case_step(user["id"], case, step, data)
        return handle

    for step, model in (("acknowledge",Empty), ("statement",Statement), ("urgency",Urgency),
                        ("hold",Body), ("release",Body), ("challenge",Body), ("decide",Decision), ("complete",Body),
                        ("appeal",Body), ("rule-conflict",ConflictRuling), ("escalate",Body), ("retry",Empty),
                        ("triage",Body)):
        router.add_api_route("/cases/{case}/"+step, step_handler(step,model), methods=["POST"], name="case_"+step)
    app.include_router(router)
