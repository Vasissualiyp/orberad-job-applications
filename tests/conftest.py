"""Shared by all tests: core's isolation and where the command-bridge plugin is. A fresh clone needs
core (with its dev extra) and no PYTHONPATH."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _checkout() -> Path | None:
    """The command-bridge checkout ACTL_BRIDGE names, else the one beside this clone."""
    named = os.environ.get("ACTL_BRIDGE") or ROOT.parent / "actl-command-bridge"
    path = Path(named).expanduser().resolve()
    return path if (path / "src").is_dir() else None


BRIDGE = _checkout()
NO_BRIDGE = (
    "This test needs the command-bridge plugin: clone actl-command-bridge beside this clone, "
    "or set ACTL_BRIDGE."
)
sys.path[:0] = [str(tree / "src") for tree in (ROOT, BRIDGE) if tree]

pytest_plugins = ["agentctl_core.testing.isolation"]

if BRIDGE:
    from actl_command_bridge.testing.pytest_plugin import fake_bridge  # noqa: F401


@pytest.fixture
def bridge_tree() -> Path:
    if BRIDGE is None:
        pytest.skip(NO_BRIDGE)
    return BRIDGE


@pytest.fixture(autouse=True)
def own_records(monkeypatch):
    """Core keeps the records context of the first ACTL_HOME it saw; each test has its own."""
    from agentctl_core.agents import records

    monkeypatch.setattr(records, "_current", None)
