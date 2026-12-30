"""Files of an application: fetched into unnamed temporary files, previewed as text, or packed into
one zip. Nothing named stays on disk and sizes are capped."""

from __future__ import annotations

import io
import re
import tempfile
import time
import unicodedata
import zipfile
from typing import Any, BinaryIO

from agentctl_core.kernel import redact
from agentctl_core.kernel.text import safe_name

from actl_job_applications.rows import valid_id, valid_key
from actl_job_applications.sources import HTTP_BY_KIND, Source, SourceError

_TEXT_NAMES = (".md", ".txt", ".csv", ".json", ".tex", ".yaml", ".yml")
_MIME = re.compile(r"[\w.+-]{1,40}/[\w.+-]{1,60}")
_PACKET_ROLES = ("resume", "letter", "answers")


class FileError(Exception):
    def __init__(self, status: int, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.status, self.code, self.message = status, code, message or code


def _too_large(limit: int) -> FileError:
    return FileError(413, "too_large", f"File too large (limit {limit // (1024 * 1024)} MB)")


def fetch_file(
    source: Source, app_id: str, key: str, max_bytes: int
) -> tuple[BinaryIO, int, str, str]:
    """(file at position 0, size, safe name, mime). The caller closes the file."""
    if not valid_id(app_id) or not valid_key(key):
        raise FileError(400, "bad_request", "Bad id or file key")
    if source.fetch is None:
        raise FileError(501, "unsupported", "This source has no files")
    out = tempfile.TemporaryFile()  # noqa: SIM115  the caller owns it
    try:
        meta = source.fetch(app_id, key, out, max_bytes)
        size = out.seek(0, io.SEEK_END)
        if size > max_bytes:
            raise _too_large(max_bytes)
        out.seek(0)
    except SourceError as error:
        out.close()
        if error.kind == "upstream" and "too large" in error.message:
            raise _too_large(max_bytes) from None
        status, code = HTTP_BY_KIND[error.kind]
        message = "Not found" if status == 404 else error.message
        raise FileError(status, code, message) from None
    except BaseException:
        out.close()
        raise
    name = meta.get("name")
    mime = meta.get("mime")
    if not isinstance(mime, str) or not _MIME.fullmatch(mime):
        mime = "application/octet-stream"
    name = safe_name(name if isinstance(name, str) and name else key, 120)
    return out, size, name, mime


def text_preview(
    fh: BinaryIO, size: int, name: str, mime: str, limit: int = 200_000
) -> dict[str, Any]:
    """{"name", "text", "truncated"}; FileError 400 "not_text" for a file that is not text."""
    if not name.lower().endswith(_TEXT_NAMES) and not mime.startswith("text/"):
        raise FileError(400, "not_text", "This file has no text preview")
    fh.seek(0)
    data = fh.read(limit)
    text = redact.text(data.decode("utf-8", errors="replace"))
    return {"name": name, "text": text, "truncated": size > limit}


def is_pdf(name: str, mime: str) -> bool:
    return mime == "application/pdf" or name.lower().endswith(".pdf")


def _slug(text: str, n: int) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", plain).strip("-")[:n].rstrip("-")


def _unique(name: str, taken: set[str]) -> str:
    stem, dot, ext = name.rpartition(".")
    if not stem:
        stem, dot, ext = name, "", ""
    candidate, number = name, 1
    while candidate.lower() in taken:
        number += 1
        candidate = f"{stem}-{number}{dot}{ext}"
    taken.add(candidate.lower())
    return candidate


def _entry(name: str) -> zipfile.ZipInfo:
    # Dated here: zipfile would take SOURCE_DATE_EPOCH, and a date before 1980 breaks the zip.
    info = zipfile.ZipInfo(name, date_time=time.localtime()[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def _packet_files(detail: dict[str, Any]) -> list[dict[str, Any]]:
    files = detail.get("files") or []
    marked = [f for f in files if f["packet"]]
    return marked or [f for role in _PACKET_ROLES for f in files if f["role"] == role]


def packet(
    source: Source, detail: dict[str, Any], max_file: int, max_total: int
) -> tuple[bytes, str]:
    """A zip of what one sends: (bytes, file name)."""
    wanted = _packet_files(detail)
    if not wanted:
        raise FileError(404, "not_found", "No materials to download")
    too_big = FileError(413, "too_large", f"Packet too large (limit {max_total // 1024**2} MB)")
    if sum(f["size"] for f in wanted) > max_total:
        raise too_big
    buffer, taken, total = io.BytesIO(), set(), 0
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in wanted:
            fh, size, name, _ = fetch_file(source, detail["id"], item["key"], max_file)
            with fh:
                total += size
                if total > max_total:  # the listed sizes may be wrong
                    raise too_big
                archive.writestr(_entry(_unique(name, taken)), fh.read())
    company = _slug(detail.get("company", ""), 30) or "company"
    title = _slug(detail.get("title", "").lower(), 40) or "application"
    return buffer.getvalue(), safe_name(f"{company}_{title}_application.zip", 120)
