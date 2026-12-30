"""The list on a wide screen: what the old page's tests checked, on invented data: the section and
`g b`, the table, the chips, the search, the sort, the detail and its files, tags and stars, and
the charts."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import ui
from playwright.sync_api import expect

from orberad_job_applications.testing import dataset

ACTIVE = ["ex-007", "ex-012", "ex-009", "ex-002", "ex-008", "ex-010"]  # by priority


def test_the_page_opens_with_g_b(desktop, server):
    desktop.goto(server.url.rstrip("/") + "/app/agents")
    expect(desktop.locator(".rail")).to_be_visible()
    desktop.locator("body").press("g")
    desktop.locator("body").press("b")
    expect(desktop.get_by_test_id("ja-page")).to_be_visible()
    expect(ui.items(desktop)).to_have_count(6)


def test_the_active_scope_lists_open_applications_best_first(desktop, server):
    ui.apps(desktop, server)
    assert ui.ids(desktop) == ACTIVE
    expect(desktop.get_by_test_id("ja-summary")).to_contain_text("to review 4")
    expect(desktop.get_by_test_id("ja-asof")).to_contain_text("09:00")
    expect(desktop.get_by_test_id("ja-queue")).to_contain_text("(2)")
    ui.shot(desktop, "desktop-light-list")


def test_a_stage_chip_is_shown_only_or_hidden(desktop, server):
    ui.apps(desktop, server)
    chip = desktop.get_by_test_id("ja-chip-review")
    for state, count in (("2", 4), ("3", 2), ("1", 6)):
        chip.click()
        expect(chip).to_have_attribute("data-state", state)
        expect(ui.items(desktop)).to_have_count(count)
    chip.click()
    assert "st=review" in desktop.url


def test_the_search_keeps_the_focus_and_every_letter(desktop, server):
    ui.apps(desktop, server)
    box = desktop.get_by_test_id("ja-search")
    box.click()
    for letter in "robot":
        desktop.keyboard.type(letter)
        desktop.clock.run_for(350)  # past the debounce: each letter repaints the table
    expect(ui.items(desktop)).to_have_count(1)
    expect(box).to_have_value("robot")
    expect(box).to_be_focused()
    desktop.reload()
    expect(ui.items(desktop)).to_have_count(1)
    expect(desktop.get_by_test_id("ja-search")).to_have_value("robot")


def test_the_queue_scope_and_the_fold(desktop, server):
    ui.apps(desktop, server)
    desktop.get_by_test_id("ja-queue").click()
    expect(ui.item(desktop, "q-101")).to_be_visible()
    desktop.get_by_test_id("ja-scope").select_option("queue")
    expect(ui.items(desktop)).to_have_count(3)
    expect(desktop.get_by_test_id("ja-queue")).to_have_count(0)


def test_a_header_sorts_by_due_with_empty_dates_last(desktop, server):
    ui.apps(desktop, server)
    header = desktop.get_by_test_id("ja-sort-days_left")
    header.click()
    expect(ui.items(desktop).first).to_have_attribute("data-id", "ex-009")
    assert ui.ids(desktop)[-2:] == ["ex-012", "ex-010"]
    header.click()
    expect(ui.items(desktop).first).to_have_attribute("data-id", "ex-002")
    assert ui.ids(desktop)[-2:] == ["ex-012", "ex-010"]
    assert "sort=-days_left" in desktop.url


def test_the_keys_move_and_open(desktop, server):
    ui.apps(desktop, server)
    desktop.get_by_test_id("ja-page").focus()
    desktop.keyboard.press("j")
    desktop.keyboard.press("j")
    expect(ui.item(desktop, "ex-012")).to_be_focused()
    desktop.keyboard.press("Enter")
    expect(desktop.get_by_test_id("ja-detail")).to_be_visible()
    desktop.keyboard.press("Escape")
    expect(desktop.get_by_test_id("ja-detail")).to_have_count(0)
    desktop.keyboard.press("/")
    expect(desktop.get_by_test_id("ja-search")).to_be_focused()
    desktop.get_by_test_id("ja-search").blur()
    desktop.keyboard.press("c")
    expect(desktop.get_by_test_id("ja-charts")).to_be_visible()


def test_the_detail_opens_from_a_row_and_from_a_link(server):
    with ui.opened(server, ui.DESKTOP, allow=("404 \\(Not Found\\)",)) as desktop:
        _open_and_close(desktop, server)


def _open_and_close(desktop, server):
    ui.apps(desktop, server)
    sheet = ui.detail(desktop, "ex-007")
    expect(sheet).to_contain_text("What would you like to learn here?")
    expect(sheet).to_contain_text("rank #1")
    expect(sheet.get_by_test_id("ja-download")).to_have_count(4)
    assert "id=ex-007" in desktop.url
    ui.shot(desktop, "desktop-light-detail")
    desktop.keyboard.press("Escape")
    expect(sheet).to_have_count(0)
    assert "id=" not in desktop.url
    ui.go(desktop, server, "?id=ex-012")
    expect(ui.detail(desktop)).to_contain_text("Controls Engineer")
    ui.go(desktop, server, "?id=ex-999")
    expect(desktop.get_by_test_id("ja-detail")).to_contain_text("No such application.")


def test_files_download_preview_and_zip(desktop, server):
    ui.apps(desktop, server, "?id=ex-007")
    sheet = ui.detail(desktop)
    resume = sheet.locator('.ja-file[data-key="resume.pdf"]')
    with desktop.expect_download() as got:
        resume.get_by_test_id("ja-download").click()
    data, name, _ = dataset.file_bytes("ex-007", "resume.pdf")
    assert got.value.suggested_filename == name
    assert Path(got.value.path()).read_bytes() == data
    link = resume.get_by_test_id("ja-preview")
    expect(link).to_have_attribute("target", "_blank")
    reply = desktop.context.request.get(server.url.rstrip("/") + link.get_attribute("href"))
    assert reply.headers["content-type"] == "application/pdf"
    assert reply.headers["content-disposition"].startswith("inline")
    assert reply.body() == data
    with desktop.context.expect_page() as popup:
        link.click()
    popup.value.close()
    with desktop.expect_download() as packet:
        sheet.get_by_test_id("ja-packet").click()
    assert packet.value.suggested_filename.endswith("_application.zip")
    sheet.locator('.ja-file[data-key="answers.md"]').get_by_test_id("ja-preview").click()
    text = desktop.get_by_test_id("ja-text-preview")
    expect(text).to_contain_text("Start date: 2030-05-01")
    text.get_by_role("button", name="Back to the application").click()
    expect(ui.detail(desktop)).to_be_visible()


def test_an_answer_and_the_token_are_copied(desktop, server):
    desktop.context.grant_permissions(["clipboard-read", "clipboard-write"])
    ui.apps(desktop, server, "?id=ex-007")
    sheet = ui.detail(desktop)
    sheet.get_by_test_id("ja-answer").first.get_by_test_id("ja-copy").click()
    ui.toast(desktop, "Copied")
    assert desktop.evaluate("navigator.clipboard.readText()").startswith("How data tools")
    sheet.get_by_test_id("ja-copy-token").click()
    desktop.wait_for_function("navigator.clipboard.readText().then((t) => t === '@app:ex-007')")


def test_no_materials_is_said(desktop, server):
    ui.apps(desktop, server, "?scope=queue&id=ex-005")
    expect(ui.detail(desktop)).to_contain_text("No materials yet.")


def test_a_tag_and_a_star_persist_across_a_reload(desktop, server):
    ui.apps(desktop, server)
    sheet = ui.detail(desktop, "ex-007")
    box = sheet.get_by_test_id("ja-tag-input")
    box.fill("Own-Tag")
    box.press("Enter")
    expect(sheet.locator(".ja-tagrow")).to_contain_text("own-tag")
    sheet.get_by_test_id("ja-star-2").click()
    expect(sheet.get_by_test_id("ja-star-2")).to_have_attribute("aria-pressed", "true")
    desktop.reload()
    expect(ui.item(desktop, "ex-007")).to_contain_text("own-tag")
    expect(ui.item(desktop, "ex-007")).to_contain_text("★★")


def test_a_tag_added_while_another_device_changed_the_notes_is_reapplied(server):
    with ui.opened(server, ui.DESKTOP, allow=("409 \\(Conflict\\)",)) as desktop:
        _tag_over_a_change(desktop, server)


def _tag_over_a_change(desktop, server):
    ui.apps(desktop, server)
    sheet = ui.detail(desktop, "ex-007")
    server.post("apps/ex-012/notes", {"tags": ["weekend-read"]})  # another device wrote first
    box = sheet.get_by_test_id("ja-tag-input")
    box.fill("from-tablet")
    box.press("Enter")
    ui.toast(desktop, "Changed elsewhere, reapplied")
    expect(sheet.locator(".ja-tagrow")).to_contain_text("from-tablet")
    assert server.row("ex-007")["tags"] == ["from-tablet"]
    assert server.row("ex-012")["tags"] == ["weekend-read"]


def test_the_charts_draw_the_activity_the_funnel_and_the_mixes(desktop, server):
    ui.go(desktop, server, "?tab=charts")
    box = desktop.get_by_test_id("ja-charts")
    expect(box.locator("svg")).to_have_count(4)
    expect(box.locator("section").nth(0).locator("tbody tr")).to_have_count(12)
    expect(box.locator("section").nth(1).locator("rect")).to_have_count(7)
    expect(box.locator("rect.ja-cur").first).to_be_attached()
    expect(desktop.get_by_test_id("ja-duesoon")).to_contain_text("Example Software")
    ui.no_sideways_scroll(desktop)
    ui.shot(desktop, "desktop-light-charts")
    desktop.get_by_test_id("ja-unit-day").click()
    expect(box.locator("section").nth(0).locator("tbody tr")).to_have_count(30)


@pytest.mark.parametrize("press", ["segment", "legend"])
def test_a_stage_of_the_chart_filters_the_list(desktop, server, press):
    ui.go(desktop, server, "?tab=charts")
    box = desktop.get_by_test_id("ja-charts")
    if press == "segment":
        box.locator('rect[data-key="review"]').click()
    else:
        box.get_by_role("button", name=re.compile("to review")).click()
    expect(ui.items(desktop)).to_have_count(4)
    assert "st=review" in desktop.url and "tab=charts" not in desktop.url


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_pictures_of_the_desktop(server, theme):
    with ui.opened(server, ui.DESKTOP, theme) as page:
        ui.apps(page, server)
        ui.no_sideways_scroll(page)
        ui.shot(page, f"desktop-{theme}-list")
        ui.detail(page, "ex-007")
        ui.shot(page, f"desktop-{theme}-detail")
        page.get_by_test_id("ja-start").click()
        page.get_by_test_id("ja-start-preview").click()
        expect(page.get_by_test_id("ja-start-prompt")).to_contain_text("@app:ex-007")
        ui.shot(page, f"desktop-{theme}-start")
        ui.go(page, server, "?tab=charts")
        expect(page.get_by_test_id("ja-duesoon")).to_be_visible()
        ui.shot(page, f"desktop-{theme}-charts")
        page.set_viewport_size({"width": 1000, "height": 800})
        ui.apps(page, server)
        ui.shot(page, f"narrow-{theme}-list")
