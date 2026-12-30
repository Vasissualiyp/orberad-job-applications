"""Progress, tags, rank, counts, notes on rows and search."""

from __future__ import annotations

import pytest

from helpers import row
from orberad_job_applications import derive


def _history(*statuses):
    return [{"at": f"2030-03-{n:02d}", "status": s} for n, s in enumerate(statuses, 1)]


def test_reached_uses_history_status_and_applied_at():
    assert derive.reached(row(status="review")) == 2
    assert derive.reached(row(status="rejected", history=_history("applied", "rejected"))) == 4
    assert derive.reached(row(status="withdrawn")) == 0  # says nothing about how far it got
    assert derive.reached(row(status="rejected", applied_at="2030-03-01")) == 4


def test_last_move_falls_back():
    assert derive.last_move(row(history=_history("prep", "review"))) == "2030-03-02"
    assert derive.last_move(row(applied_at="2030-03-03")) == "2030-03-03"
    assert derive.last_move(row(first_seen="2030-02-01")) == "2030-02-01"
    assert derive.last_move(row()) == ""


@pytest.mark.parametrize(
    ("days", "tags"), [(8, []), (7, ["due-7d"]), (0, ["due-7d"]), (-1, ["overdue"])]
)
def test_deadline_tags(days, tags):
    assert derive.auto_tags(row(days_left=days)) == tags


def test_no_overdue_once_applied():
    assert derive.auto_tags(row(days_left=-1, status="applied")) == []


def test_other_tags():
    found = derive.auto_tags(
        row(
            status="review",
            materials={"stage": "written", "flags": 2, "letter": False},
            deferred=True,
            warning="check this",
            advice={"text": "reposted"},
        )
    )
    assert found == ["flags", "later", "no-letter", "unseen", "check", "advice"]


@pytest.mark.parametrize(
    ("fields", "step", "pct"),
    [
        ({}, 0, 0),
        ({"has_workdir": True}, 1, 25),
        ({"files": [{"key": "p", "size": 1, "role": "posting"}]}, 1, 25),
        ({"materials": {"stage": "written"}}, 2, 50),
        ({"materials": {"stage": "improved"}}, 3, 75),
        ({"materials": {"stage": "verified"}}, 3, 75),
        ({"status": "applied"}, 4, 100),
    ],
)
def test_progress_steps(fields, step, pct):
    found = derive.progress(row(**fields))
    assert (found["step"], found["pct"]) == (step, pct)


def test_progress_offers_next_only_while_live():
    live = {"allowed": ["improve"], "next": "improve"}
    assert derive.progress(row(**live))["next"] == "improve"
    assert derive.progress(row(status="applied", **live))["next"] is None
    assert derive.progress(row(dismissed=True, **live))["next"] is None


def test_rank_numbers_open_tracked_rows_only():
    found = [
        row(id="none"),
        row(id="low", priority=1),
        row(id="closed", priority=99, status="rejected"),
        row(id="high", priority=5),
        row(id="q", priority=100, queue=True),
    ]
    derive.rank(found)
    assert {r["id"]: r["rank"] for r in found} == {
        "high": 1,
        "low": 2,
        "none": 3,
        "closed": None,
        "q": None,
    }


def test_summary_counts_each_row_once():
    rows = [
        row(status="review", materials={"stage": "written"}),
        row(status="applied", closed={"reason": "gone"}),
    ]
    found = derive.summary(rows)
    assert found["counts"]["review"] == 1 and found["counts"]["applied"] == 1
    assert found["counts"]["new"] == 0 and "closed" not in found["counts"]
    assert sum(found["counts"].values()) == len(rows) == sum(found["materials"].values())
    assert found["materials"] == {"not_written": 1, "written": 1, "improved": 0, "verified": 0}


def test_apply_notes_hides_only_cancelled_rows():
    note = {"tags": ["x"], "star": 2, "hidden": True}
    open_row, gone = row(), row(status="cancelled")
    derive.apply_notes(open_row, note, 0)
    derive.apply_notes(gone, note, 0)
    assert not open_row["hidden"] and gone["hidden"]
    assert open_row["tags"] == ["x"] and open_row["star"] == 2


def test_pending_lasts_six_hours_and_one_step():
    found = row(allowed=["improve"], next="improve", materials={"stage": "written"})
    note = {"pending": {"step": 2, "at": 1000.0}}
    derive.apply_notes(found, note, 1000.0 + 6 * 3600 - 1)
    assert found["pending"]
    derive.apply_notes(found, note, 1000.0 + 6 * 3600)
    assert not found["pending"]
    found["materials"]["stage"] = "improved"  # the step moved on
    derive.apply_notes(found, note, 1001.0)
    assert not found["pending"]


def test_ref_line():
    assert derive.ref_line(row(status="review", deadline="2030-03-20")) == (
        "@app:a-1 review Example Software, Data Steward; materials not_written; due 2030-03-20"
    )
    assert derive.ref_line(row()).endswith("due rolling")


def test_find_by_id_or_text():
    found = [
        row(id="a-1"),
        row(id="a-2", company="Demo Robotics", title="Data Analyst"),
        row(id="q-1", company="Sample Harbour", queue=True),
    ]
    assert derive.find(found, "q-1")[1]["id"] == "q-1"  # an exact id finds queue rows too
    assert derive.find(found, "ROBOT")[1]["id"] == "a-2"
    assert derive.find(found, "example software, data")[0] == "one"
    kind, many = derive.find(found, "data")
    assert kind == "many" and [r["id"] for r in many] == ["a-1", "a-2"]
    assert derive.find(found, "sample har") == ("none", [])
    assert derive.find(found, "de") == ("none", [])
