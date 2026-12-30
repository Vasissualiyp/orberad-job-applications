"""The routes that ask the source to do something, and start an agent."""

from __future__ import annotations

from typing import Any

from orberad.web.http import Request

from orberad_job_applications import starting
from orberad_job_applications.web import body, client, errors, tracker

LINK_FAILED = "Started, but the agent was not given the application: it cannot read it."
_STEP = ("action", "to", "note", "option")
_START = ("kind", "model", "task")


def _step(req: Request, *, dry_run: bool) -> dict[str, Any]:
    found = body(req, *_STEP, confirm=not dry_run)
    with errors():
        return tracker(req).step(
            req.params["id"],
            found.get("action"),
            to=found.get("to"),
            note=found.get("note"),
            option=found.get("option"),
            dry_run=dry_run,
        )


def post_step_preview(req: Request) -> dict[str, Any]:
    return _step(req, dry_run=True)


def post_step(req: Request) -> dict[str, Any]:
    return _step(req, dry_run=False)


def _batch(req: Request, *, dry_run: bool) -> dict[str, Any]:
    found = body(req, "kind", "n", "option", confirm=not dry_run)
    with errors():
        return tracker(req).batch(
            found.get("kind"), found.get("n"), option=found.get("option"), dry_run=dry_run
        )


def post_batch_preview(req: Request) -> dict[str, Any]:
    return _batch(req, dry_run=True)


def post_batch(req: Request) -> dict[str, Any]:
    return _batch(req, dry_run=False)


def post_ask(req: Request) -> dict[str, Any]:
    found = body(req, "text", confirm=True)
    with errors():
        return tracker(req).ask(req.params["id"], found.get("text"))


def post_start_preview(req: Request) -> dict[str, Any]:
    found = body(req, *_START)
    with errors():
        return starting.plan(
            tracker(req), req.app.backend, req.params["id"], found, client(req).settings()
        )


def post_start(req: Request) -> dict[str, Any]:
    found = body(req, *_START, confirm=True)
    app_id = req.params["id"]
    with errors():
        card = starting.start(
            tracker(req), req.app.backend, app_id, found, client(req).settings(), actor=req.actor
        )
    answer: dict[str, Any] = {"agent": {"ref": card.ref, "sid": card.sid}}
    try:
        client(req).links.add(card.ref, app_id, by="start")
    except Exception:
        # The agent runs, but without the link its tool reads nothing: the person must know.
        # Failing now would invite a second start.
        client(req).log.exception("started %s but could not record its link", card.ref)
        answer["link_error"] = LINK_FAILED
    return answer
