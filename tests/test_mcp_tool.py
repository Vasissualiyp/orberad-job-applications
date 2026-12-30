"""The fleet tool: an agent reads what a person gave to it and nothing else."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from helpers import boot, plugin_contributors
from orberad_job_applications import mcp_tool
from orberad_job_applications.testing import DEMO


def _caller(ref="box1/k1", refs=None, spawned_by=None, origin="user", started_at=""):
    record = SimpleNamespace(
        refs=refs or {}, spawned_by=spawned_by, origin=origin, started_at=started_at
    )
    return SimpleNamespace(ref=ref, record=record)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _reader(tmp_path, config="", *, demo=True):
    extra = [*plugin_contributors(), *([DEMO] if demo else [])]
    source = "demo" if demo else "assistant"
    section = f'[plugins.job-applications]\nsource = "{source}"\n{config}'
    client = boot(tmp_path, extra=extra, config=section).services.require("job-applications.client")
    return mcp_tool.Reader(client, client.links), client


REFUSED = {"error": mcp_tool.REFUSAL}


def _given(client, app_id="ex-007", ref="box1/k1"):
    client.links.add(ref, app_id, by="start")


def test_the_given_application(tmp_path):
    reader, client = _reader(tmp_path)
    client.tracker.annotate("ex-007", tags=["own-tag"], star=3)
    _given(client)
    for args in ({}, {"query": "ex-007"}, {"query": "@app:ex-007"}):
        found = reader.handle(args, _caller())
        app = found["application"]
        assert app["id"] == "ex-007" and app["company"] == "Example Software" and app["files"]
        assert found["note"] == mcp_tool.DATA_NOTE
        for private in ("answers", "why", "events", "history", "notes", "copy", "tags", "star"):
            assert private not in app
        text = json.dumps(found)
        assert "Motivation" not in text and "own-tag" not in text


@pytest.mark.parametrize("query", ["ex-012", "@app:nope", "robotics", "Example", ""])
def test_everything_else_is_refused_in_the_same_words(tmp_path, query):
    reader, client = _reader(tmp_path)
    args = {"query": query} if query else {}
    if query:
        _given(client)
    assert reader.handle(args, _caller()) == REFUSED


def test_what_an_agents_record_names_gives_nothing(tmp_path):
    reader, _ = _reader(tmp_path)
    named = _caller(refs={"job-applications": "ex-007"})
    for args in ({}, {"query": "ex-007"}):
        assert reader.handle(args, named) == REFUSED


def test_an_old_start_named_by_its_record_gets_nothing(tmp_path):
    reader, _ = _reader(tmp_path)
    old = _caller(
        refs={"job-applications": "ex-007"},
        origin="job-applications",
        started_at="2000-01-01T00:00:00+00:00",
    )
    assert reader.handle({}, old) == REFUSED


def test_a_young_start_waits_for_its_link_and_a_forged_one_gets_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_tool, "WAIT_S", 1.0)
    reader, client = _reader(tmp_path)
    young = _caller(refs={"job-applications": "ex-007"}, origin="job-applications")
    young.record.started_at = _now()
    assert reader.handle({}, young) == REFUSED  # waited, and no person gave it
    later = threading.Timer(0.3, _given, args=(client,))
    later.start()
    try:
        assert reader.handle({}, young)["application"]["id"] == "ex-007"
    finally:
        later.join()


def test_a_linked_application_and_several(tmp_path):
    reader, client = _reader(tmp_path)
    client.links.add("box1/k1", "ex-012", by="message")
    assert reader.handle({}, _caller())["application"]["id"] == "ex-012"
    client.links.add("box1/k1", "ex-009", by="message")
    assert reader.handle({}, _caller()) == {"given": ["@app:ex-009", "@app:ex-012"]}
    assert reader.handle({}, _caller(ref="box1/k2")) == REFUSED


def test_everything_only_when_the_config_file_says_so(tmp_path):
    reader, _ = _reader(tmp_path, "agent_tools = true\n")
    assert reader.handle({"query": "ex-012"}, _caller())["application"]["id"] == "ex-012"
    assert reader.handle({"query": "robotics"}, _caller())["application"]["id"] == "ex-012"
    many = reader.handle({"query": "example"}, _caller())
    assert len(many["matches"]) > 1 and set(many["matches"][0]) == {
        "id",
        "company",
        "title",
        "status",
    }
    assert reader.handle({"query": "zzzz"}, _caller())["matches"] == []
    assert "Give a query" in reader.handle({}, _caller())["error"]


def test_unknown_caller_and_rate(tmp_path):
    reader, _ = _reader(tmp_path)
    nobody = SimpleNamespace(ref=None, record=None)
    assert reader.handle({}, nobody) == {"error": "not available"}
    for _ in range(60):
        reader.handle({}, _caller(ref="box1/k9"))
    assert reader.handle({}, _caller(ref="box1/k9")) == {"error": "rate limit"}


def test_a_machine_without_a_source(tmp_path):
    reader, client = _reader(tmp_path, demo=False)
    reader._client.available = lambda: False
    # The refusal comes first: it says nothing about this machine either.
    assert reader.handle({"query": "ex-012"}, _caller()) == REFUSED
    _given(client)
    assert reader.handle({}, _caller()) == {"error": mcp_tool.NO_SOURCE}
