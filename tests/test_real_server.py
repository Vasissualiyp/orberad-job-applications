"""A real server: real backend, real command-bridge with its fake program, real tmux, the fake
agent and a real `orberad mcp`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from orberad.agents import records
from orberad.testing import plugins, web

from orberad_job_applications import mcp_tool
from process_helpers import Mcp, wait_for
from test_contract import AREA, ROOT

AGENT_NEW = (sys.executable, "-P", "-m", "orberad", "new", "--json", "-k", "fake", "-C")
BASE = "/api/x/job-applications/"


@pytest.fixture
def real(bridge_tree, real_tmux_bin, request, tmp_path, monkeypatch):
    fake = request.getfixturevalue("fake_bridge")  # there only with the bridge
    fake.area("apps", AREA)
    home = plugins.home_with([ROOT, bridge_tree], tmp_path / "orberad-real")
    fake.write_config(home)
    env = {"ORBERAD_HOME": str(home)}
    monkeypatch.setenv("ORBERAD_HOME", str(home))
    (Path.home() / "applications" / "ex-007").mkdir(parents=True)
    with web.ServerProcess(env=env) as running:
        try:
            yield env, web.pair(running.url, running.pair_link), fake
        finally:
            records.context().tmux().kill_server()


def test_from_the_list_to_the_agent(real):
    env, http, fake = real

    def post(path, **body):
        reply = http.post(BASE + path, body)
        assert reply.status == 200, (path, reply.body)
        return reply.json()

    def person(path, **body):
        return post(path, confirm=True, via="click", **body)

    def row(payload, app_id):
        return next(r for r in payload["apps"] if r["id"] == app_id)

    listed = http.get(BASE + "list").json()
    assert listed["source"]["id"] == "assistant" and len(listed["apps"]) == 14
    app = http.get(BASE + "apps/ex-007").json()["app"]
    assert len(app["answers"]) == 2 and app["has_workdir"] and "workdir" not in app

    # the next step: what it would do, then doing it
    assert post("apps/ex-012/step/preview", action="improve")["preview"]
    assert person("apps/ex-012/step", action="improve") == {"done": True, "warnings": []}
    assert row(http.get(BASE + "list").json(), "ex-012")["pending"]

    noted = post("apps/ex-007/notes", tags=["own-tag"], star=2)
    assert row(noted, "ex-007")["star"] == 2 and row(noted, "ex-007")["tags"] == ["own-tag"]
    assert person("hide-cancelled")["changed"] == 1
    assert person("restore-hidden")["changed"] == 1

    shown = http.get(BASE + "apps/ex-007/files/resume.pdf?inline=1")
    assert shown.status == 200 and shown.body.startswith(b"%PDF-")
    assert shown.headers["content-disposition"].startswith("inline; ")

    preview = post("apps/ex-007/start/preview", kind="fake")
    assert preview["cwd"] == str(Path.home() / "applications" / "ex-007")
    agent = person("apps/ex-007/start", kind="fake")["agent"]

    def card():
        cards = http.get("/api/fleet").json()["cards"]
        return next((c for c in cards if c["ref"] == agent["ref"]), None)

    assert wait_for(card)["refs"] == {"job-applications": "ex-007"}
    assert row(http.get(BASE + "list").json(), "ex-007")["agent"] == agent["sid"]

    mcp = Mcp(env, agent["ref"].split("/", 1)[1])
    try:
        own = mcp.read()["application"]
        assert own["id"] == "ex-007" and own["company"] == "Example Software"
        assert not {"answers", "why", "events", "notes", "copy", "tags", "star"} & set(own)
        assert mcp.read(query="@app:ex-012") == {"error": mcp_tool.REFUSAL}
        assert mcp.read(query="nope") == {"error": mcp_tool.REFUSAL}
        assert mcp.read(query="Demo") == {"error": mcp_tool.REFUSAL}

        sent = http.post(
            f"/api/agents/{agent['ref']}/send",
            {"text": "Compare with @app:ex-012", "via": "click"},
        )
        assert sent.status == 200, sent.body
        wait_for(lambda: "application" in mcp.read(query="ex-012"))
    finally:
        mcp.close()
    _forged_start(env, agent["ref"])
    assert [c for c in fake.calls() if c["verb"] == "apps.step"]


def _new_by_an_agent(env: dict, by: str, *words: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [*AGENT_NEW, *words, "hi"],
        env={**os.environ, **env, "ORBERAD_AGENT": by.split("/", 1)[1]},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _forged_start(env, by):
    """Core refuses an agent a helper with our labels. Written into its record, as any process
    of the account can, they name an application nobody gave it."""
    forged = ("--origin", "job-applications", "--ref", "job-applications=ex-009")
    done = _new_by_an_agent(env, by, str(Path.home()), *forged)
    assert done.returncode == 3 and "origin 'job-applications'" in done.stderr, done.stderr
    done = _new_by_an_agent(env, by, str(Path.home()))
    assert done.returncode == 0, done.stderr
    helper = json.loads(done.stdout)["card"]
    labels = {"origin": "job-applications", "refs": {"job-applications": "ex-009"}}
    records.context().store.set_fields(helper["key"], labels, source="test")
    mcp = Mcp(env, helper["ref"].split("/", 1)[1])
    try:
        assert mcp.read() == {"error": mcp_tool.REFUSAL}
        assert mcp.read(query="@app:ex-009") == {"error": mcp_tool.REFUSAL}
    finally:
        mcp.close()
