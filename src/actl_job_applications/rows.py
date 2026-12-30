"""Turn what a source answers into the rows the plugin works with. Pure functions: every string is
redacted, home directories are folded and lengths are capped; a row that cannot be trusted raises
BadRow, and a bad part of an otherwise good row is left out."""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Any

from agentctl_core.kernel import redact
from agentctl_core.kernel.text import cap, one_line, safe_name

from actl_job_applications import stages

_HOME = re.compile(r"/home/[^/\s\"']+/")
_AT = re.compile(r"\d{4}-\d\d-\d\d([ T]\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?)?")
_URL = re.compile(r"(?i)https?://[^\s\x00-\x1f\x7f]+")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_MIME = re.compile(r"[\w.+-]{1,40}/[\w.+-]{1,60}")
_MATERIALS = {stage: label for stage, label, _, _ in stages.MATERIAL_STAGES}
NOTE_MODES = ("none", "optional", "required")


class BadRow(ValueError):
    """The row cannot be shown: the plugin drops and counts it."""


def clean(value: Any, n: int) -> str:
    """Free text of a source: redacted, home directories folded, capped. "" for a non-string."""
    if not isinstance(value, str):
        return ""
    return cap(_HOME.sub("~/", redact.text(value)), n)[0]


def line(value: Any, n: int) -> str:
    """`clean` on one line."""
    return one_line(clean(value, len(value) if isinstance(value, str) else 0), n)


