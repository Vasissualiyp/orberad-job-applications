"""The list, one application, steps and notes over fake sources."""

from __future__ import annotations

import pytest
from orberad.kernel.clock import FakeClock

import standin_bridge
from helpers import tracker
from orberad_job_applications import bridge_source
from orberad_job_applications.settings import Settings
from orberad_job_applications.sources import RowField
from orberad_job_applications.testing import FakeSource
from orberad_job_applications.tracker import TrackerError


@pytest.fixture
def clock():
    return FakeClock()


def _fails(status, code, fn):
    with pytest.raises(TrackerError) as caught:
        fn()
    assert (caught.value.status, caught.value.code) == (status, code)


def _rows(view):
    return {r["id"]: r for r in (*view["apps"], *view["queue"])}


def _calls(fake, verb):
    return [params for name, params in fake.calls if name == verb]


def test_no_source(tmp_path):
    view = tracker(tmp_path).view()
    assert view["error"]["code"] == "not_configured" and view["source"] is None
    assert view["apps"] == [] and view["counts"]["review"] == 0
    assert view["features"] == []
    _fails(503, "not_configured", lambda: tracker(tmp_path).show("ex-007"))


def test_view_of_the_demo_data(tmp_path, clock):
    view = tracker(tmp_path, FakeSource().source(), clock=clock).view()
    assert len(view["apps"]) == 14 and [r["id"] for r in view["queue"]] == ["q-101", "q-102"]
    assert view["dropped"] == 2 and view["error"] is None and view["stale"] is None
    assert view["source"] == {"id": "demo", "label": "Demo data"}
    assert view["features"] == ["ask", "batches", "files", "steps"]
    assert view["today"] == "2030-03-15" and view["generated"] == clock.now()
    assert view["counts"]["cancelled"] == 1 and "closed" not in view["counts"]
    assert sum(view["counts"].values()) == len(view["apps"])
    assert view["actions"] and view["batches"] and view["scores"][0]["key"] == "fit"
    assert _rows(view)["ex-007"]["rank"] == 1 and _rows(view)["ex-012"]["rank"] == 2
    default = [r["id"] for r in view["apps"] if r["open"] and 1 <= r["order"] <= 3]
    assert default == ["ex-002", "ex-007", "ex-008", "ex-009", "ex-010", "ex-012"]


def test_rev_changes_only_with_the_content(tmp_path, clock):
    found = tracker(tmp_path, FakeSource().source(), clock=clock)
    first = found.view()["rev"]
    assert len(first) == 12 and found.view()["rev"] == first
    assert found.annotate("ex-007", star=1)["rev"] != first


def test_source_choice(tmp_path):
    demo = FakeSource().source()
    client = standin_bridge.StandinClient()
    assistant = bridge_source.make(client)
    assert tracker(tmp_path, demo, assistant).source().id == "assistant"
    client.configured = False
    assert tracker(tmp_path, assistant, demo).source().id == "demo"
    assert (
        tracker(tmp_path, assistant, demo, settings=Settings(source="demo")).source().id == "demo"
    )
    assert tracker(tmp_path, demo, settings=Settings(source="nope")).source() is None


def test_an_unconfigured_assistant_is_not_an_error_banner(tmp_path):
    client = standin_bridge.StandinClient()
    client.configured = False
    view = tracker(tmp_path, bridge_source.make(client)).view()
    assert view["error"]["code"] == "not_configured" and view["source"] is None


def test_unsupported_is_remembered_for_a_minute(tmp_path, clock):
    fake = FakeSource(fail={"list": "unsupported"})
    found = tracker(tmp_path, fake.source(), clock=clock)
    assert found.view()["error"]["code"] == "unsupported"
    clock.advance(59)
    assert found.view()["error"]["code"] == "unsupported"
    assert len(fake.calls) == 1
    found.view(fresh=True)
    assert len(fake.calls) == 2
    clock.advance(61)
    fake.fail.clear()
    assert found.view()["error"] is None and len(fake.calls) == 3


def test_failure_shows_the_cached_list_as_stale(tmp_path, clock):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source(), clock=clock)
    found.view()
    fake.fail["list"] = "upstream"
    view = found.view()
    assert view["stale"] == {"since": "2030-03-15T09:00:00+00:00", "error": "upstream"}
    assert view["error"] is None and len(view["apps"]) == 14


def test_failure_without_a_cache(tmp_path):
    view = tracker(tmp_path, FakeSource(fail={"list": "upstream"}).source()).view()
    assert view["error"] == {"code": "upstream", "text": "Applications are unavailable right now."}
    assert view["apps"] == []


