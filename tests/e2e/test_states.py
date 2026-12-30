"""No source, a failing source, an old answer, and text of the source that looks like markup."""

from __future__ import annotations

import ui
from playwright.sync_api import expect
from support import serving

UPSTREAM = ("502", "Bad Gateway")  # the browser logs the refused answer


def test_no_source_is_one_hint_about_the_config_file(tmp_path, monkeypatch):
    with (
        serving(tmp_path, monkeypatch, source="auto", contrib="") as server,
        ui.opened(server, ui.PHONE) as page,
    ):
        ui.go(page, server)
        hint = page.get_by_test_id("ja-error")
        expect(hint).to_contain_text("config.toml")
        expect(hint).not_to_contain_text("Settings")
        expect(page.get_by_test_id("ja-filters")).to_be_hidden()
        # only the quiet line: nothing to switch to, nothing to refresh
        for test in ("ja-tab-list", "ja-tab-charts", "ja-refresh"):
            expect(page.get_by_test_id(test)).to_be_hidden()
        expect(page.get_by_role("button", name="Try again")).to_have_count(0)
        ui.no_sideways_scroll(page)
        ui.shot(page, "phone-light-no-source")


def test_an_assistant_without_the_area_says_so(tmp_path, monkeypatch):
    with serving(tmp_path, monkeypatch, source="flaky") as server:
        server.fail("list:unsupported")
        with ui.opened(server, ui.DESKTOP) as page:
            ui.go(page, server)
            expect(page.get_by_test_id("ja-error")).to_have_text(
                "Your assistant does not offer job applications (area apps)."
            )
            for test in ("ja-tab-charts", "ja-refresh", "ja-summary"):
                expect(page.get_by_test_id(test)).to_be_hidden()
            server.fail("")
            page.get_by_role("button", name="Try again").click()
            expect(ui.items(page)).to_have_count(6)
            expect(page.get_by_test_id("ja-refresh")).to_be_visible()


def test_an_older_answer_is_shown_as_old_and_none_as_unavailable(tmp_path, monkeypatch):
    with serving(tmp_path, monkeypatch, source="flaky") as server:
        server.fail("list:upstream")
        with ui.opened(server, ui.DESKTOP) as page:
            ui.go(page, server)
            expect(page.get_by_test_id("ja-error")).to_have_text(
                "Applications are unavailable right now."
            )
            ui.shot(page, "desktop-light-unavailable")
            server.fail("")
            page.get_by_role("button", name="Try again").click()
            expect(ui.items(page)).to_have_count(6)
            server.fail("list:upstream")
            page.get_by_test_id("ja-refresh").click()
            expect(page.get_by_test_id("ja-stale")).to_contain_text("Out of date since")
            expect(ui.items(page)).to_have_count(6)
            ui.shot(page, "desktop-light-stale")


def test_a_failed_detail_is_not_an_empty_one(tmp_path, monkeypatch):
    with serving(tmp_path, monkeypatch, source="flaky") as server:
        server.fail("show:upstream")
        with ui.opened(server, ui.DESKTOP, allow=UPSTREAM) as page:
            ui.apps(page, server)
            ui.item(page, "ex-007").locator(".ja-co").click()
            sheet = page.get_by_test_id("ja-detail")
            expect(sheet).to_contain_text("Cannot load it")
            expect(sheet).not_to_contain_text("No materials yet.")
            server.fail("")
            sheet.get_by_role("button", name="Try again").click()
            expect(sheet.get_by_test_id("ja-answer")).to_have_count(2)


def test_text_of_the_source_is_text(desktop, server):
    ui.apps(desktop, server)
    hostile = ui.item(desktop, "ex-010")
    expect(hostile).to_contain_text("<b>Example & Sons</b>")
    expect(hostile).to_contain_text("<script>alert(1)</script>")
    assert desktop.locator(".ja-page script, .ja-page b:not(.ja-co):has-text('Sons')").count() == 0
    sheet = ui.detail(desktop, "ex-010")
    expect(sheet).to_contain_text("<b>Example & Sons</b>")
    expect(sheet.get_by_test_id("ja-posting")).to_have_count(0)  # javascript: is not a link
