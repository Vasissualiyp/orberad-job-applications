"""What core's plugin check says, what the plugin registers, the real command-bridge with its fake
program, and the settings the web may not change."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from orberad.testing import plugins, web

from orberad_job_applications import sources
from orberad_job_applications.settings import SCHEMA

ROOT = Path(__file__).resolve().parents[1]
ID = "job-applications"
AREA = "orberad_job_applications.testing.area"
FILE_ONLY = {
    "source": "demo",
    "start_host": "box2",
    "start_kind": "fake",
    "start_model": "large",
    "prompt_preamble": "Be brief.",
}


def test_the_manifest_and_the_tree():
    assert plugins.contract(ROOT) == []


def boot(tmp_path, config="", *, trees=(ROOT,)):
    home = plugins.home_with(list(trees), tmp_path / "boot")
    if config:
        (home / "config" / "config.toml").write_text(config)
    return plugins.boot_with(list(trees), home=home)


def _ours(points, name, attribute="name"):
    found = [str(getattr(item, attribute)) for item in points.items(name)]
    return [value for value in found if ID in value]


def test_what_is_registered(tmp_path):
    booted = boot(tmp_path)
    assert {e.id: e.status for e in booted.report}[ID] == "ok", booted.report
    points = booted.points
    assert booted.services.version("job-applications.client") == "1.0"
    assert points.items(sources.SOURCES_POINT) == ()
    routes = [r for r in points.items("core.routes") if r.path.startswith(f"/api/x/{ID}/")]
    assert len(routes) == 17 and all(r.policy.role == "owner" for r in routes)
    human = {r.path.removeprefix(f"/api/x/{ID}/") for r in routes if r.policy.human}
    assert human == {
        "apps/{id}/step",
        "batch",
        "apps/{id}/ask",
        "apps/{id}/start",
        "hide-cancelled",
        "restore-hidden",
    }
    assert [c.inside_agent for c in points.items("core.cli") if c.name == ID] == ["refuse"]
    assert "app" in [r.prefix for r in points.items("core.refs")]
    (assets,) = [a for a in points.items("core.assets") if a.owner == ID]
    assert (assets.entries, assets.css) == (("entry.js",), ("apps.css",))
    assert all((Path(assets.directory) / f).is_file() for f in (*assets.entries, *assets.css))
    assert _ours(points, "core.mcp_tools") == [f"{ID}_read"]
    assert points.get("core.settings", f"{ID} server") is not None


def test_disabled(tmp_path):
    booted = boot(tmp_path, f'[plugins]\ndisabled = ["{ID}"]\n')
    assert not _ours(booted.points, "core.mcp_tools")
    assert booted.services.get("job-applications.client") is None


def test_with_the_real_bridge(tmp_path, bridge_tree, request):
    fake = request.getfixturevalue("fake_bridge")
    fake.area("apps", AREA)
    booted = boot(tmp_path, fake.config_toml(), trees=(ROOT, bridge_tree))
    status = {e.id: e.status for e in booted.report}
    assert status[ID] == "ok" and status["command-bridge"] == "ok", booted.report
    client = booted.services.require("job-applications.client")
    view = client.tracker.view()
    assert view["source"] == {"id": "assistant", "label": "Your assistant"}
    assert view["error"] is None and view["features"] == ["ask", "batches", "files", "steps"]
    assert len(client.rows()) == 16
    assert len(client.get("ex-007")["answers"]) == 2
    fh, size, name = client.open_file("ex-007", "resume.pdf")
    with fh:
        assert fh.read().startswith(b"%PDF-") and name == "alice-resume.pdf" and size
    assert client.step("ex-012", "improve", dry_run=True)["preview"]
    assert client.step("ex-012", "improve") == {"done": True, "warnings": []}
    assert client.tracker.batch("draft", 2, dry_run=True)["preview"]
    assert client.ask("ex-007", "hello") == {"sent": True}
    # The bridge's own record names who asked, for every run.
    runs = [
        json.loads(line)
        for path in booted.paths.state_dir.rglob("*")
        if path.is_file()
        for line in path.read_text(errors="replace").splitlines()
        if line.startswith('{"ts"') and '"verb"' in line and '"caller"' in line
    ]
    # The bridge's fetch() takes no caller, so a file is the one run without it.
    asked = [r for r in runs if r["verb"].startswith(("apps.", "ask")) and r["verb"] != "apps.file"]
    assert {r["caller"] for r in asked} == {ID}
    calls = fake.calls()
    ask = next(c for c in calls if c["verb"] == "ask")["request"]["params"]
    assert ask["context"][0]["label"].startswith("@app:ex-007 ") and ask["detach"]
    fake.mode("apps.list", "fail:upstream")
    stale = client.tracker.view(fresh=True)
    assert stale["stale"]["error"] == "upstream" and stale["apps"]


@pytest.mark.parametrize("args", [("--fixture",), ()], ids=["fixture", "real"])
def test_the_web_refuses_every_file_only_setting(tmp_path, args):
    """What names a source or a machine, or says how agents are started, is the config file's
    alone; what lets agents read everything is not in the page at all."""
    held = SCHEMA["properties"]
    assert {k for k, r in held.items() if r.get("x-file-only")} == set(FILE_ONLY)
    assert "agent_tools" not in held
    assert all(r.get("x-restart") for k, r in held.items() if k not in FILE_ONLY)
    home = plugins.home_with(ROOT, tmp_path / "settings")
    with web.ServerProcess(*args, env={"ORBERAD_HOME": str(home)}) as server:
        http = web.pair(server.url, server.pair_link)

        def save(values: dict) -> int:
            body = {"via": "click", "owner": ID, "values": values}
            return http.post("/api/settings", body).status

        for key, value in {**FILE_ONLY, "agent_tools": True}.items():
            assert save({key: value}) == 400, key
        assert save({"queue": 7}) == 200
        assert http.get("/api/settings").json()["values"][ID] == {"queue": 7}