def test_a_crashing_source_never_raises_out_of_view(tmp_path):
    base = FakeSource().source()

    def crash(*_):
        raise RuntimeError("boom")

    broken = type(base)(**{**base.__dict__, "list": crash, "features": crash, "available": crash})
    assert tracker(tmp_path, broken).view()["error"]["code"] == "upstream"


def test_cached_only_makes_no_call(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    assert found.rows(cached_only=True) == [] and fake.calls == []
    found.view()
    assert len(found.rows(cached_only=True)) == 16 and len(fake.calls) == 1


def test_an_expired_cache_is_not_reported_as_a_failure(tmp_path, clock):
    client = standin_bridge.StandinClient(clock)
    found = tracker(tmp_path, bridge_source.make(client), clock=clock)
    found.view()
    clock.advance(3600)
    assert found.view(cached_only=True)["stale"] is None


def test_row_fields_are_added_timed_and_capped(tmp_path, clock, caplog):
    def good(rows):
        rows[0]["company"] = "changed"  # a copy
        return {"ex-007": {"state": "ready"}, "ex-012": {"big": "x" * 3000}, "ex-009": "no"}

    def slow(rows):
        clock.advance(0.2)
        return {"ex-007": {"v": 1}}

    def broken(rows):
        raise RuntimeError("boom")

    fields = [RowField("good", good), RowField("slow", slow), RowField("broken", broken)]
    found = tracker(tmp_path, FakeSource().source(), clock=clock, fields=fields)
    rows = _rows(found.view())
    found.view()
    assert rows["ex-007"]["x"] == {"good": {"state": "ready"}}
    assert rows["ex-012"]["x"] == {} and rows["ex-009"]["x"] == {}
    assert rows["ex-007"]["company"] == "Example Software"
    assert [r.message.split()[2] for r in caplog.records if "row field" in r.message] == [
        "slow",
        "broken",
    ]


def test_show_merges_row_detail_and_notes(tmp_path):
    found = tracker(tmp_path, FakeSource().source())
    found.annotate("ex-007", tags=["remote-ok"], star=2)
    answer = found.show("ex-007")
    app = answer["app"]
    assert answer["as_of"] == "2030-03-15T09:00:00+00:00" and answer["stale"] is None
    assert (app["tags"], app["star"], app["rank"]) == (["remote-ok"], 2, 1)
    assert len(app["answers"]) == 2 and len(app["events"]) == 3 and app["copy"]
    assert app["progress"]["step"] == 3


def test_show_refusals(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    _fails(400, "bad_request", lambda: found.show("a b"))
    assert fake.calls == []
    _fails(404, "not_found", lambda: found.show("nope"))
    fake.fail["show"] = "upstream"
    _fails(502, "upstream", lambda: found.show("ex-007"))


def test_files_through_the_tracker(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    _fails(400, "bad_request", lambda: found.open_file("ex-007", "a/../b"))
    assert fake.calls == []
    assert "Motivation" in found.preview_text("ex-007", "answers.md")["text"]
    _fails(400, "not_text", lambda: found.preview_text("ex-007", "resume.pdf"))
    assert found.packet("ex-007")[1] == "Example-Software_data-steward_application.zip"
    none = tracker(tmp_path, FakeSource(features=frozenset()).source())
    _fails(501, "unsupported", lambda: none.open_file("ex-007", "answers.md"))


def test_hide_and_restore_cancelled(tmp_path):
    found = tracker(tmp_path, FakeSource().source())
    assert found.hide_cancelled(["ex-007"])["changed"] == 0  # not cancelled
    view = found.hide_cancelled(None)
    assert view["changed"] == 1 and view["hidden"] == 1
    assert "ex-003" not in _rows(view) and view["counts"]["cancelled"] == 0
    back = found.restore_hidden()
    assert back["changed"] == 1 and "ex-003" in _rows(back) and back["hidden"] == 0
    _fails(400, "bad_request", lambda: found.hide_cancelled(["a b"]))


def test_notes_conflict_and_unknown_application(tmp_path):
    found = tracker(tmp_path, FakeSource().source())
    view = found.annotate("ex-007", star=1, expect_rev=0)
    assert view["notes_rev"] == 1 and view["tags"] == []
    _fails(409, "conflict", lambda: found.annotate("ex-007", star=2, expect_rev=0))
    _fails(404, "not_found", lambda: found.annotate("nope", star=1))


def test_notes_are_refused_without_a_list(tmp_path):
    found = tracker(tmp_path, FakeSource(fail={"list": "upstream"}).source())
    _fails(502, "upstream", lambda: found.annotate("ex-007", star=1))


@pytest.mark.parametrize(
    ("app_id", "action", "extra", "status", "code"),
    [
        ("ex-007", "explode", {}, 400, "bad_request"),
        ("ex-007", "Bad!", {}, 400, "bad_request"),
        ("ex-007", "advance", {}, 409, "not_allowed"),
        ("ex-007", "submitted", {"note": "hi"}, 400, "bad_request"),
        ("ex-007", "improve", {"note": "x" * 601}, 400, "bad_request"),
        ("ex-007", "improve", {"option": "slowest"}, 400, "bad_request"),
        ("ex-007", "improve", {"to": "applied"}, 400, "bad_request"),
        ("ex-007", "status", {}, 400, "bad_request"),
        ("ex-007", "status", {"to": "review"}, 409, "not_allowed"),
        ("nope", "improve", {}, 404, "not_found"),
    ],
)
def test_steps_are_checked_before_the_source(tmp_path, app_id, action, extra, status, code):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    _fails(status, code, lambda: found.step(app_id, action, dry_run=False, **extra))
    assert _calls(fake, "step") == []


def test_a_required_note(tmp_path):
    fake = FakeSource()
    source = fake.source()

    def listing(queue, fresh):
        env = source.list(queue, fresh)
        next(a for a in env["actions"] if a["id"] == "improve")["note"] = "required"
        return env

    found = tracker(tmp_path, type(source)(**{**source.__dict__, "list": listing}))
    _fails(400, "bad_request", lambda: found.step("ex-007", "improve", note="  ", dry_run=True))
    assert found.step("ex-007", "improve", note="two pages at most", dry_run=True)["dry_run"]
    assert _calls(fake, "step")[0]["note"] == "two pages at most"


def test_preview_then_step_marks_pending_only_for_next(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    preview = found.step("ex-012", "improve", option="quick", dry_run=True)
    assert preview == {
        "dry_run": True,
        "preview": "Would ask your assistant to improve the draft for Demo Robotics.",
    }
    assert not _rows(found.view())["ex-012"]["pending"]
    found.step("ex-007", "improve", dry_run=False)  # not this row's next step
    assert found.step("ex-012", "improve", dry_run=False) == {"done": True, "warnings": []}
    rows = _rows(found.view())
    assert rows["ex-012"]["pending"] and not rows["ex-007"]["pending"]
    assert _calls(fake, "step")[1]["if_rev"] == "r3"


def test_source_refusals_of_a_step(tmp_path):
    fake = FakeSource(fail={"step": "lock"})
    found = tracker(tmp_path, fake.source())
    _fails(409, "conflict", lambda: found.step("ex-007", "improve", dry_run=False))
    fake.fail["step"] = "forbidden"
    _fails(409, "not_allowed", lambda: found.step("ex-007", "improve", dry_run=False))
    assert not _rows(found.view())["ex-007"]["pending"]


def test_batch(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    assert found.batch("draft", 3, dry_run=True)["preview"] == (
        "Would ask your assistant to draft next 3."
    )
    assert found.batch("improve", 1, option="quick", dry_run=False)["done"]
    for bad in (("nope", 1, None), ("draft", 0, None), ("draft", 11, None), ("draft", 1, "quick")):
        _fails(400, "bad_request", lambda b=bad: found.batch(b[0], b[1], option=b[2], dry_run=True))
    assert len(_calls(fake, "batch")) == 2


def test_ask_sends_the_application_as_context(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    for bad in ("", "   ", "x" * 2001):
        _fails(400, "bad_request", lambda bad=bad: found.ask("ex-007", bad))
    assert found.ask("ex-007", "x" * 2000) == {"sent": True}
    (params,) = _calls(fake, "ask")
    assert params["detach"] and not params["new"]
    assert params["source"] == "plugin:job-applications"
    (context,) = params["context"]
    assert context["label"] == "@app:ex-007 Example Software, Data Steward"
    assert context["text"].startswith("@app:ex-007 review ")
    none = tracker(tmp_path, FakeSource(features=frozenset()).source())
    _fails(501, "unsupported", lambda: none.ask("ex-007", "hi"))


def test_find(tmp_path):
    found = tracker(tmp_path, FakeSource().source())
    assert found.find("robotics")[1]["id"] == "ex-012"
    assert found.find("zzz") == ("none", [])
