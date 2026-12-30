"""What core shows for `@app:<id>` in a person's message, and the link that typing it makes.

Core asks the resolver only about tokens of the person's own words, so each call is noted.
`agent.sent` names the tokens of the message as it was sent, which includes data that other
resolvers appended; a token links only when our resolver was asked about it just before."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import deque
from typing import Any

from orberad.kernel.contrib import RefResolver

from orberad_job_applications import derive, rows
from orberad_job_applications.links import Links
from orberad_job_applications.tracker import Tracker

PREFIX = "app"
_WINDOW_S = 30.0
_MAX = 10
# A company or title is somebody else's text: it must not read as a reference of its own.
_LOOKS_LIKE_TOKEN = re.compile(r"@(?=[a-z][a-z0-9-]{0,39}:)")


def plain(text: str) -> str:
    """One line without anything that reads as a token."""
    return _LOOKS_LIKE_TOKEN.sub("@ ", " ".join(text.split()))


class Typed:
    def __init__(self) -> None:
        self._seen: deque[tuple[float, str]] = deque(maxlen=100)
        self._lock = threading.Lock()

    def note(self, ident: str) -> None:
        with self._lock:
            self._seen.append((time.monotonic(), ident))

    def take(self, ident: str) -> bool:
        """True once for each noting that is still fresh."""
        with self._lock:
            for entry in self._seen:
                if entry[1] == ident and time.monotonic() - entry[0] <= _WINDOW_S:
                    self._seen.remove(entry)
                    return True
        return False


def resolver(tracker: Tracker, typed: Typed) -> RefResolver:
    """Answers from the cache only: a message must not wait for the source."""

    def resolve(ident: str) -> dict[str, Any]:
        typed.note(ident)
        found = None
        if rows.valid_id(ident):
            found = next((r for r in tracker.rows(cached_only=True) if r["id"] == ident), None)
        if found is None:
            return {"label": ident, "instruction": "", "text": ""}
        named = {**found, "company": plain(found["company"]), "title": plain(found["title"])}
        return {
            "label": f"{named['company']}, {named['title']}",
            "instruction": f"Read it with the job-applications_read tool (query @app:{ident}).",
            "text": derive.ref_line(named),
        }

    return RefResolver(PREFIX, resolve)


def _from_a_person(data: dict) -> bool:
    text = str(data.get("text") or "")
    return (
        data.get("surface") == "web"
        and bool(data.get("device"))
        and not data.get("from")
        and not text.startswith("[orberad-message")
    )


def _ids(data: dict) -> list[str]:
    found: list[str] = []
    for ref in data.get("refs") or ():
        kind, _, ident = str(ref).partition(":")
        ident = ident.rstrip(".:/-")
        if kind == PREFIX and rows.valid_id(ident) and ident not in found:
            found.append(ident)
    return found[:_MAX]


def link_message(links: Links, typed: Typed, log: logging.Logger, event: Any) -> None:
    """Handle `agent.sent`."""
    if not event.scope or not _from_a_person(event.data):
        return
    for ident in _ids(event.data):
        if not typed.take(ident):
            continue
        try:
            links.add(event.scope, ident, by="message")
        except Exception as error:
            log.warning("could not link an application: %s", type(error).__name__)
