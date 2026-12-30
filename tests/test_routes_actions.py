"""Steps, batches, messages and starts over HTTP."""

from __future__ import annotations

import pytest

from serving import serving


@pytest.fixture
def served():
    with serving(start_kind="claude", prompt_preamble="Keep it short.") as found:
        yield found


def _calls(served, verb):
    return [params for name, params in served.demo.calls if name == verb]


def test_step_preview_then_step(served):
    preview = served.post("apps/ex-012/step/preview", {"action": "improve", "option": "quick"})
    assert preview.status == 200 and preview.json()["dry_run"] and preview.json()["preview"]
    done = served.act("apps/ex-012/step", action="improve")
    assert done.json() == {"done": True, "warnings": []}
    rows = {r["id"]: r for r in served.get("list").json()["apps"]}
    assert rows["ex-012"]["pending"] is True
    assert [c["dry_run"] for c in _calls(served, "step")] == [True, False]
    no_confirm = served.post("apps/ex-012/step", {"action": "improve", "via": "click"})
    assert no_confirm.json()["code"] == "confirm_required"
    assert served.post("apps/ex-012/step/preview", {"action": "improve", "x": 1}).status == 400


def test_batch(served):
    preview = served.post("batch/preview", {"kind": "draft", "n": 2})
    assert preview.json()["preview"] == "Would ask your assistant to draft next 2."
    assert served.act("batch", kind="draft", n=2).json()["done"] is True
    assert served.post("batch/preview", {"kind": "draft", "n": 99}).status == 400


def test_ask_sends_the_application_along(served):
    assert served.act("apps/ex-007/ask", text="Which file is missing?").json() == {"sent": True}
    (params,) = _calls(served, "ask")
    assert params["context"][0]["text"].startswith("@app:ex-007 review ")


def test_the_audit_log_keeps_no_text(served):
    served.act("apps/ex-007/ask", text="an unusual sentence about ponds")
    served.act("apps/ex-007/start", task="another sentence about lakes")
    logs = [p for p in served.server.booted.paths.state_dir.rglob("*") if p.is_file()]
    written = b"".join(p.read_bytes() for p in logs if "audit" in str(p))
    assert b"job-applications.start" in written and b"ex-007" in written
    assert b"ponds" not in written and b"lakes" not in written


def test_start_preview(served):
    reply = served.post("apps/ex-007/start/preview", {"task": 'Count the "hobbies" entries'})
    assert reply.status == 200, reply.body
    found = reply.json()
    assert (found["kind"], found["host"], found["model"]) == ("claude", "", "")
    assert found["cwd"].endswith("ex-007")
    prompt = found["prompt"]
    assert prompt.startswith(
        "You are helping with the job application @app:ex-007 (Example Software, "
    )
    assert "Keep it short." in prompt and 'Task: "Count the \\"hobbies\\" entries"' in prompt
    assert not served.backend.calls or served.backend.calls[-1][0] != "start"


@pytest.mark.parametrize(
    "body", [{"kind": "Bad kind"}, {"model": "-x"}, {"task": "x" * 2001}, {"cwd": "/"}]
)
def test_start_refuses(served, body):
    assert served.post("apps/ex-007/start/preview", body).status == 400


def test_start_records_who_it_is_for(served):
    reply = served.act("apps/ex-007/start")
    assert reply.status == 200, reply.body
    agent = reply.json()["agent"]
    method, given = next(c for c in served.backend.calls if c[0] == "start")
    spec = given["spec"]
    assert spec.origin == "job-applications" and spec.refs == {"job-applications": "ex-007"}
    assert spec.actor.human and method == "start"
    assert served.client.links.of(agent["ref"]) == ["ex-007"]
    rows = {r["id"]: r for r in served.get("list").json()["apps"]}
    assert rows["ex-007"]["agent"] == agent["sid"]
    assert rows["ex-012"]["agent"] is None
    assert served.get("apps/ex-007").json()["app"]["agent"] == agent["sid"]


def test_a_failed_link_write_is_said_and_the_agent_runs(served, monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(served.client.links, "add", broken)
    reply = served.act("apps/ex-007/start")
    assert reply.status == 200, reply.body
    found = reply.json()
    assert found["agent"]["ref"] and found["link_error"].startswith("Started, but")


def test_start_without_a_folder():
    with serving(demo=False, start_kind="claude") as served:
        reply = served.post("apps/ex-007/start/preview")
        assert reply.status == 409 and reply.json()["code"] == "no_folder"
