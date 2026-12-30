"""The invented data set matches the shapes and holds its planned cases."""

from __future__ import annotations

import re
from datetime import date

import pytest

from orberad_job_applications import rows, stages
from orberad_job_applications.sources import SourceError
from orberad_job_applications.testing import area, dataset


def _normalized():
    env = dataset.list_answer()
    return env, rows.collect(env, rows.normalize_envelope_meta(env), dataset.TODAY, 20)


def test_only_the_planned_rows_are_dropped():
    env, (apps, queue, dropped) = _normalized()
    assert [r["id"] for r in apps] == [f"ex-{n:03d}" for n in range(1, 15)]
    assert [r["id"] for r in queue] == ["q-101", "q-102"]
    assert dropped == 2
    meta = rows.normalize_envelope_meta(env)
    for key in ("scores", "actions", "batches"):
        assert len(meta[key]) == len(env[key])


def test_nothing_listed_is_lost_in_normalizing():
    env, (apps, _, _) = _normalized()
    raw = {r["id"]: r for r in env["apps"]}
    for found in apps:
        source = raw[found["id"]]
        assert found["allowed"] == source["allowed"]
        assert len(found["history"]) == len(source["history"])
        assert len(found["files"]) == len(source["files"]) - (found["id"] == "ex-010")


def test_the_cases_the_set_is_for():
    by_id = {r["id"]: r for r in _normalized()[1][0]}
    assert by_id["ex-007"]["days_left"] == 5 and by_id["ex-009"]["days_left"] == -1
    assert by_id["ex-003"]["status"] == "cancelled"
    assert by_id["ex-010"]["url"] == "" and [f["key"] for f in by_id["ex-010"]["files"]] == [
        "answers.md"
    ]
    assert "Zq7Xv2" not in by_id["ex-010"]["history"][0]["note"]
    assert by_id["ex-010"]["company"] == "<b>Example & Sons</b>"  # kept as text


def test_history_covers_the_weeks_of_the_chart():
    days = [
        h["at"][:10]
        for r in _normalized()[1][0]
        for h in r["history"]
        if h["status"] in ("review", "applied")
    ]
    weeks = {date.fromisoformat(day).isocalendar().week for day in days}
    assert set(range(6, 12)) <= weeks
    assert all("2030-02-01" <= day <= "2030-03-14" for day in days)


def test_file_sizes_match_their_bytes():
    env = dataset.list_answer()
    for row in env["apps"]:
        for item in row["files"]:
            if item["key"] != "../etc/passwd":
                assert len(dataset.file_bytes(row["id"], item["key"])[0]) == item["size"]
    with pytest.raises(KeyError):
        dataset.file_bytes("ex-012", "letter.pdf")


def test_tiny_pdf_is_well_formed():
    data = dataset.tiny_pdf("a (b)")
    assert data.startswith(b"%PDF-") and data.endswith(b"%%EOF\n")
    start = int(data.rsplit(b"startxref\n", 1)[1].split()[0])
    assert data[start:].startswith(b"xref")
    offsets = [int(m) for m in re.findall(rb"(\d{10}) 00000 n", data)]
    assert len(offsets) == 4
    for number, offset in enumerate(offsets, 1):
        assert data[offset:].startswith(b"%d 0 obj" % number)


def test_show_answers():
    detail = rows.normalize_detail(dataset.show_answer("ex-007")["app"])
    assert (len(detail["answers"]), len(detail["events"]), len(detail["must_haves"])) == (2, 3, 3)
    assert detail["workdir"] is None
    with pytest.raises(KeyError):
        dataset.show_answer("nope")


def test_steps_and_batches():
    with pytest.raises(SourceError) as caught:
        dataset.step_answer({"id": "ex-007", "action": "advance"}, True)
    assert caught.value.kind == "forbidden"
    assert dataset.step_answer({"id": "ex-009", "action": "advance"}, False)["warnings"] == []
    preview = dataset.batch_answer({"kind": "improve", "n": 4}, True)["preview"]
    assert preview == "Would ask your assistant to improve next 4."


def test_area_answers_envelopes():
    listed = area.handle("list", {"params": {"queue": 1}}, None)
    assert listed["ok"] and len(listed["queue"]) == 1
    env, data = area.handle("file", {"params": {"id": "ex-007", "key": "resume.pdf"}}, None)
    assert env["ok"] and data.startswith(b"%PDF-")
    assert area.handle("show", {"params": {"id": "nope"}}, None)["kind"] == "not_found"
    step = {"params": {"id": "ex-007", "action": "improve"}, "dry_run": True}
    assert area.handle("step", step, None)["kind"] == "usage"  # a write without write
    assert area.handle("step", {**step, "write": True}, None)["dry_run"]
    assert area.handle("other", {}, None)["kind"] == "unsupported"
    assert set(area.VERBS) == {"list", "show", "file", "step", "batch"}


def test_every_status_and_stage_is_shown():
    found = _normalized()[1][0]
    assert {r["status"] for r in found} == set(stages.ORDER)
    assert {r["materials"]["stage"] for r in found} == {s for s, *_ in stages.MATERIAL_STAGES}
