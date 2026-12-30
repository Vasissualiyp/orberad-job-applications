"""Downloads: one file, its text, and the zip of what one sends. At most two at once."""

from __future__ import annotations

import io
import re
import threading
import urllib.parse
import weakref
from collections.abc import Iterator
from typing import Any, BinaryIO

from agentctl_core.web.http import HttpError, Request, Response

from actl_job_applications import files, rows
from actl_job_applications.web import errors, tracker

SLOTS = 2
_slots = threading.BoundedSemaphore(SLOTS)
_CHUNK = 64 * 1024


def _ids(req: Request) -> tuple[str, str]:
    """The application and file key of the path, refused before the source is asked."""
    app_id, key = req.params["id"], urllib.parse.unquote(req.params.get("key", ""))
    if not rows.valid_id(app_id) or ("key" in req.params and not rows.valid_key(key)):
        raise HttpError(400, "bad_request", "Bad id or file key")
    return app_id, key


def _no_slot() -> Response | None:
    """Takes a place for a download; the refusal when there is none."""
    if _slots.acquire(blocking=False):
        return None
    refused = Response.error(429, "Wait a moment", "rate")
    refused.headers["retry-after"] = "1"
    return refused


def _disposition(name: str) -> str:
    plain = re.sub(r"[^A-Za-z0-9._ -]+", "_", name) or "file"
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"


class _Stream:
    """The chunks of a file. The file is closed and the slot given back once: at the end, when
    the stream is closed, or when it is thrown away unread."""

    def __init__(self, fh: BinaryIO) -> None:
        self._fh = fh
        self.close = weakref.finalize(self, _release, fh)

    def __iter__(self) -> Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        part = b""
        try:
            part = self._fh.read(_CHUNK) if self.close.alive else b""
        finally:
            if not part:
                self.close()
        if not part:
            raise StopIteration
        return part


def _release(fh: BinaryIO) -> None:
    fh.close()
    _slots.release()


def _download(fh: BinaryIO, size: int, name: str, content_type: str, inline: bool) -> Response:
    return Response(
        chunks=_Stream(fh),
        content_type=content_type,
        headers={"content-length": str(size), "content-disposition": _disposition(name)},
        inline=inline,  # core then shows a PDF in the browser, under its policy for documents
    )


def get_file(req: Request) -> Response:
    app_id, key = _ids(req)
    if refused := _no_slot():
        return refused
    try:
        with errors():
            fh, size, name, mime = tracker(req).open_file(app_id, key)
    except BaseException:
        _slots.release()
        raise
    inline = req.arg("inline") == "1" and files.is_pdf(name, mime)
    content_type = "application/pdf" if inline else "application/octet-stream"
    return _download(fh, size, name, content_type, inline)


def get_packet(req: Request) -> Response:
    app_id, _ = _ids(req)
    if refused := _no_slot():
        return refused
    try:
        with errors():
            data, name = tracker(req).packet(app_id)
    except BaseException:
        _slots.release()
        raise
    return _download(io.BytesIO(data), len(data), name, "application/zip", False)


def get_text(req: Request) -> dict[str, Any] | Response:
    app_id, key = _ids(req)
    if refused := _no_slot():
        return refused
    try:
        with errors():
            return tracker(req).preview_text(app_id, key)
    finally:
        _slots.release()
