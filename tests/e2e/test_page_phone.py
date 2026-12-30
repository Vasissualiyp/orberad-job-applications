"""The same page on a phone: cards, the Filters sheet, sheets from the bottom, targets a finger
hits, and no sideways scrolling."""

from __future__ import annotations

import pytest
import ui
from playwright.sync_api import expect


def _filters(page):
    page.get_by_test_id("ja-filters").click()
    expect(page.get_by_test_id("ja-scope")).to_be_visible()


def _done(page):
    page.get_by_role("button", name="Done").click()
    expect(page.get_by_test_id("ja-scope")).to_have_count(0)


def test_cards_and_the_filters_sheet(phone, server):
    ui.apps(phone, server)
    expect(phone.get_by_test_id("ja-card")).to_have_count(6)
    expect(phone.get_by_test_id("ja-filters")).to_have_text("Filters (0)")
    ui.no_sideways_scroll(phone)
    assert ui.small_targets(phone, ".ja-page") == []
    _filters(phone)
    phone.get_by_test_id("ja-chip-review").click()
    expect(phone.get_by_test_id("ja-chip-review")).to_have_attribute("data-state", "2")
    # the button behind the sheet follows at once
    expect(phone.get_by_test_id("ja-filters")).to_have_text("Filters (1)")
    assert ui.small_targets(phone, "dialog.sheet") == []
    ui.no_sideways_scroll(phone)
    ui.shot(phone, "phone-light-filters")
    _done(phone)
    expect(phone.get_by_test_id("ja-card")).to_have_count(4)
    expect(phone.get_by_test_id("ja-filters")).to_have_text("Filters (1)")
    assert "st=review" in phone.url


def test_the_page_is_under_more(phone, server):
    phone.goto(server.url.rstrip("/") + "/app/agents")
    phone.get_by_role("button", name="More", exact=True).click()
    phone.get_by_role("link", name="Applications").click()
    expect(phone.get_by_test_id("ja-card")).to_have_count(6)


def test_typing_in_the_sheet_keeps_the_focus(phone, server):
    ui.apps(phone, server)
    _filters(phone)
    box = phone.get_by_test_id("ja-search")
    box.click()
    for letter in "robot":
        phone.keyboard.type(letter)
        phone.clock.run_for(350)
    expect(box).to_have_value("robot")
    expect(box).to_be_focused()
    _done(phone)
    expect(phone.get_by_test_id("ja-card")).to_have_count(1)
    assert "q=robot" in phone.url


def test_back_closes_the_sheet_and_keeps_the_filters(phone, server):
    ui.apps(phone, server)
    _filters(phone)
    phone.get_by_test_id("ja-scope").select_option("all")
    phone.go_back()
    expect(phone.get_by_test_id("ja-scope")).to_have_count(0)
    expect(phone.get_by_test_id("ja-card")).to_have_count(16)
    expect(phone.get_by_test_id("ja-filters")).to_have_text("Filters (1)")
    assert "scope=all" in phone.url


def test_the_detail_from_a_card_and_what_a_drag_does_elsewhere(phone, server):
    ui.apps(phone, server)
    sheet = ui.detail(phone, "ex-012")
    for name in ("improve", "submitted", "withdraw", "status"):
        expect(sheet.get_by_test_id(f"ja-action-{name}")).to_be_visible()
    for test in ("ja-tag-input", "ja-copy-token"):
        expect(sheet.get_by_test_id(test)).to_be_visible()
    assert ui.small_targets(phone, ".ja-detail") == []
    ui.no_sideways_scroll(phone)
    sheet.get_by_test_id("ja-tag-input").fill("from-tablet")
    sheet.get_by_test_id("ja-tag-input").press("Enter")
    expect(sheet.locator(".ja-tagrow")).to_contain_text("from-tablet")
    assert ui.small_targets(phone, ".ja-detail") == []
    sheet.get_by_test_id("ja-action-status").click()
    phone.get_by_test_id("ja-to").select_option("applied")
    phone.clock.run_for(600)
    expect(phone.get_by_test_id("ja-confirm-go")).to_be_enabled()
    assert ui.small_targets(phone, "dialog.sheet") == []
    phone.get_by_role("button", name="Cancel", exact=True).click()
    expect(ui.detail(phone)).to_be_visible()


def test_the_one_press_step_on_a_phone(phone, server):
    ui.apps(phone, server)
    button = ui.item(phone, "ex-009").get_by_test_id("ja-step-next")
    expect(button).to_be_visible()
    box = button.bounding_box()
    assert box["width"] >= 43.5 and box["height"] >= 43.5
    button.tap()
    expect(phone.get_by_test_id("ja-pending")).to_contain_text("Sample Health")
    expect(phone.get_by_test_id("ja-detail")).to_have_count(0)  # the tap did not open it
    with phone.expect_response(lambda r: r.url.endswith("/apps/ex-009/step")) as answer:
        phone.clock.run_for(8100)
    assert answer.value.status == 200
    ui.toast(phone, "Sample Health: asked for")
    assert server.row("ex-009")["pending"]


def test_a_finger_drag_scrolls_and_shows_no_zones(phone, server):
    ui.apps(phone, server)
    card = phone.get_by_test_id("ja-card").first
    x, y = ui.centre(phone, card)
    cdp = phone.context.new_cdp_session(phone)

    def point(dy):
        return [{"x": x, "y": y + dy, "id": 1}]

    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": point(0)})
    for dy in (-30, -80, -140):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": point(dy)})
    expect(phone.get_by_test_id("ja-zones")).to_be_hidden()
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_pictures_of_the_phone(server, theme):
    with ui.opened(server, ui.PHONE, theme) as page:
        ui.apps(page, server)
        ui.shot(page, f"phone-{theme}-list")
        ui.detail(page, "ex-007")
        ui.shot(page, f"phone-{theme}-detail")
        page.get_by_test_id("ja-detail").get_by_test_id("ja-timeline").scroll_into_view_if_needed()
        ui.shot(page, f"phone-{theme}-detail-end")
        page.get_by_test_id("ja-start").click()
        page.get_by_test_id("ja-start-preview").click()
        expect(page.get_by_test_id("ja-start-prompt")).to_contain_text("@app:ex-007")
        assert ui.small_targets(page, "dialog.sheet") == []
        ui.no_sideways_scroll(page)
        ui.shot(page, f"phone-{theme}-start")
        ui.go(page, server, "?tab=charts")
        expect(page.get_by_test_id("ja-duesoon")).to_be_visible()
        assert ui.small_targets(page, ".ja-page") == []
        ui.no_sideways_scroll(page)
        ui.shot(page, f"phone-{theme}-charts")
        page.get_by_test_id("ja-duesoon").scroll_into_view_if_needed()
        ui.shot(page, f"phone-{theme}-charts-end")
