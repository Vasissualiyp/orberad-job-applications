"""The steps the person asks the source for: a step of one application, a batch, a message.
Each is checked against what the source declared before anything is sent."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from agentctl_core.kernel import redact
from agentctl_core.kernel.text import cap

from actl_job_applications import derive, rows, stages
from actl_job_applications.errors import TrackerError, bad, check_id, from_source, not_found
from actl_job_applications.sources import SourceError


def _warnings(env: dict[str, Any]) -> list[str]:
    found = env.get("warnings") if isinstance(env.get("warnings"), list) else []
    return [rows.line(w, 300) for w in found if rows.line(w, 300)][:10]


class Steps:
    """Part of the Tracker, which gives `_method`, `_listed`, `_row` and `_notes`."""

    # -- steps the person asks for ---------------------------------------------------------

    def step(
        self,
        app_id: str,
        action: str,
        *,
        to: str | None = None,
        note: str | None = None,
        option: str | None = None,
        dry_run: bool,
    ) -> dict[str, Any]:
        """Validated against the row before the source is asked to do anything."""
        check_id(app_id)
        if not rows.matches(stages.ACTION_RE, action):
            raise bad("Unknown action")
        _, send = self._method("step", "steps", "steps")
        payload, _ = self._listed()
        row = self._row(payload, app_id)
        declared = next((a for a in payload["actions"] if a["id"] == action), None)
        if declared is None:
            raise bad("Unknown action")
        if action not in row["allowed"]:
            raise TrackerError(409, "not_allowed", "Not allowed now")
        params = {"id": app_id, "action": action, **_step_params(declared, row, to, note, option)}
        env = self._write(send, params, dry_run, row["rev"])
        if dry_run:
            return env
        if action == row["next"] and row["progress"]["next"]:
            self._notes.set_pending(app_id, row["progress"]["step"])
        return env

    @staticmethod
    def _write(send: Callable[..., Any], *args: Any) -> dict[str, Any]:
        """Call a step or batch and shape its answer; args[1] is dry_run."""
        try:
            env = send(*args)
        except SourceError as error:
            if error.kind == "not_found":
                raise not_found() from None
            raise from_source(error) from None
        if args[1]:
            preview = cap(redact.text(str(env.get("preview") or "")), 4000)[0]
            return {"dry_run": True, "preview": preview}
        return {"done": True, "warnings": _warnings(env)}

    def batch(
        self, kind: str, n: int, *, option: str | None = None, dry_run: bool
    ) -> dict[str, Any]:
        _, send = self._method("batch", "batches", "batch actions")
        payload, _ = self._listed()
        declared = next((b for b in payload["batches"] if b["kind"] == kind), None)
        if declared is None:
            raise bad("Unknown batch action")
        if type(n) is not int or not 1 <= n <= declared["max"]:
            raise bad(f"n must be 1 to {declared['max']}")
        params: dict[str, Any] = {"kind": kind, "n": n}
        if option is not None:
            if option not in [o["id"] for o in declared["options"]]:
                raise bad("Unknown option")
            params["option"] = option
        return self._write(send, params, dry_run)

    def ask(self, app_id: str, text: str) -> dict[str, Any]:
        """Send the person's message to the source with the application as context."""
        check_id(app_id)
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise bad("The message must be 1 to 2000 characters")
        _, send = self._method("ask", "ask", "messages")
        payload, _ = self._listed()
        row = self._row(payload, app_id)
        context = {
            "kind": "ref",
            "label": f"@app:{app_id} {row['company']}, {row['title']}",
            "text": derive.ref_line(row),
        }
        params = {
            "text": text.strip(),
            "new": False,
            "detach": True,
            "source": "plugin:job-applications",
            "context": [context],
        }
        try:
            send(params)
        except SourceError as error:
            raise from_source(error) from None
        return {"sent": True}


def _step_params(
    declared: dict[str, Any], row: dict[str, Any], to: Any, note: Any, option: Any
) -> dict[str, Any]:
    """The optional parameters of a step, checked against what the action takes."""
    params: dict[str, Any] = {}
    if declared["id"] == "status":
        if not isinstance(to, str) or to not in stages.ORDER:
            raise bad("Choose a stage")
        if to == row["status"]:
            raise TrackerError(409, "not_allowed", f"It is already {stages.label(to)}")
        params["to"] = to
    elif to is not None:
        raise bad("This step takes no stage")
    if note is not None and not isinstance(note, str):
        raise bad("The note must be text")
    text = re.sub(r"\r\n?", "\n", note or "").strip()
    if not text and declared["note"] == "required":
        raise bad("This step needs a note")
    if text:
        if declared["note"] == "none":
            raise bad("This step takes no note")
        if len(text) > declared["note_max"]:
            raise bad(f"The note is longer than {declared['note_max']} characters")
        params["note"] = text
    if option is not None:
        if option not in [o["id"] for o in declared["options"]]:
            raise bad("Unknown option")
        params["option"] = option
    return params
