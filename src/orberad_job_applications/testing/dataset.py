"""An invented set of job applications for tests, screenshots and trying the plugin out: a person
called alice, companies that do not exist, dates in 2030. File contents are built in code."""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from orberad_job_applications.sources import SourceError

TODAY = "2030-03-15"
AS_OF = "2030-03-15T09:00:00+00:00"
SCORES = [{"key": "fit", "label": "Fit"}, {"key": "interest", "label": "Interest"}]
_PASSES = [{"id": "quick", "label": "Quick pass"}, {"id": "thorough", "label": "Thorough pass"}]


def _action(ident: str, label: str, **extra: Any) -> dict[str, Any]:
    base = {"id": ident, "label": label, "note": "none", "note_max": 600, "options": []}
    return {**base, "danger": False, **extra}


ACTIONS = [
    _action("advance", "Write the draft"),
    _action("improve", "Improve the draft", note="optional", options=_PASSES),
    _action("submitted", "Mark applied"),
    _action("withdraw", "Withdraw", danger=True),
    _action("status", "Change stage"),
]
BATCHES = [
    {"kind": "draft", "label": "Draft next N", "max": 10, "options": []},
    {"kind": "improve", "label": "Improve next N", "max": 10, "options": _PASSES},
]


def tiny_pdf(text: str) -> bytes:
    """A valid one-page PDF showing `text`."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 14 Tf 20 100 Td ({escaped}) Tj ET".encode("latin-1", "replace")
    font = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R "
            f"/Resources << /Font << /F1 {font} >> >> >>"
        ).encode(),
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    out += b"startxref\n%d\n%%%%EOF\n" % start
    return bytes(out)


_ANSWERS_MD = "# Answers\nMotivation: I like building data tools.\nStart date: 2030-05-01\n"
_POSTING = (
    "Example Software is looking for a data steward.\n"
    "You would build pipelines for an invented product.\n"
    "Remote friendly, full time.\n"
    "Apply by 2030-03-20.\n"
)
# content id -> (bytes, display name, mime)
_CONTENT = {
    "resume": (tiny_pdf("Alice Example, resume"), "alice-resume.pdf", "application/pdf"),
    "letter": (tiny_pdf("Alice Example, letter"), "alice-letter.pdf", "application/pdf"),
    "answers": (_ANSWERS_MD.encode(), "application-answers.md", "text/markdown"),
    "posting": (_POSTING.encode(), "posting.txt", "text/plain"),
}
# file key -> (content id, group, role, part of the packet)
_FILES = {
    "resume.pdf": ("resume", "materials", "resume", False),
    "letter.pdf": ("letter", "materials", "letter", False),
    "answers.md": ("answers", "materials", "answers", False),
    "posting.txt": ("posting", "posting", "posting", False),
    "final:resume-alice.pdf": ("resume", "final", "resume", True),
    "final:letter-alice.pdf": ("letter", "final", "letter", True),
}


def _file(key: str) -> dict[str, Any]:
    content, group, role, packet = _FILES[key]
    data, name, mime = _CONTENT[content]
    return {
        "key": key,
        "name": name,
        "size": len(data),
        "mtime": 1_899_000_000,
        "group": group,
        "role": role,
        "mime": mime,
        "packet": packet,
    }


def _history(*steps: tuple[str, str]) -> list[dict[str, str]]:
    return [{"at": f"2030-{day}", "status": status, "note": ""} for day, status in steps]


def _row(ident: str, company: str, title: str, status: str, **extra: Any) -> dict[str, Any]:
    stage = extra.pop("stage", "not_written")
    materials = {
        "stage": stage,
        "flags": extra.pop("flags", 0),
        "letter": extra.pop("letter", True),
    }
    if "revision" in extra:
        materials["revision"] = extra.pop("revision")
    files = [_file(key) for key in extra.pop("files", ())]
    base = {
        "id": ident,
        "company": company,
        "title": title,
        "status": status,
        "kind": "full-time",
        "url": f"https://example.com/jobs/{ident}",
        "locations": ["Remote"],
        "history": [],
        "first_seen": "2030-02-01",
        "materials": materials,
        "files": files,
        "allowed": [],
        "scores": {"fit": None, "interest": None},
        "priority": None,
    }
    return {**base, **extra}


def _scores(fit: int, interest: int) -> dict[str, int]:
    return {"fit": fit, "interest": interest}


_OPEN_REVIEW = ["improve", "submitted", "withdraw", "status"]


def _open_apps() -> list[dict[str, Any]]:
    return [
        _row(
            "ex-007",
            "Example Software",
            "Data Steward",
            "review",
            stage="improved",
            revision=3,
            deadline="2030-03-20",
            scores=_scores(83, 57),
            priority=94.6,
            files=("resume.pdf", "letter.pdf", "answers.md", "posting.txt"),
            allowed=_OPEN_REVIEW,
            history=_history(("03-08", "prep"), ("03-12", "review")),
            why="The work matches your data pipeline projects.",
            rev="r3",
        ),
        _row(
            "ex-012",
            "Demo Robotics",
            "Controls Engineer",
            "review",
            stage="written",
            revision=1,
            scores=_scores(82, 63),
            priority=84.3,
            reviewed_at="2030-03-01T13:25:00+00:00",
            files=("resume.pdf", "answers.md"),
            allowed=_OPEN_REVIEW,
            next="improve",
            history=_history(("02-11", "prep"), ("02-13", "review")),
        ),
        _row(
            "ex-009",
            "Sample Health",
            "Survey Analyst",
            "prep",
            kind="contract",
            deadline="2030-03-14",
            scores=_scores(77, 53),
            priority=78.2,
            has_workdir=True,
            files=("posting.txt",),
            allowed=["advance", "withdraw", "status"],
            next="advance",
            history=_history(("02-19", "prep")),
        ),
        _row(
            "ex-002",
            "Placeholder Bank",
            "Platform Engineer",
            "ready",
            stage="verified",
            deadline="2030-04-10",
            scores=_scores(64, 46),
            priority=57.7,
            files=("final:resume-alice.pdf", "final:letter-alice.pdf", "resume.pdf"),
            allowed=["submitted", "withdraw", "status"],
            history=_history(("02-21", "review"), ("02-27", "ready")),
        ),
    ]


def _sent_apps() -> list[dict[str, Any]]:
    def sent(ident: str, company: str, title: str, status: str, **extra: Any) -> dict[str, Any]:
        extra.setdefault("stage", "verified")
        return _row(ident, company, title, status, **extra)

    return [
        sent(
            "ex-014",
            "Example Studio",
            "Frontend Developer",
            "applied",
            kind="part-time",
            priority=55.2,
            applied_at="2030-03-02",
            history=_history(
                ("02-20", "new"),
                ("02-22", "prep"),
                ("02-25", "review"),
                ("02-28", "ready"),
                ("03-02", "applied"),
            ),
        ),
        sent(
            "ex-004",
            "Demo Logistics",
            "Operations Analyst",
            "applied",
            priority=47.3,
            applied_at="2030-02-20",
        ),
        sent(
            "ex-011",
            "Sample Energy",
            "Software Engineer",
            "interview",
            priority=77.4,
            history=_history(("02-10", "applied"), ("02-22", "interview")),
        ),
        sent(
            "ex-001",
            "Example Foods",
            "Data Scientist",
            "offer",
            priority=56.4,
            history=_history(("02-01", "applied"), ("02-15", "interview"), ("03-10", "offer")),
        ),
        sent(
            "ex-006",
            "Demo Media",
            "Product Analyst",
            "rejected",
            history=_history(("02-05", "applied"), ("02-16", "rejected")),
        ),
        sent(
            "ex-013",
            "Sample Transit",
            "Release Engineer",
            "withdrawn",
            kind="contract",
            stage="written",
        ),
    ]


def _other_apps() -> list[dict[str, Any]]:
    token_note = [
        {"at": "2030-03-09", "status": "review", "note": "sent with token=Zq7Xv2Zq7Xv2Zq7Xv2"}
    ]
    hostile = _row(
        "ex-010",
        "<b>Example & Sons</b>",
        '"Quoted" <script>alert(1)</script> Engineer',
        "review",
        stage="written",
        url="javascript:alert(1)",
        priority=24.9,
        history=token_note,
        files=("answers.md",),
    )
    hostile["files"].append({**_file("answers.md"), "key": "../etc/passwd"})
    return [
        _row(
            "ex-003",
            "Example Clinic",
            "Systems Administrator",
            "prep",
            stage="written",
            deadline="2030-03-30",
            priority=45.5,
            closed={"reason": "position filled", "at": "2030-03-12", "by": "assistant"},
        ),
        _row(
            "ex-008",
            "Demo Games",
            "Game Developer",
            "review",
            stage="written",
            flags=2,
            letter=False,
            deadline="2030-03-21",
            priority=36.2,
            deferred=True,
            warning="The posting asks for a driving licence.",
            history=_history(("03-07", "review")),
        ),
        _row(
            "ex-005",
            "Sample Library",
            "Archivist",
            "new",
            kind="part-time",
            advice={"text": "The role was reposted twice.", "by": "assistant"},
            allowed=["advance"],
            next="advance",
        ),
        hostile,
    ]


def _apps() -> list[dict[str, Any]]:
    apps = sorted([*_open_apps(), *_sent_apps(), *_other_apps()], key=lambda row: row["id"])
    # Two rows no plugin should show.
    apps.append(_row("bad id!", "Example Mills", "Planner", "review"))
    apps.append(_row("ex-016", "Demo Ports", "Analyst", "review", priority="high"))
    return apps


def _find_app(app_id: str) -> dict[str, Any]:
    return next(row for row in _apps() if row["id"] == app_id)


def _queue() -> list[dict[str, Any]]:
    return [
        _row("q-101", "Example Analytics", "Junior Analyst", "new", priority=53.8),
        _row("q-102", "Demo Cloud", "Site Reliability Engineer", "new", priority=45),
        _find_app("ex-006"),  # already tracked
    ]


def list_answer(queue: int = 20) -> dict[str, Any]:
    """The answer of apps.list."""
    return copy.deepcopy(
        {
            "ok": True,
            "as_of": AS_OF,
            "today": TODAY,
            "scores": SCORES,
            "actions": ACTIONS,
            "batches": BATCHES,
            "apps": _apps(),
            "queue": _queue()[: max(queue, 0)],
        }
    )


def _find(app_id: str) -> dict[str, Any]:
    for row in (*_apps(), *_queue()):
        if row["id"] == app_id:
            return row
    raise KeyError(app_id)


_DETAIL_001 = {
    "events": [
        {"at": "2030-03-08 09:40", "event": "posting read", "detail": "Requirements extracted."},
        {"at": "2030-03-10 16:20", "event": "draft written", "detail": "Resume and letter."},
        {"at": "2030-03-12 11:05", "event": "draft improved", "detail": "Summary rewritten."},
    ],
    "answers": [
        {
            "q": "What would you like to learn here?",
            "a": "How data tools are run once many people depend on them.",
        },
        {"q": "When can you start?", "a": "From May 2030."},
    ],
    "must_haves": ["SQL", "Version control", "Three years with data pipelines"],
    "copy": [{"label": "Continue in your assistant", "text": "apps show ex-007"}],
}


def show_answer(app_id: str, *, workdir_root: Path | None = None) -> dict[str, Any]:
    """The answer of apps.show; KeyError for an unknown id."""
    detail = _DETAIL_001 if app_id == "ex-007" else {}
    empty = {"events": [], "answers": [], "must_haves": [], "copy": []}
    app = {
        **_find(app_id),
        **empty,
        **detail,
        "workdir": None if workdir_root is None else str(workdir_root / app_id),
    }
    return copy.deepcopy({"ok": True, "as_of": AS_OF, "app": app})


def file_bytes(app_id: str, key: str) -> tuple[bytes, str, str]:
    """(bytes, name, mime) of one file of one application; KeyError when it has no such file."""
    if key not in [f["key"] for f in _find(app_id)["files"]] or key not in _FILES:
        raise KeyError(key)
    return _CONTENT[_FILES[key][0]]


def step_answer(params: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    try:
        row = _find(params.get("id"))
    except KeyError:
        raise SourceError("not_found", "No such application") from None
    action = next((a for a in ACTIONS if a["id"] == params.get("action")), None)
    if action is None or action["id"] not in row["allowed"]:
        raise SourceError("forbidden", "Not allowed now")
    if not dry_run:
        return {"ok": True, "warnings": []}
    preview = f"Would ask your assistant to {action['label'].lower()} for {row['company']}."
    return {"ok": True, "dry_run": True, "preview": preview}


def batch_answer(params: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    batch = next((b for b in BATCHES if b["kind"] == params.get("kind")), None)
    if batch is None:
        raise SourceError("usage", "No such batch action")
    if not dry_run:
        return {"ok": True, "warnings": []}
    label = re.sub(r"\bn\b", str(params.get("n")), batch["label"].lower())
    return {"ok": True, "dry_run": True, "preview": f"Would ask your assistant to {label}."}
