"""Browser tests: a real server process (fixture backend) with the plugin in `[plugins] paths`,
the invented data of the demo source, and a page whose clock stands at that data's "now"."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from agentctl_core.testing import browser

pytest.importorskip("playwright.sync_api")

sys.path.insert(0, str(Path(__file__).parent))  # for `ui` and `support`

import ui
from support import serving


def pytest_collection_modifyitems(items):
    here = Path(__file__).parent
    for item in items:
        if here in item.path.parents:
            item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="module", autouse=True)
def one_browser():
    """One browser a module; a test may then open a second page beside the first."""
    with browser.shared_browsers():
        yield


@pytest.fixture
def server(tmp_path, monkeypatch):
    with serving(tmp_path, monkeypatch) as running:
        yield running


@pytest.fixture
def desktop(server):
    with ui.opened(server, ui.DESKTOP) as page:
        yield page


@pytest.fixture
def phone(server):
    with ui.opened(server, ui.PHONE) as page:
        yield page
