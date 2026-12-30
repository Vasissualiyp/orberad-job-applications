"""The command line over the demo source, as the README shows it."""

from __future__ import annotations

from agentctl_core.testing import plugins

from process_helpers import actl
from test_contract import ROOT


def test_the_demo_source_lists_and_downloads(tmp_path):
    home = plugins.home_with(ROOT, tmp_path / "actl-smoke")
    (home / "config" / "config.toml").write_text('[plugins.job-applications]\nsource = "demo"\n')
    env = {"ACTL_HOME": str(home), "ACTL_CONTRIB": "actl_job_applications.testing:DEMO"}
    listed = actl(env, "job-applications", "ls", "--scope", "all")
    assert listed.returncode == 0, listed.stderr
    assert "Example Software" in listed.stdout and "ex-007" in listed.stdout
    target = tmp_path / "resume.pdf"
    got = actl(env, "job-applications", "get", "ex-007", "resume.pdf", "-o", str(target))
    assert got.returncode == 0, got.stderr
    assert target.read_bytes().startswith(b"%PDF-")
