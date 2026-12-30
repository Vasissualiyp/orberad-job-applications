"""Shared by all tests: core's isolation and where the command-bridge plugin is. A fresh clone needs
core (with its dev extra) and no PYTHONPATH."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _checkout() -> Path | None:
    """The command-bridge checkout ORBERAD_BRIDGE names, else the one beside this clone."""
    named = os.environ.get("ORBERAD_BRIDGE") or ROOT.parent / "orberad-command-bridge"
    path = Path(named).expanduser().resolve()
    return path if (path / "src").is_dir() else None


BRIDGE = _checkout()
NO_BRIDGE = (
    "This test needs the command-bridge plugin: clone orberad-command-bridge beside this clone, "
    "or set ORBERAD_BRIDGE."
)
sys.path[:0] = [str(tree / "src") for tree in (ROOT, BRIDGE) if tree]

pytest_plugins = ["orberad.testing.isolation"]

if BRIDGE:
    from orberad_command_bridge.testing.pytest_plugin import fake_bridge  # noqa: F401


@pytest.fixture
def bridge_tree() -> Path:
    if BRIDGE is None:
        pytest.skip(NO_BRIDGE)
    return BRIDGE


@pytest.fixture(autouse=True)
def own_records(monkeypatch):
    """Core keeps the records context of the first ORBERAD_HOME it saw; each test has its own."""
    from orberad.agents import records

    monkeypatch.setattr(records, "_current", None)
