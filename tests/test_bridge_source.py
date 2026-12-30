"""The assistant source over a stand-in bridge."""

from __future__ import annotations

import io

import pytest
from orberad.kernel.clock import FakeClock

import standin_bridge
from orberad_job_applications import bridge_source
from orberad_job_applications.sources import SourceError


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def client(clock):
    return standin_bridge.StandinClient(clock)


@pytest.fixture
def source(client):
    return bridge_source.make(client, ttl=lambda: 60)


def _verbs(client):
    return [verb for verb, _ in client.calls]


def test_identity_and_abilities(client, source):
    assert (source.id, source.label) == ("assistant", "Your assistant")
    assert source.available()
    assert source.features() == {"files", "steps", "batches", "ask"}
    client.areas = {}
    assert not source.available() and source.features() == {"ask"}
    client.configured = False
    assert source.features() == frozenset()


def test_every_call_names_the_plugin(client, source):
    source.list(3, False)
    source.show("ex-007")
    source.step({"id": "ex-012", "action": "improve"}, True, None)
    source.batch({"kind": "draft", "n": 2}, True)
    source.ask({"text": "hello"})
    source.fetch("ex-007", "resume.pdf", io.BytesIO(), 10**6)
    assert _verbs(client)[-1] == "apps.file"
    assert {r["context_source"] for _, r in client.calls} == {"job-applications"}
    assert client.calls[-2][1]["timeout"] == 20
    assert client.calls[0][1]["params"] == {"queue": 3}


def test_list_is_cached_and_fresh_runs_again(client, source, clock):
    source.list(20, False)
    clock.advance(1)
    source.list(20, False)
    assert _verbs(client) == ["apps.list"]
    source.list(20, True)
    assert _verbs(client) == ["apps.list"] * 2


def test_a_failed_refresh_keeps_the_old_list(client, source, clock):
    source.list(20, False)
    clock.advance(1)
    client.fail["apps.list"] = "upstream"
    env = source.list(20, True)
    assert env["stale"]["error"] == "upstream" and env["apps"]
    assert source.cached_list()["apps"]


def test_cached_list(source, clock):
    assert source.cached_list() is None
    source.list(20, False)
    assert "stale" not in source.cached_list()
    clock.advance(61)
    assert source.cached_list()["stale"]["error"] == "expired"


def test_writes_carry_write_dry_run_and_if_rev(client, source):
    env = source.step({"id": "ex-007", "action": "improve"}, True, "r3")
    assert env["preview"].startswith("Would ask your assistant")
    _, request = client.calls[-1]
    assert (request["write"], request["dry_run"], request["if_rev"]) == (True, True, "r3")
    assert source.batch({"kind": "draft", "n": 2}, False)["ok"]
    assert client.calls[-1][1]["write"]


def test_errors_keep_kind_message_and_rev(client, source):
    with pytest.raises(SourceError) as caught:
        source.step({"id": "ex-007", "action": "improve"}, False, "old")
    assert (caught.value.kind, caught.value.current_rev) == ("lock", "r3")
    with pytest.raises(SourceError) as caught:
        source.show("nope")
    assert caught.value.kind == "not_found"
    client.configured = False
    with pytest.raises(SourceError) as caught:
        source.list(20, False)
    assert caught.value.kind == "not_configured"


def test_fetch_writes_the_bytes(source):
    out = io.BytesIO()
    meta = source.fetch("ex-007", "resume.pdf", out, 10_000)
    assert out.getvalue().startswith(b"%PDF-")
    assert meta["name"] == "alice-resume.pdf" and meta["bytes"] == len(out.getvalue())
    with pytest.raises(SourceError, match="too large"):
        source.fetch("ex-007", "resume.pdf", io.BytesIO(), 5)
