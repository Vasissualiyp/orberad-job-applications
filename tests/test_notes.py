"""The person's tags, stars and hidden marks are kept safely."""

from __future__ import annotations

import stat
import threading

import pytest
from agentctl_core.kernel.clock import FakeClock
from agentctl_core.kernel.store import JsonStore

from actl_job_applications import stages
from actl_job_applications.notes import Notes, NotesError, clean_tags


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def notes(tmp_path, clock):
    return Notes(JsonStore(tmp_path / "notes.json", clock=clock), clock)


def _fails(status, fn):
    with pytest.raises(NotesError) as caught:
        fn()
    assert caught.value.status == status


def test_clean_tags():
    assert clean_tags([" Remote-OK ", "remote-ok", "c++"]) == ["remote-ok", "c++"]
    for bad in (["-x"], ["a b"], ["a" * 25], [""], ["due-7d"], "tag", [1]):
        _fails(400, lambda bad=bad: clean_tags(bad))
    _fails(400, lambda: clean_tags([f"t{n}" for n in range(9)]))
    assert len(clean_tags([f"t{n}" for n in range(8)])) == 8


def test_annotate_and_read(tmp_path, notes):
    rev = notes.annotate("a", known={"a"}, tags=["x"], star=3, expect_rev=0)
    assert rev == 1
    assert notes.read()["apps"]["a"]["tags"] == ["x"]
    assert stat.S_IMODE((tmp_path / "notes.json").stat().st_mode) == 0o600


def test_annotate_refuses(notes):
    _fails(404, lambda: notes.annotate("b", known={"a"}, star=1))
    for bad in ({}, {"star": 4}, {"star": True}, {"star": 1, "expect_rev": "0"}):
        _fails(400, lambda bad=bad: notes.annotate("a", known={"a"}, **bad))


def test_stale_rev_conflicts_and_changes_nothing(notes):
    notes.annotate("a", known={"a"}, star=1)
    _fails(409, lambda: notes.annotate("a", known={"a"}, star=2, expect_rev=0))
    assert notes.read()["apps"]["a"]["star"] == 1


def test_empty_entry_is_dropped(notes):
    notes.annotate("a", known={"a"}, star=1)
    notes.annotate("a", known={"a"}, star=0)
    assert notes.read()["apps"] == {}


def test_distinct_tag_cap(notes):
    known = {f"a{n}" for n in range(20)}
    for n in range(12):
        notes.annotate(f"a{n}", known=known, tags=[f"t{n}-{i}" for i in range(8)])
    notes.annotate("a12", known=known, tags=[f"last{i}" for i in range(4)])  # exactly 100
    _fails(400, lambda: notes.annotate("a13", known=known, tags=["one-more"]))
    notes.annotate("a13", known=known, tags=["t0-0"])  # an existing tag is fine


def test_old_entries_of_unlisted_applications_are_collected(notes, clock):
    notes.annotate("gone", known={"gone"}, star=1)
    notes.set_hidden(["hidden"], True)
    notes.annotate("here", known={"here"}, star=1)
    clock.advance((stages.NOTES_KEEP_DAYS - 1) * 86400)
    notes.annotate("new", known={"new"}, star=1)
    assert set(notes.read()["apps"]) == {"gone", "hidden", "here", "new"}
    clock.advance(2 * 86400)
    notes.annotate("new", known={"new", "here"}, star=2)
    assert set(notes.read()["apps"]) == {"hidden", "here", "new"}


def test_set_hidden_counts_changes(notes):
    assert notes.set_hidden(["a", "b", "a"], True) == 2
    assert notes.set_hidden(["a"], True) == 0
    assert notes.set_hidden(["a", "b"], False) == 2
    assert notes.read()["apps"] == {}


def test_set_pending_never_raises(tmp_path, clock, notes):
    notes.set_pending("a", 2)
    assert notes.read()["apps"]["a"]["pending"] == {"step": 2, "at": clock.now()}
    (tmp_path / "file").write_text("")
    Notes(JsonStore(tmp_path / "file" / "n.json"), clock).set_pending("a", 1)


def test_two_writers_lose_nothing(tmp_path, clock):
    def write(prefix):
        mine = Notes(JsonStore(tmp_path / "notes.json", clock=clock), clock)
        for n in range(25):
            mine.set_hidden([f"{prefix}{n}"], True)

    threads = [threading.Thread(target=write, args=(p,)) for p in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(Notes(JsonStore(tmp_path / "notes.json"), clock).read()["apps"]) == 50
