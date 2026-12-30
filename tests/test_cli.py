"""`orberad job-applications`, over the real command-bridge and its fake program."""

from __future__ import annotations

import json
import stat

import pytest
from orberad.testing import plugins

from process_helpers import orberad
from test_contract import AREA, ROOT


@pytest.fixture
def env(bridge_tree, request, tmp_path):
    fake = request.getfixturevalue("fake_bridge")  # there only with the bridge
    fake.area("apps", AREA)
    home = plugins.home_with([ROOT, bridge_tree], tmp_path / "orberad-cli")
    fake.write_config(home)
    return {"ORBERAD_HOME": str(home)}


def _run(env, *args):
    return orberad(env, "job-applications", *args)


def test_ls_and_show(env):
    done = _run(env, "ls", "--json")
    assert done.returncode == 0, done.stderr
    view = json.loads(done.stdout)
    assert len(view["apps"]) == 14 and view["source"]["id"] == "assistant"
    text = _run(env, "ls", "--scope", "review").stdout
    assert "Example Software" in text and "due " in text
    shown = json.loads(_run(env, "show", "ex-007", "--json").stdout)
    assert shown["app"]["id"] == "ex-007" and shown["app"]["answers"]
    assert "Data Steward" in _run(env, "show", "ex-007").stdout


def test_get_writes_a_private_file(env, tmp_path):
    target = tmp_path / "resume.pdf"
    target.write_text("old")
    target.chmod(0o644)
    done = _run(env, "get", "ex-007", "resume.pdf", "-o", str(target), "--json")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["name"] == "alice-resume.pdf"
    assert target.read_bytes().startswith(b"%PDF-")
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    piped = _run(env, "get", "ex-007", "answers.md")
    assert piped.returncode == 0 and "Motivation" in piped.stdout


def test_sources_and_exit_codes(env):
    found = json.loads(_run(env, "sources", "--json").stdout)["sources"]
    assert found == [
        {"id": "assistant", "label": "Your assistant", "available": True, "chosen": True}
    ]
    assert _run(env, "show", "nope").returncode == 4
    assert _run(env, "show", "a b").returncode == 2
    assert _run(env, "get", "ex-007", "nope").returncode == 4
    assert _run(env, "nonsense").returncode == 2


def test_every_verb_is_refused_inside_an_agent(env):
    for args in (("ls",), ("show", "ex-007"), ("get", "ex-007", "answers.md"), ("sources",)):
        done = orberad({**env, "ORBERAD_AGENT": "fake-somebody"}, "job-applications", *args)
        assert done.returncode == 3, args
        assert "Example" not in done.stdout + done.stderr
