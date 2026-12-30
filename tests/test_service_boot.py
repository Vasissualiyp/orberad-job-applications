"""Core boots the plugin and offers its service."""

from __future__ import annotations

from pathlib import Path

import pytest

import standin_bridge
from helpers import boot, plugin_contributors
from orberad_job_applications import service, stages
from orberad_job_applications.errors import TrackerError
from orberad_job_applications.sources import SOURCES_POINT
from orberad_job_applications.testing import DEMO


class OldBridge(standin_bridge.Contributor):
    """The bridge before `fetch` took a caller."""

    def register(self, api):
        client = standin_bridge.StandinClient(api.clock)
        api.services.provide("command-bridge.client", client, version="1.0")


def _client(booted):
    return booted.services.require(service.CLIENT_SERVICE, ">=1,<2")


def _status(booted):
    return {e.owner: e.status for e in booted.report}


def test_boots_with_the_bridge(tmp_path):
    booted = boot(tmp_path, extra=plugin_contributors())
    assert _status(booted)["job-applications"] == "ok"
    assert booted.services.version(service.CLIENT_SERVICE) == "1.0"
    assert booted.points.get("core.settings", "job-applications server") is not None
    client = _client(booted)
    assert client.available()
    assert len(client.rows()) == 0  # nothing cached yet
    assert len(client.rows(cached_only=False)) == 16
    assert len(client.rows()) == 16
    app = client.get("ex-007")
    assert len(app["answers"]) == 2 and client.is_live(app)
    assert client.order("applied") == client.APPLIED == 4
    assert client.STATUSES[0] == "new" and len(client.STATUSES) == len(stages.STATUSES)
    assert [f["key"] for f in client.files("ex-007", roles=("resume", "letter"))] == [
        "resume.pdf",
        "letter.pdf",
    ]
    fh, size, name = client.open_file("ex-007", "resume.pdf")
    with fh:
        data = fh.read()
    assert data.startswith(b"%PDF-") and len(data) == size and name.endswith(".pdf")
    assert client.step("ex-012", "improve", dry_run=True)["preview"]
    assert client.ask("ex-007", "hello") == {"sent": True}


def test_loading_writes_no_notes(tmp_path):
    booted = boot(tmp_path, extra=plugin_contributors())
    _client(booted).rows(cached_only=False)
    assert not (booted.paths.plugin_state_dir / "job-applications").exists()


def test_without_a_bridge(tmp_path):
    booted = boot(tmp_path, extra=plugin_contributors(bridge="none"))
    assert _status(booted)["job-applications"] == "ok"
    client = _client(booted)
    assert not client.available()
    assert client.tracker.view()["error"]["code"] == "not_configured"


def test_an_older_bridge_is_named_as_the_reason(tmp_path):
    booted = boot(tmp_path, extra=[OldBridge(), *plugin_contributors(bridge="none")])
    client = _client(booted)
    view = client.tracker.view()
    assert not client.available() and view["source"] is None and view["apps"] == []
    assert view["error"]["code"] == "not_configured"
    assert "orberad plugin update command-bridge" in view["error"]["text"]
    with pytest.raises(TrackerError) as caught:
        client.get("ex-007")
    assert "command-bridge plugin is too old" in caught.value.message


def test_an_older_bridge_does_not_stand_before_another_source(tmp_path):
    booted = boot(tmp_path, extra=[OldBridge(), *plugin_contributors(bridge="none"), DEMO])
    assert _client(booted).tracker.source().id == "demo"


def test_disabled_bridge_is_fine(tmp_path):
    config = '[plugins]\ndisabled = ["command-bridge"]\n'
    booted = boot(tmp_path, extra=plugin_contributors(), config=config)
    assert _status(booted)["job-applications"] == "ok"
    assert not _client(booted).available()


def test_a_contributed_source_and_workdir(tmp_path):
    booted = boot(tmp_path, extra=[*plugin_contributors(bridge="none"), DEMO])
    client = _client(booted)
    assert client.tracker.source().id == "demo"
    assert [s.id for s in booted.points.items(SOURCES_POINT)] == ["demo"]
    folder = client.workdir("ex-007")
    assert isinstance(folder, Path) and folder.is_dir() and folder.name == "ex-007"


def test_workdir_must_exist(tmp_path):
    client = _client(boot(tmp_path, extra=plugin_contributors()))
    assert client.workdir("ex-007") is None


def test_settings_come_from_the_plugin_section(tmp_path):
    config = "[plugins.job-applications]\nqueue = 1\nagent_tools = true\nfile_max_mb = 0\n"
    booted = boot(tmp_path, extra=plugin_contributors(), config=config)
    client = _client(booted)
    found = client.settings()
    assert found.queue == 1 and found.agent_tools and found.file_max_mb == 25
    assert len(client.tracker.view()["queue"]) == 1


def test_agent_tools_is_off_unless_the_config_file_says_so(tmp_path):
    paths_config = "[plugins.job-applications]\nqueue = 1\n"
    booted = boot(tmp_path, extra=plugin_contributors(), config=paths_config)
    # A change made through the web settings cannot turn it on.
    settings = booted.paths.state_dir / "settings.json"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(
        '{"v": 1, "rev": 1, "items": {"job-applications": {"agent_tools": true, "queue": 2}}}'
    )
    found = _client(boot(tmp_path, extra=plugin_contributors(), config=paths_config)).settings()
    assert found.queue == 2 and not found.agent_tools
