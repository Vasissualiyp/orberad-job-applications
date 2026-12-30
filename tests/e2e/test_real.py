"""The page on a real server: real backend, the real command-bridge with its fake program, real
tmux and the fake agent. From the list to a confirmed step and to a started agent."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import ui
from agentctl_core.agents import records
from agentctl_core.testing import browser, plugins, web
from playwright.sync_api import expect
from support import ROOT

sys.path.insert(0, str(ROOT / "tests"))  # for the stand-in of the assistant's `apps` area
from test_contract import AREA


class _Real:
    def __init__(self, running) -> None:
        self.url = running.url
        self.http = web.pair(running.url, running.pair_link)

    def link(self) -> str:
        return self.http.post("/api/pair", {"via": "click"}).json()["link"]


@pytest.fixture
def real(bridge_tree, real_tmux_bin, request, tmp_path, monkeypatch):
    fake = request.getfixturevalue("fake_bridge")  # there only with the bridge
    fake.area("apps", AREA)
    home = plugins.home_with([ROOT, bridge_tree], tmp_path / "actl-real")
    fake.write_config(home)
    monkeypatch.setenv("ACTL_HOME", str(home))
    (Path.home() / "applications" / "ex-007").mkdir(parents=True)
    with web.ServerProcess(env={"ACTL_HOME": str(home)}) as running:
        try:
            yield _Real(running), fake
        finally:
            records.context().tmux().kill_server()


def test_a_step_and_an_agent_from_the_page(real):
    server, fake = real
    # no fixed clock here: the server and the page live in the same time
    with browser.browser_page(viewport=ui.DESKTOP, color_scheme="light") as page:
        watch = browser.watch_console(page)
        browser.paired_page(server, page, server.link())
        ui.apps(page, server)
        expect(ui.items(page).filter(has_text="Example Software")).to_have_count(1)
        ui.detail(page, "ex-012").get_by_test_id("ja-action-improve").click()
        expect(page.get_by_test_id("ja-confirm-preview")).to_contain_text("Demo Robotics")
        page.get_by_test_id("ja-confirm-go").click()
        expect(page.get_by_test_id("ja-pending")).to_contain_text("Demo Robotics")
        assert [c for c in fake.calls() if c["verb"] == "apps.step"]

        page.keyboard.press("Escape")  # the detail came back after the step
        sheet = ui.detail(page, "ex-007")
        sheet.get_by_test_id("ja-ask").click()
        page.get_by_test_id("ja-ask-text").fill("Which file is still to be written?")
        page.get_by_test_id("ja-ask-send").click()
        ui.toast(page, "Sent to your assistant")
        assert [c for c in fake.calls() if c["verb"] == "ask"]
        page.keyboard.press("Escape")
        expect(page.locator("dialog[open]")).to_have_count(0)

        ui.detail(page, "ex-007").get_by_test_id("ja-start").click()
        page.get_by_test_id("ja-start-kind").select_option("fake")
        page.get_by_test_id("ja-start-go").click()
        page.wait_for_url("**/app/agents/**")
        ui.apps(page, server)
        expect(ui.item(page, "ex-007").get_by_test_id("ja-agent")).to_be_visible()
        browser.assert_clean(watch)
