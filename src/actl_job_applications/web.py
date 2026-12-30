"""What the route handlers share: the tracker of the request, errors, the body check and the list
answer with the agents that work on an application."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from agentctl_core.kernel.errors import ActlError
from agentctl_core.web.http import HttpError

from actl_job_applications.errors import TrackerError
from actl_job_applications.links import REF_KEY

SERVICE = "job-applications.client"


def client(req: Any) -> Any:
    return req.app.services.require(SERVICE)


def tracker(req: Any) -> Any:
    return client(req).tracker


@contextmanager
def errors() -> Iterator[None]:
    try:
        yield
    except TrackerError as error:
        raise HttpError(error.status, error.code, error.message) from None


def body(req: Any, *allowed: str, confirm: bool = False) -> dict[str, Any]:
    """The JSON object of a POST with known keys only; `via` is core's mark of a person's act."""
    found = req.json if req.json is not None else {}
    keys = {*allowed, "via", *(["confirm"] if confirm else [])}
    if not isinstance(found, dict) or set(found) - keys:
        raise HttpError(400, "bad_request", "Unknown field in the request")
    if confirm and found.get("confirm") is not True:
        raise HttpError(400, "confirm_required", "Confirm this first")
    return found


def with_agents(req: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """Put the sid of the newest live agent of each application on its row."""
    try:
        cards = req.app.backend.fleet().cards
    except (ActlError, NotImplementedError):
        client(req).log.warning("could not read the agents", exc_info=True)
        return payload
    newest: dict[str, Any] = {}
    for card in cards:
        app_id = card.refs.get(REF_KEY)
        if not app_id or card.state == "dead":
            continue
        if app_id not in newest or card.state_since > newest[app_id].state_since:
            newest[app_id] = card
    for row in (*payload["apps"], *payload["queue"]):
        if row["id"] in newest:
            row["agent"] = newest[row["id"]].sid
    return payload
