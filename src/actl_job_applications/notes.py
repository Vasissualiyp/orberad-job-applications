"""The only data this plugin owns: the person's tags, star and hidden marks, and what they asked
for that has not happened yet. Kept in one core JsonStore, so locking, atomic writes, file mode and
corrupt files are handled by core."""

from __future__ import annotations

import logging
import re
from typing import Any

from agentctl_core.kernel import log
from agentctl_core.kernel.clock import Clock
from agentctl_core.kernel.errors import Conflict
from agentctl_core.kernel.store import JsonStore

from actl_job_applications import stages

_MARKS = ("tags", "star", "hidden", "pending")


def _log() -> logging.Logger:
    return log.get("job-applications")


class NotesError(Exception):
    def __init__(self, status: int, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.status, self.code, self.message = status, code, message or code


def _bad(message: str) -> NotesError:
    return NotesError(400, "bad_request", message)


def clean_tags(tags: Any) -> list[str]:
    """Trimmed, lowercase, unique tags; NotesError 400 for a bad one or an automatic word."""
    if not isinstance(tags, list) or len(tags) > 64 or not all(isinstance(t, str) for t in tags):
        raise _bad("tags must be a short list of words")
    found: dict[str, None] = {}
    for raw in tags:
        tag = raw.strip().lower()
        if not re.fullmatch(stages.TAG_RE, tag):
            raise _bad(f"not a tag: {tag[:30]!r}")
        if tag in stages.AUTO_TAGS:
            raise _bad(f"{tag} is an automatic tag")
        found[tag] = None
    if len(found) > stages.MAX_TAGS:
        raise _bad(f"at most {stages.MAX_TAGS} tags")
    return list(found)


def _number(value: Any) -> float:
    return value if isinstance(value, (int, float)) else 0.0


def _entry(value: Any) -> dict[str, Any]:
    """A stored entry with anything that is not ours or not valid left out."""
    if not isinstance(value, dict):
        return {}
    entry: dict[str, Any] = {}
    stored = value.get("tags") if isinstance(value.get("tags"), list) else []
    tags = [t for t in stored if isinstance(t, str) and re.fullmatch(stages.TAG_RE, t)]
    if tags:
        entry["tags"] = tags[: stages.MAX_TAGS]
    if value.get("star") in (1, 2, 3):
        entry["star"] = value["star"]
    if value.get("hidden") is True:
        entry["hidden"] = True
    if isinstance(value.get("pending"), dict):
        entry["pending"] = value["pending"]
    if entry:
        entry["updated"] = _number(value.get("updated"))
    return entry


def _entries(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    apps = data.get("apps") if isinstance(data.get("apps"), dict) else {}
    return {ident: entry for ident, value in apps.items() if (entry := _entry(value))}


def _distinct(apps: dict[str, dict[str, Any]]) -> set[str]:
    return {tag for entry in apps.values() for tag in entry.get("tags", ())}


class Notes:
    def __init__(self, store: JsonStore, clock: Clock) -> None:
        self._store, self._clock = store, clock

    def read(self) -> dict[str, Any]:
        data = self._store.read()
        return {"rev": data["rev"], "apps": _entries(data)}

    def annotate(
        self,
        app_id: str,
        *,
        known: set[str],
        tags: list[Any] | None = None,
        star: int | None = None,
        expect_rev: int | None = None,
    ) -> int:
        """Set tags and/or star of one application; the new revision."""
        if app_id not in known:
            raise NotesError(404, "not_found", "No such application.")
        if tags is None and star is None:
            raise _bad("tags or star required")
        clean = None if tags is None else clean_tags(tags)
        if star is not None and (type(star) is not int or not 0 <= star <= 3):
            raise _bad("star must be 0 to 3")
        if expect_rev is not None and type(expect_rev) is not int:
            raise _bad("expect_rev must be a number")

        def change(data: dict[str, Any]) -> dict[str, Any]:
            apps = _entries(data)
            before = _distinct(apps)
            entry = dict(apps.get(app_id, {}))
            if clean is not None:
                entry["tags"] = clean
            if star is not None:
                entry["star"] = star
            entry["updated"] = self._clock.now()
            self._put(apps, app_id, entry)
            after = _distinct(apps)
            if len(after) > stages.MAX_ALL_TAGS and after - before:
                raise _bad(f"at most {stages.MAX_ALL_TAGS} different tags")
            data["apps"] = self._collected(apps, known)
            return data

        try:
            return self._store.update(change, expect_rev=expect_rev)["rev"]
        except Conflict:
            raise NotesError(409, "conflict", "Changed elsewhere: reload") from None

    @staticmethod
    def _put(apps: dict[str, Any], app_id: str, entry: dict[str, Any]) -> None:
        if any(entry.get(mark) for mark in _MARKS):
            apps[app_id] = {key: value for key, value in entry.items() if value}
        else:
            apps.pop(app_id, None)

    def _collected(self, apps: dict[str, Any], known: set[str]) -> dict[str, Any]:
        """Without the old entries of applications the source no longer lists; hidden ones stay."""
        cutoff = self._clock.now() - stages.NOTES_KEEP_DAYS * 86400
        return {
            ident: entry
            for ident, entry in apps.items()
            if ident in known or entry.get("hidden") or _number(entry.get("updated")) >= cutoff
        }

    def set_hidden(self, ids: list[str], hidden: bool) -> int:
        """Hide or show applications; how many changed."""
        changed = 0

        def change(data: dict[str, Any]) -> dict[str, Any] | None:
            nonlocal changed
            apps = _entries(data)
            for ident in dict.fromkeys(ids):
                entry = dict(apps.get(ident, {}))
                if bool(entry.get("hidden")) == hidden:
                    continue
                entry["hidden"], entry["updated"] = hidden, self._clock.now()
                self._put(apps, ident, entry)
                changed += 1
            if not changed:
                return None
            data["apps"] = apps
            return data

        self._store.update(change)
        return changed

    def set_pending(self, app_id: str, step: int) -> None:
        """Remember that the next step was asked for. Best effort: the step itself is done."""

        def change(data: dict[str, Any]) -> dict[str, Any]:
            apps = _entries(data)
            now = self._clock.now()
            entry = dict(apps.get(app_id, {}))
            entry["pending"], entry["updated"] = {"step": step, "at": now}, now
            apps[app_id] = entry
            data["apps"] = apps
            return data

        try:
            self._store.update(change)
        except Exception:
            _log().warning("could not record the pending step", exc_info=True)