def matches(pattern: str, value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def valid_id(value: Any) -> bool:
    return matches(stages.ID_RE, value) and value not in (".", "..")


def valid_key(value: Any) -> bool:
    return matches(stages.KEY_RE, value) and ".." not in value


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [item for item in _list(value) if isinstance(item, dict)]


def _day(value: Any) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        return None
    return value


def _at(value: Any) -> str:
    return value if isinstance(value, str) and _AT.fullmatch(value) else ""


def days_between(today: str, deadline: str | None) -> int | None:
    if not deadline or not _day(today):
        return None
    return (date.fromisoformat(deadline) - date.fromisoformat(today)).days


def safe_url(value: Any) -> str:
    """An http(s) URL of at most 500 characters, else "" (a cut URL would lead elsewhere)."""
    if not isinstance(value, str):
        return ""
    url = redact.text(value)
    return url if len(url) <= 500 and _URL.fullmatch(url) else ""


def check_workdir(value: Any) -> str | None:
    """An absolute or `~/` folder of at most 300 characters without `..`, else None."""
    if not isinstance(value, str) or len(value) > 300 or _CONTROL.search(value):
        return None
    if not value.startswith(("/", "~/")) or ".." in value.split("/"):
        return None
    return value if redact.text(value) == value else None


def _options(value: Any) -> list[dict[str, str]]:
    found: dict[str, str] = {}
    for item in _dicts(value):
        ident = item.get("id")
        if matches(stages.ACTION_RE, ident) and ident not in found and len(found) < 6:
            found[ident] = line(item.get("label"), 40) or ident
    return [{"id": ident, "label": label} for ident, label in found.items()]


def _scores(value: Any) -> list[dict[str, str]]:
    found: dict[str, str] = {}
    for item in _dicts(value):
        key, label = item.get("key"), line(item.get("label"), 24)
        if matches(stages.SCORE_KEY_RE, key) and label and key not in found and len(found) < 3:
            found[key] = label
    return [{"key": key, "label": label} for key, label in found.items()]


def _actions(value: Any) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for item in _dicts(value):
        ident = item.get("id")
        if not matches(stages.ACTION_RE, ident) or ident in found or len(found) >= 12:
            continue
        note_max = _int(item.get("note_max"))
        found[ident] = {
            "id": ident,
            "label": line(item.get("label"), 40) or ident,
            "note": item.get("note") if item.get("note") in NOTE_MODES else "none",
            "note_max": note_max if note_max is not None and 1 <= note_max <= 2000 else 600,
            "options": _options(item.get("options")),
            "danger": item.get("danger") is True,
        }
    return list(found.values())


def _batches(value: Any) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for item in _dicts(value):
        kind, most = item.get("kind"), _int(item.get("max"))
        if not matches(stages.ACTION_RE, kind) or kind in found or len(found) >= 6:
            continue
        if most is None or not 1 <= most <= 50:
            continue
        found[kind] = {
            "kind": kind,
            "label": line(item.get("label"), 40) or kind,
            "max": most,
            "options": _options(item.get("options")),
        }
    return list(found.values())


def normalize_envelope_meta(env: dict[str, Any]) -> dict[str, Any]:
    """What a list answer says about all rows; "today" is "" when the source sent none."""
    return {
        "as_of": _at(env.get("as_of")),
        "today": _day(env.get("today")) or "",
        "scores": _scores(env.get("scores")),
        "actions": _actions(env.get("actions")),
        "batches": _batches(env.get("batches")),
    }


def normalize_files(raw: Any) -> list[dict[str, Any]]:
    """At most 60 files; one with a bad key or size is left out, a repeated key too."""
    found: dict[str, dict[str, Any]] = {}
    for item in _dicts(raw):
        key, size = item.get("key"), _int(item.get("size"))
        if not valid_key(key) or size is None or size < 0 or key in found or len(found) >= 60:
            continue
        mtime, mime = item.get("mtime"), item.get("mime")
        group, role = item.get("group"), item.get("role")
        found[key] = {
            "key": key,
            "name": safe_name(clean(item.get("name"), 400) or key, 120),
            "size": size,
            "mtime": mtime if isinstance(mtime, (int, float)) and math.isfinite(mtime) else None,
            "group": group if group in stages.FILE_GROUPS else "other",
            "role": role if role in stages.FILE_ROLES else "other",
            "mime": mime if matches(_MIME.pattern, mime) else "",
            "packet": item.get("packet") is True,
        }
    return list(found.values())


def _history(value: Any) -> list[dict[str, str]]:
    found = [
        {"at": _at(h.get("at")), "status": h["status"], "note": line(h.get("note"), 200)}
        for h in _dicts(value)
        if _at(h.get("at")) and h.get("status") in stages.ORDER
    ]
    return found[-30:]  # oldest first: the newest entries are the ones that matter


def _materials(value: Any) -> dict[str, Any]:
    value = value if isinstance(value, dict) else {}
    stage = value.get("stage")
    stage = stage if isinstance(stage, str) and stage in _MATERIALS else "not_written"
    flags, letter = _int(value.get("flags")), value.get("letter")
    return {
        "stage": stage,
        "label": line(value.get("label"), 40) or _MATERIALS[stage],
        "revision": _int(value.get("revision")),
        "flags": max(flags or 0, 0),
        "letter": letter if isinstance(letter, bool) else None,
    }


def _closed(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict) or not value:
        return None
    return {
        "reason": line(value.get("reason"), 40),
        "at": _at(value.get("at")),
        "by": line(value.get("by"), 40),
    }


def _advice(value: Any) -> dict[str, str] | None:
    text = clean(value.get("text"), 200) if isinstance(value, dict) else ""
    return {"text": text, "by": line(value.get("by"), 40)} if text else None


def _priority(value: Any) -> float | None:
    if value is None:
        return None
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not number or not -1e12 < value < 1e12:  # also refuses nan
        raise BadRow("priority is not a number")
    return float(value)


def _identity(raw: Any) -> tuple[str, str, str, str]:
    if not isinstance(raw, dict) or not valid_id(raw.get("id")):
        raise BadRow("bad id")
    company, title = line(raw.get("company"), 200), line(raw.get("title"), 200)
    if not company or not title:
        raise BadRow("company and title are required")
    status = raw.get("status") or "new"
    if not isinstance(status, str) or status not in stages.ORDER:
        raise BadRow("unknown status")
    return raw["id"], company, title, status


def normalize_row(
    raw: Any,
    *,
    today: str,
    score_keys: tuple[str, ...],
    action_ids: tuple[str, ...],
    queue: bool = False,
) -> dict[str, Any]:
    """One source row as the plugin's row; BadRow when it cannot be trusted."""
    ident, company, title, status = _identity(raw)
    closed = _closed(raw.get("closed"))
    status = stages.effective_status(status, closed)
    dismissed = raw.get("dismissed") is True
    deadline = _day(raw.get("deadline"))
    days = _int(raw.get("days_left"))
    scores = raw.get("scores") if isinstance(raw.get("scores"), dict) else {}
    allowed = [a for a in dict.fromkeys(map(str, _list(raw.get("allowed")))) if a in action_ids]
    rev = raw.get("rev")
    return {
        "id": ident,
        "company": company,
        "title": title,
        "kind": line(raw.get("kind"), 40),
        "url": safe_url(raw.get("url")),
        "locations": [s for v in _list(raw.get("locations")) if (s := line(v, 80))][:5],
        "status": status,
        "history": _history(raw.get("history")),
        "applied_at": _day(raw.get("applied_at")),
        "first_seen": _day(raw.get("first_seen")),
        "deadline": deadline,
        "days_left": days if days is not None else days_between(today, deadline),
        "scores": {key: _int(scores.get(key)) for key in score_keys},
        "priority": _priority(raw.get("priority")),
        "why": clean(raw.get("why"), 300),
        "warning": clean(raw.get("warning"), 200) or None,
        "advice": _advice(raw.get("advice")),
        "closed": closed,
        "dismissed": dismissed,
        "deferred": raw.get("deferred") is True,
        "reviewed_at": _at(raw.get("reviewed_at")) or None,
        "materials": _materials(raw.get("materials")),
        "has_workdir": raw.get("has_workdir") is True,
        "files": normalize_files(raw.get("files")),
        "allowed": allowed,
        "next": raw.get("next") if raw.get("next") in allowed else None,
        "rev": rev if isinstance(rev, str) and 0 < len(rev) <= 80 else None,
        "open": not closed
        and not dismissed
        and status not in ("rejected", "withdrawn", "cancelled"),
        "order": stages.ORDER[status],
        "queue": queue,
        "x": {},
        "rank": None,
        "tags": [],
        "star": 0,
        "auto": [],
        "progress": {},
        "pending": False,
        "hidden": False,
        "agent": None,
    }


def normalize_detail(raw: dict[str, Any]) -> dict[str, Any]:
    """What only the detail of one application carries."""
    events = [
        {
            "at": _at(e.get("at")),
            "event": line(e.get("event"), 80),
            "detail": clean(e.get("detail"), 300),
        }
        for e in _dicts(raw.get("events"))
        if _at(e.get("at"))
    ]
    answers = [
        {"q": clean(a.get("q"), 500), "a": clean(a.get("a"), 6000)}
        for a in _dicts(raw.get("answers"))
        if clean(a.get("q"), 500)
    ]
    copy = [
        {"label": line(c.get("label"), 40), "text": line(c.get("text"), 600)}
        for c in _dicts(raw.get("copy"))
        if line(c.get("label"), 40) and line(c.get("text"), 600)
    ]
    return {
        "events": events[-100:],
        "answers": answers[:30],
        "must_haves": [s for v in _list(raw.get("must_haves")) if (s := line(v, 120))][:12],
        "copy": copy[:4],
        "workdir": check_workdir(raw.get("workdir")),
    }


def collect(
    env: dict[str, Any], meta: dict[str, Any], today: str, queue_limit: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """(rows, queue rows, how many were dropped) of a list answer. A repeated id is dropped; a
    queue row that is already tracked is left out without counting it."""
    keys = tuple(s["key"] for s in meta["scores"])
    actions = tuple(a["id"] for a in meta["actions"])
    seen: set[str] = set()
    dropped = 0
    found: list[list[dict[str, Any]]] = []
    for name, limit in (("apps", 2000), ("queue", 50)):
        rows: list[dict[str, Any]] = []
        tracked = set(seen)
        for raw in _list(env.get(name))[:limit]:
            try:
                row = normalize_row(
                    raw, today=today, score_keys=keys, action_ids=actions, queue=name == "queue"
                )
            except BadRow:
                dropped += 1
                continue
            if row["id"] in tracked:
                continue
            if row["id"] in seen:
                dropped += 1
                continue
            seen.add(row["id"])
            rows.append(row)
        found.append(rows)
    return found[0], found[1][:queue_limit], dropped
