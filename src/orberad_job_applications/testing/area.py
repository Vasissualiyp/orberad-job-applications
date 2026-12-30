"""The bridge area `apps` over the invented data set, for the fake program of
`orberad_command_bridge.testing` and for test doubles of the bridge."""

from __future__ import annotations

from typing import Any

from orberad_job_applications.sources import SourceError
from orberad_job_applications.testing import dataset

VERBS = {
    "list": {"ttl": 60},
    "show": {"ttl": 30},
    "file": {"output": "bytes"},
    "step": {"write": True},
    "batch": {"write": True},
}


def _error(kind: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "kind": kind, "error": message, **extra}


def _show(app_id: str) -> dict[str, Any]:
    """The folder is under the home of whoever runs the plugin, as an assistant would say it;
    nothing makes it."""
    answer = dataset.show_answer(app_id)
    answer["app"]["workdir"] = f"~/applications/{app_id}"
    return answer


def _file(params: dict[str, Any]) -> tuple[dict[str, Any], bytes] | dict[str, Any]:
    try:
        data, name, mime = dataset.file_bytes(params.get("id"), params.get("key"))
    except KeyError:
        return _error("not_found", "no such file")
    return {"ok": True, "name": name, "mime": mime}, data


def _write(verb: str, request: dict[str, Any]) -> dict[str, Any]:
    if request.get("write") is not True:
        return _error("usage", "this verb changes things and needs write")
    params, dry_run = request.get("params") or {}, request.get("dry_run") is True
    if verb == "batch":
        return dataset.batch_answer(params, dry_run)
    if request.get("if_rev"):
        current = dataset.show_answer(params.get("id"))["app"].get("rev")
        if current and current != request["if_rev"]:
            return _error("lock", "changed elsewhere", current_rev=current)
    return dataset.step_answer(params, dry_run)


def handle(
    verb: str, request: dict[str, Any], upload: bytes | None
) -> dict[str, Any] | tuple[dict[str, Any], bytes]:
    """One call; `verb` without the area prefix. Errors come back as envelopes."""
    params = request.get("params") or {}
    try:
        if verb == "list":
            return dataset.list_answer(params.get("queue", 20))
        if verb == "show":
            return _show(params.get("id"))
        if verb == "file":
            return _file(params)
        if verb in ("step", "batch"):
            return _write(verb, request)
    except KeyError:
        return _error("not_found", "no such application")
    except SourceError as error:
        return _error(error.kind, error.message)
    return _error("unsupported", f"unknown verb apps.{verb}")
