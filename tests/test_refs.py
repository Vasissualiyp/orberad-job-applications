"""`@app:<id>` in a message, and who was given what."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from agentctl_core.kernel.clock import FakeClock
from agentctl_core.kernel.store import JsonStore

from actl_job_applications import links, refs
from actl_job_applications.testing import FakeSource
from helpers import tracker


@pytest.fixture
def store(tmp_path):
    return links.Links(JsonStore(tmp_path / "links.json", clock=FakeClock()), FakeClock())


def test_resolving_uses_the_cache_only(tmp_path):
    fake = FakeSource()
    found = tracker(tmp_path, fake.source())
    resolve = refs.resolver(found, refs.Typed()).resolve
    assert resolve("ex-007") == {"label": "ex-007", "instruction": "", "text": ""}
    assert fake.calls == []
    found.view()
    answer = resolve("ex-007")
    assert answer["label"] == "Example Software, Data Steward"
    assert "job-applications_read" in answer["instruction"]
    assert answer["text"].startswith("@app:ex-007 review Example Software, Data Steward")
    assert len(fake.calls) == 1
    assert resolve("../x")["text"] == ""


def _event(**data):
    base = {"surface": "web", "device": "d1", "text": "see @app:ex-007", "refs": ["app:ex-007"]}
    return SimpleNamespace(scope="box1/k1", data={**base, **data})


def _sent(store, typed, **data):
    refs.link_message(store, typed, None, _event(**data))
    return store.of("box1/k1")


@pytest.mark.parametrize(
    "data",
    [
        {"surface": "mcp"},
        {"surface": "cli"},
        {"device": ""},
        {"from": "box1/k2"},
        {"text": "[actl-message from k2] @app:ex-007"},
    ],
)
def test_only_a_persons_message_from_the_page_gives(store, data):
    typed = refs.Typed()
    typed.note("ex-007")
    assert _sent(store, typed, **data) == []


def test_a_token_gives_only_when_the_person_typed_it(store):
    typed = refs.Typed()
    assert _sent(store, typed) == []  # it came with appended data: we were never asked
    typed.note("ex-007")
    assert _sent(store, typed) == ["ex-007"]


def test_what_an_agent_was_given(store):
    store.add("box1/k1", "ex-012", by="start")
    store.add("box1/k1", "ex-007", by="message")
    store.add("box1/k1", "ex-007", by="message")
    assert store.of("box1/k1") == ["ex-007", "ex-012"]
    assert store.of("box1/k2") == []


def test_links_are_capped_and_checked(store):
    for n in range(links.MAX_PER_AGENT + 3):
        store.add("box1/k1", f"a-{n}", by="start")
    store.add("box1/k1", "a b", by="start")
    store.add("box1/k1", "a-x", by="agent")
    assert len(store.of("box1/k1")) == links.MAX_PER_AGENT
    assert store.of("box1/k1")[0] == f"a-{links.MAX_PER_AGENT + 2}"
