"""The command `orberad job-applications`. Core refuses all of it inside an agent."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, TextIO

from orberad_job_applications import stages
from orberad_job_applications.errors import TrackerError
from orberad_job_applications.service import CLIENT_SERVICE

_EXIT = {"bad_request": 2, "not_text": 2, "not_found": 4, "upstream": 1}
_REFUSED = 3
# Text of the source may not drive the terminal with escape sequences.
_UNPRINTABLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _clean(text: str) -> str:
    return _UNPRINTABLE.sub(" ", text)


def in_scope(row: dict[str, Any], scope: str) -> bool:
    """The same scopes as the page."""
    status = row["status"]
    if scope == "all":
        return True
    if scope == "active":
        return row["open"] and 1 <= row["order"] <= stages.ORDER["offer"]
    if scope == "review":
        return status == "review"
    if scope == "submitted":
        return status in ("applied", "interview", "offer", "rejected")
    if scope == "queue":
        return row["queue"] or status == "new"
    return (
        bool(row["closed"]) or row["dismissed"] or status in ("rejected", "withdrawn", "cancelled")
    )


def _line(row: dict[str, Any]) -> str:
    due = "rolling" if row["days_left"] is None else f"{row['days_left']}d"
    rank = f"#{row['rank']}" if row["rank"] else "-"
    return (
        f"{rank:>4} {row['status']:<9} {row['materials']['stage']:<11} {row['id'][:12]:<12} "
        f"{row['company'][:24]:<24} {row['title'][:36]:<36} due {due}"
    )


def text(view: dict[str, Any], scope: str) -> str:
    if view["error"]:
        return view["error"]["text"]
    rows = [r for r in (*view["apps"], *view["queue"]) if in_scope(r, scope)]
    rows.sort(key=lambda r: (r["priority"] is None, -(r["priority"] or 0), r["company"]))
    counts = "  ".join(f"{name} {n}" for name, n in view["counts"].items() if n)
    out = [f"as of {view['as_of']}  {counts}".rstrip()]
    if view["stale"]:
        out.append(f"stale since {view['stale']['since']} ({view['stale']['error']})")
    out += [_line(r) for r in rows] or ["no applications in this scope"]
    return "\n".join(out)


def _show_text(answer: dict[str, Any]) -> str:
    app = answer["app"]
    scores = "  ".join(f"{k} {v}" for k, v in app["scores"].items() if v is not None)
    due = app["deadline"] or "rolling"
    lines = [
        f"{app['company']} - {app['title']}  [{stages.label(app['status'])}, "
        f"materials {app['materials']['stage']}]",
        f"  id {app['id']}  priority {app['priority']}  {scores}  due {due}",
    ]
    lines += [f"  {f['key']:<30} {f['size']:>9}  {f['name']}" for f in app["files"]]
    lines += [f"  {c['label']}: {c['text']}" for c in app["copy"]]
    return "\n".join(lines)


def _write_private(path: str, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as out:
        os.fchmod(out.fileno(), 0o600)  # an existing file keeps its mode otherwise
        out.write(data)


class Command:
    def configure(self, parser: argparse.ArgumentParser) -> None:
        subs = parser.add_subparsers(dest="action", required=True)

        def add(name: str, help: str) -> argparse.ArgumentParser:
            found = subs.add_parser(name, help=help)
            found.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
            return found

        found = add("ls", "the applications, best priority first")
        found.add_argument("--scope", choices=stages.SCOPES, default="active")
        found.add_argument("--fresh", action="store_true", help="ask the source now")
        add("show", "one application with its files").add_argument("id")
        found = add("get", "one material file, to a file or stdout")
        found.add_argument("id")
        found.add_argument("key")
        found.add_argument("-o", "--output", help='file to write ("-" or none: stdout)')
        add("sources", "where applications can come from")

    def run(self, args: argparse.Namespace, out: TextIO) -> int:
        client = args.booted.services.require(CLIENT_SERVICE)
        try:
            return _run(client, args, out)
        except TrackerError as error:
            status = _EXIT.get(error.code, _REFUSED)
            if getattr(args, "json", False):
                found = {"error": error.message, "code": error.code}
                print(json.dumps(found), file=sys.stderr)
            else:
                print(f"orberad job-applications: {_clean(error.message)}", file=sys.stderr)
            return status


def _run(client: Any, args: argparse.Namespace, out: TextIO) -> int:
    as_json = getattr(args, "json", False)

    def answer(data: Any, words: str) -> int:
        print(json.dumps(data, ensure_ascii=False) if as_json else _clean(words), file=out)
        return 0

    if args.action == "ls":
        view = client.tracker.view(fresh=args.fresh)
        status = answer(view, text(view, args.scope))
        return 1 if view["error"] else status
    if args.action == "show":
        found = client.tracker.show(args.id)
        return answer(found, _show_text(found))
    if args.action == "sources":
        return _sources(client, answer)
    return _get(client, args, out, as_json)


def _sources(client: Any, answer: Any) -> int:
    chosen = client.tracker.source()
    found = [
        {
            "id": s.id,
            "label": s.label,
            "available": bool(s.available()),
            "chosen": chosen is not None and s.id == chosen.id,
        }
        for s in client.tracker.sources()
    ]
    lines = [
        f"{'*' if s['chosen'] else ' '} {s['id']:<12} {s['label']}"
        f"{'' if s['available'] else '  (not available)'}"
        for s in found
    ]
    return answer({"sources": found}, "\n".join(lines) or "no sources")


def _get(client: Any, args: argparse.Namespace, out: TextIO, as_json: bool) -> int:
    fh, size, name = client.open_file(args.id, args.key)
    with fh:
        data = fh.read()
    if args.output not in (None, "-"):
        _write_private(args.output, data)
        found = {"file": args.output, "bytes": size, "name": name}
        print(json.dumps(found) if as_json else f"{args.output}: {size} bytes", file=out)
        return 0
    if as_json:
        raise TrackerError(400, "bad_request", "--json needs -o FILE")
    out.flush()
    out.buffer.write(data)
    out.buffer.flush()
    return 0


COMMAND = Command()
