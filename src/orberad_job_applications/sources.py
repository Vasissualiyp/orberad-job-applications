"""Where applications come from. A source is a bundle of callables contributed to the point
`job-applications.sources`; another plugin may add fields to rows through
`job-applications.row_fields`. Errors of a source are SourceError with a kind of the bridge
contract."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, BinaryIO

from orberad.kernel.errors import PointError

SOURCES_POINT = "job-applications.sources"
ROW_FIELDS_POINT = "job-applications.row_fields"
ERROR_KINDS = (
    "upstream",
    "not_found",
    "usage",
    "lock",
    "forbidden",
    "unavailable",
    "not_configured",
    "unsupported",
)
# kind -> (HTTP status, code) of what the plugin answers
HTTP_BY_KIND = {
    "not_found": (404, "not_found"),
    "usage": (400, "bad_request"),
    "forbidden": (409, "not_allowed"),
    "lock": (409, "conflict"),
    "unsupported": (501, "unsupported"),
    "not_configured": (503, "not_configured"),
    "upstream": (502, "upstream"),
    "unavailable": (502, "upstream"),
}
_SOURCE_ID = re.compile(r"[a-z][a-z0-9-]{0,39}")


class SourceError(Exception):
    def __init__(self, kind: str, message: str = "", *, current_rev: str | None = None) -> None:
        kind = kind if kind in ERROR_KINDS else "upstream"
        super().__init__(message or kind)
        self.kind, self.message, self.current_rev = kind, message, current_rev


@dataclass(frozen=True)
class Source:
    id: str
    label: str
    list: Callable[[int, bool], dict[str, Any]]  # list(queue, fresh) -> apps.list envelope
    show: Callable[[str], dict[str, Any]]  # show(id) -> apps.show envelope
    available: Callable[[], bool]  # cheap, never blocks long
    features: Callable[[], frozenset[str]]  # of {"files", "steps", "batches", "ask"}
    # fetch(id, key, out, max_bytes) -> {"name", "mime", "bytes"}
    fetch: Callable[[str, str, BinaryIO, int], dict[str, Any]] | None = None
    # step(params, dry_run, if_rev) and batch(params, dry_run) -> envelope
    step: Callable[[dict[str, Any], bool, str | None], dict[str, Any]] | None = None
    batch: Callable[[dict[str, Any], bool], dict[str, Any]] | None = None
    ask: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    cached_list: Callable[[], dict[str, Any] | None] | None = None  # the last answer, no call
    why: str = ""  # said to the person in place of the usual text when it is "not_configured"


@dataclass(frozen=True)
class RowField:
    id: str  # an owner id; the value lands in row["x"][id]
    fn: Callable[[list[dict[str, Any]]], dict[str, dict[str, Any]]]  # rows -> {app_id: small dict}
    budget_ms: int = 50  # over budget or raising: skipped for that call


def _check_source(item: Source, owner: str) -> None:
    if not isinstance(item.id, str) or not _SOURCE_ID.fullmatch(item.id):
        raise PointError(f"{SOURCES_POINT}: {owner} contributed a bad source id {item.id!r}")


def define_points(api: Any) -> None:
    api.points.define(
        SOURCES_POINT,
        Source,
        key="id",
        validate=_check_source,
        doc="Where job applications come from.",
    )
    api.points.define(
        ROW_FIELDS_POINT, RowField, key="id", doc="Extra small fields on application rows."
    )
