"""Source rows are validated, redacted and capped."""

from __future__ import annotations

import pytest

from helpers import TODAY, row
from orberad_job_applications import rows


def _file(key: str, **extra):
    return {"key": key, "name": "a.pdf", "size": 3, "group": "materials", "role": "resume", **extra}


def test_defaults_of_a_minimal_row():
    found = row()
    assert found["status"] == "new" and found["open"] and found["order"] == 0
    assert found["kind"] == "" and found["url"] == "" and found["priority"] is None
    assert found["materials"]["stage"] == "not_written"
    assert found["scores"] == {"fit": None}
    assert found["x"] == {} and found["agent"] is None and found["rank"] is None


@pytest.mark.parametrize(
    "fields",
    [
        {"id": "bad id!"},
        {"id": ".."},
        {"id": "a\n"},
        {"id": "x" * 65},
        {"id": 7},
        {"company": "  "},
        {"title": None},
        {"status": "sent"},
        {"status": ["new"]},
        {"priority": "high"},
        {"priority": True},
        {"priority": float("nan")},
    ],
)
def test_untrustworthy_rows_are_refused(fields):
    with pytest.raises(rows.BadRow):
        row(**fields)


def test_text_is_redacted_folded_and_capped():
    found = row(
        company="C" * 300,
        why="kept in /" + "home/alice/files/list.txt " + "w" * 400,
        history=[{"at": "2030-03-09", "status": "review", "note": "token=Zq7Xv2Zq7Xv2Zq7Xv2"}],
    )
    assert len(found["company"]) == 200
    assert found["why"].startswith("kept in ~/files/list.txt ") and len(found["why"]) == 300
    note = found["history"][0]["note"]
    assert "Zq7Xv2" not in note and "redacted" in note


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "ftp://example.com",
        "https://example.com/a b",
        "https://x/" + "a" * 500,
    ],
)
def test_only_short_http_urls_survive(url):
    assert row(url=url)["url"] == ""


def test_http_url_is_kept():
    assert row(url="https://example.com/jobs/1")["url"] == "https://example.com/jobs/1"


def test_bad_files_are_left_out_one_by_one():
    files = [_file(k) for k in ("../x", "a/../b", ".", "a..b", "ok.pdf", "ok.pdf")]
    files.append(_file("neg", size=-1))
    files.append(_file("odd", group="secret", role="boss", mime="not a mime"))
    found = row(files=files)["files"]
    assert [f["key"] for f in found] == ["ok.pdf", "odd"]
    assert (found[1]["group"], found[1]["role"], found[1]["mime"]) == ("other", "other", "")


def test_file_names_are_made_safe():
    (found,) = row(files=[_file("k", name="../../etc/pass wd")])["files"]
    assert found["name"] == "pass_wd"


def test_allowed_and_next_must_be_declared():
    found = row(allowed=["improve", "invented", "improve"], next="advance")
    assert found["allowed"] == ["improve"] and found["next"] is None
    assert row(allowed=["improve"], next="improve")["next"] == "improve"


def test_closed_before_applying_is_cancelled():
    closed = {"reason": "gone", "at": "2030-03-01", "by": "assistant"}
    before = row(status="prep", closed=closed)
    after = row(status="applied", closed=closed)
    assert before["status"] == "cancelled" and not before["open"]
    assert after["status"] == "applied" and not after["open"]


@pytest.mark.parametrize("status", ["rejected", "withdrawn", "cancelled"])
def test_finished_statuses_are_not_open(status):
    assert not row(status=status)["open"]


def test_days_left_is_computed_when_absent():
    assert row(deadline="2030-03-20")["days_left"] == 5
    assert row(deadline="2030-03-20", days_left=9)["days_left"] == 9
    assert row(deadline="2030-02-30")["deadline"] is None


def test_history_keeps_the_newest_valid_entries():
    history = [{"at": f"2030-01-{n:02d}", "status": "prep"} for n in range(1, 32)]
    history.append({"at": "yesterday", "status": "prep"})
    found = row(history=history)["history"]
    assert len(found) == 30 and found[-1]["at"] == "2030-01-31"


def test_envelope_meta_keeps_only_valid_declarations():
    meta = rows.normalize_envelope_meta(
        {
            "as_of": "2030-03-15T09:00:00+00:00",
            "today": "soon",
            "scores": [{"key": "fit", "label": "Fit" * 20}, {"key": "Bad", "label": "x"}]
            + [{"key": k, "label": k} for k in ("a", "b", "c")],
            "actions": [
                {"id": "improve", "note": "optional", "note_max": 5000, "options": [{"id": "q"}]},
                {"id": "improve"},
                {"id": "Bad id"},
            ]
            + [{"id": f"a{n}"} for n in range(20)],
            "batches": [{"kind": "draft", "max": 10}, {"kind": "many", "max": 51}],
        }
    )
    assert meta["today"] == ""
    assert [s["key"] for s in meta["scores"]] == ["fit", "a", "b"]
    assert len(meta["scores"][0]["label"]) == 24
    assert len(meta["actions"]) == 12
    assert meta["actions"][0]["note_max"] == 600
    assert meta["actions"][0]["options"] == [{"id": "q", "label": "q"}]
    assert [b["kind"] for b in meta["batches"]] == ["draft"]


def test_detail_is_validated():
    detail = rows.normalize_detail(
        {
            "events": [{"at": "2030-01-01", "event": "e" * 100}, {"event": "no time"}],
            "answers": [{"q": "Why?", "a": "a" * 7000}, {"a": "no question"}],
            "must_haves": ["m"] * 20,
            "copy": [{"label": "L", "text": "two\nlines"}] * 6,
            "workdir": "~/applications/a-1",
        }
    )
    assert len(detail["events"]) == 1 and len(detail["events"][0]["event"]) == 80
    assert [len(a["a"]) for a in detail["answers"]] == [6000]
    assert len(detail["must_haves"]) == 12
    assert len(detail["copy"]) == 4 and detail["copy"][0]["text"] == "two lines"
    assert detail["workdir"] == "~/applications/a-1"


@pytest.mark.parametrize(
    "value", ["relative/x", "~alice/x", "/a/../b", "/a\nb", "/" + "a" * 300, None, 4]
)
def test_bad_workdirs_are_dropped(value):
    assert rows.check_workdir(value) is None


def test_collect_drops_bad_and_repeated_rows():
    good = {"id": "a", "company": "Example", "title": "T"}
    env = {"apps": [good, good, {"id": "!"}], "queue": [good, {**good, "id": "q"}, "junk"]}
    apps, queue, dropped = rows.collect(env, rows.normalize_envelope_meta(env), TODAY, 20)
    assert [r["id"] for r in apps] == ["a"]
    assert [r["id"] for r in queue] == ["q"] and queue[0]["queue"]
    assert dropped == 3  # the repeat in apps, the bad id, the junk
    assert rows.collect(env, rows.normalize_envelope_meta(env), TODAY, 0)[1] == []
