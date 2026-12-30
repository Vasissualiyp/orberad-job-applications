"""What the plugin computes from normalized rows: how far each application got, its automatic tags,
its rank, the counts, the person's notes applied to it, and finding one by text. Pure functions."""

from __future__ import annotations

from typing import Any

from orberad_job_applications import stages

Row = dict[str, Any]


def reached(row: Row) -> int:
    """The highest stage the application got to. A rejection or a withdrawal does not say how far
    it got, so only stages up to the offer count."""
    seen = [stages.ORDER[h["status"]] for h in row["history"]]
    seen.append(stages.ORDER[row["status"]])
    if row["applied_at"]:
        seen.append(stages.APPLIED)
    return max((o for o in seen if o <= stages.ORDER["offer"]), default=0)


def last_move(row: Row) -> str:
    if row["history"]:
        return row["history"][-1]["at"]
    return row["applied_at"] or row["first_seen"] or ""


def auto_tags(row: Row) -> list[str]:
    days = row["days_left"]
    found = {
        "due-7d": days is not None and 0 <= days <= 7,
        "overdue": days is not None and days < 0 and row["open"] and row["order"] < stages.APPLIED,
        "flags": row["materials"]["flags"] > 0,
        "later": row["deferred"],
        "no-letter": row["materials"]["letter"] is False,
        "unseen": row["status"] == "review" and not row["reviewed_at"],
        "check": bool(row["warning"]),
        "advice": bool(row["advice"]) and row["open"],
    }
    return [tag for tag in stages.AUTO_TAGS if found[tag]]


def is_live(row: Row) -> bool:
    """Still worth working on: open, not cancelled and not yet sent."""
    return row["open"] and row["status"] != "cancelled" and row["order"] < stages.APPLIED


def progress(row: Row) -> dict[str, Any]:
    material = row["materials"]["stage"]
    if reached(row) >= stages.APPLIED:
        step = 4
    elif material in ("improved", "verified"):
        step = 3
    elif material == "written":
        step = 2
    elif row["has_workdir"] or any(f["role"] == "posting" for f in row["files"]):
        step = 1
    else:
        step = 0
    _, label, pct = stages.PROGRESS[step]
    return {"step": step, "pct": pct, "label": label, "next": row["next"] if is_live(row) else None}


def rank(rows: list[Row]) -> None:
    """Number the open tracked rows by priority, highest first and none last."""
    ranked = sorted(
        (r for r in rows if r["open"] and not r["queue"]),
        key=lambda r: (r["priority"] is None, -(r["priority"] or 0), r["company"], r["id"]),
    )
    for row in rows:
        row["rank"] = None
    for number, row in enumerate(ranked, 1):
        row["rank"] = number


def summary(rows: list[Row]) -> dict[str, dict[str, int]]:
    """Rows per stage and per materials stage; each sums to the number of rows. A posting that
    closed before the application was sent is already the stage `cancelled`."""
    counts = dict.fromkeys(stages.ORDER, 0)
    materials = {stage: 0 for stage, *_ in stages.MATERIAL_STAGES}
    for row in rows:
        counts[row["status"]] += 1
        materials[row["materials"]["stage"]] += 1
    return {"counts": counts, "materials": materials}


def apply_notes(row: Row, note: dict[str, Any] | None, now: float) -> None:
    """Put the person's own tags, star, hidden and pending marks on a row."""
    note = note or {}
    row["tags"] = list(note.get("tags") or [])[: stages.MAX_TAGS]
    row["star"] = note.get("star") or 0
    # Hidden only while it is still cancelled: a reopened posting comes back by itself.
    row["hidden"] = bool(note.get("hidden")) and row["status"] == "cancelled"
    pending = note.get("pending")
    row["pending"] = bool(
        isinstance(pending, dict)
        and row["open"]
        and isinstance(pending.get("at"), (int, float))
        and 0 <= now - pending["at"] < stages.PENDING_HOURS * 3600
        and pending.get("step") == (row["progress"] or progress(row))["step"]
    )


def ref_line(row: Row) -> str:
    """One line that says which application is meant and where it stands."""
    return (
        f"@app:{row['id']} {row['status']} {row['company']}, {row['title']}; "
        f"materials {row['materials']['stage']}; due {row['deadline'] or 'rolling'}"
    )


def find(rows: list[Row], text: str) -> tuple[str, Any]:
    """("one", row), ("many", rows) or ("none", []) for an id or part of a company or title."""
    text = text.strip()
    for row in rows:
        if row["id"] == text:
            return "one", row
    needle = text.casefold()
    if len(needle) < 3:
        return "none", []
    found = [
        row
        for row in rows
        if not row["queue"]
        and any(
            needle in hay.casefold()
            for hay in (row["company"], row["title"], f"{row['company']}, {row['title']}")
        )
    ]
    if len(found) == 1:
        return "one", found[0]
    return ("many", found[:10]) if found else ("none", [])
