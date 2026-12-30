"""The routes of the list, one application and the person's notes."""

from __future__ import annotations

from typing import Any

from orberad.web.http import HttpError, Request

from orberad_job_applications import rows
from orberad_job_applications.web import body, client, errors, tracker, with_agents


def _app_id(req: Request) -> str:
    app_id = req.params["id"]
    if not rows.valid_id(app_id):
        raise HttpError(400, "bad_request", "Bad application id")
    return app_id


def get_list(req: Request) -> dict[str, Any]:
    return with_agents(req, tracker(req).view())


def post_refresh(req: Request) -> dict[str, Any]:
    body(req)
    return with_agents(req, tracker(req).view(fresh=True))


def get_status(req: Request) -> dict[str, Any]:
    view = tracker(req).view(cached_only=True)
    source = tracker(req).source()
    return {
        "source": {"id": source.id, "label": source.label} if source else None,
        "available": client(req).available(),
        "unseen": sum(1 for r in view["apps"] if "unseen" in r["auto"]),
        "features": view["features"],
    }


def get_app(req: Request) -> dict[str, Any]:
    app_id = _app_id(req)
    with errors():
        answer = tracker(req).show(app_id)
    app = answer["app"]
    # A path of this machine is of no use to the browser.
    app["has_workdir"] = app.pop("workdir", None) is not None or app["has_workdir"]
    with_agents(req, {"apps": [app], "queue": []})
    return answer


def post_notes(req: Request) -> dict[str, Any]:
    app_id = _app_id(req)
    found = body(req, "tags", "star", "expect_rev")
    with errors():
        payload = tracker(req).annotate(
            app_id,
            tags=found.get("tags"),
            star=found.get("star"),
            expect_rev=found.get("expect_rev"),
        )
    return with_agents(req, payload)


def post_hide_cancelled(req: Request) -> dict[str, Any]:
    found = body(req, "ids", confirm=True)
    with errors():
        return with_agents(req, tracker(req).hide_cancelled(found.get("ids")))


def post_restore_hidden(req: Request) -> dict[str, Any]:
    body(req, confirm=True)
    with errors():
        return with_agents(req, tracker(req).restore_hidden())
