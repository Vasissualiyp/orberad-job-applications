"""What another plugin adds to the page appears and runs; one of its parts that throws is left
out."""

from __future__ import annotations

import ui
from playwright.sync_api import expect
from support import CONTRIB, serving


def test_a_chip_a_button_and_a_section_of_another_plugin(tmp_path, monkeypatch):
    with (
        serving(tmp_path, monkeypatch, contrib=f"{CONTRIB},ext_sample:SAMPLE") as server,
        ui.opened(server, ui.DESKTOP) as page,
    ):
        ui.apps(page, server)
        expect(ui.item(page, "ex-007")).to_contain_text("sample chip")
        sheet = ui.detail(page, "ex-007")
        expect(sheet).to_contain_text("section of Example Software")
        expect(sheet).not_to_contain_text("Broken section")
        sheet.get_by_test_id("ja-ext-sample").click()
        ui.toast(page, "sample ran for Example Software")
