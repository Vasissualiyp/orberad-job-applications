"""Everything that asks something of the source or starts an agent, and the drag."""

from __future__ import annotations

import ui
from agentctl_core.web.fixture import agent_refs
from playwright.sync_api import expect


def test_a_step_shows_what_would_happen_and_is_then_confirmed(desktop, server):
    ui.apps(desktop, server)
    sheet = ui.detail(desktop, "ex-012")
    sheet.get_by_test_id("ja-action-improve").click()
    preview = desktop.get_by_test_id("ja-confirm-preview")
    expect(preview).to_contain_text("improve the draft for Demo Robotics")
    desktop.get_by_test_id("ja-option").select_option("thorough")
    desktop.clock.run_for(600)
    expect(desktop.get_by_test_id("ja-confirm-go")).to_be_enabled()
    ui.shot(desktop, "desktop-light-confirm")
    desktop.get_by_test_id("ja-confirm-go").click()
    ui.toast(desktop, "asked for")
    expect(desktop.get_by_test_id("ja-pending")).to_contain_text("Demo Robotics")
    assert server.row("ex-012")["pending"]
    expect(ui.detail(desktop)).to_contain_text("Controls Engineer")


def test_withdraw_is_outlined_and_still_confirmed(desktop, server):
    ui.apps(desktop, server)
    sent = []
    desktop.on(
        "request", lambda r: r.method == "POST" and r.url.endswith("/step") and sent.append(1)
    )
    withdraw = ui.detail(desktop, "ex-012").get_by_test_id("ja-action-withdraw")
    expect(withdraw).to_have_class("btn ja-danger")
    colours = withdraw.evaluate(
        "el => [getComputedStyle(el).backgroundColor, getComputedStyle(el).borderColor]"
    )
    assert colours[0] != colours[1], colours  # a border, not a filled block
    withdraw.click()
    expect(desktop.get_by_test_id("ja-confirm-preview")).to_contain_text("withdraw")
    expect(desktop.get_by_test_id("ja-confirm-go")).to_have_class("btn danger")
    desktop.get_by_role("button", name="Cancel", exact=True).click()
    assert sent == []


def test_the_change_of_stage_asks_which(desktop, server):
    ui.apps(desktop, server)
    ui.detail(desktop, "ex-012").get_by_test_id("ja-action-status").click()
    desktop.get_by_test_id("ja-to").select_option("applied")
    desktop.clock.run_for(600)
    expect(desktop.get_by_test_id("ja-confirm-preview")).to_contain_text("change stage")
    desktop.get_by_role("button", name="Cancel", exact=True).click()
    expect(ui.detail(desktop)).to_be_visible()


def test_the_one_press_step_can_be_undone(desktop, server):
    ui.apps(desktop, server)
    sent = []
    desktop.on("request", lambda r: r.method == "POST" and sent.append(r.url))
    ui.item(desktop, "ex-009").get_by_test_id("ja-step-next").click()
    expect(ui.item(desktop, "ex-009")).to_be_visible()  # under "asked for", not in the table
    expect(desktop.get_by_test_id("ja-pending")).to_contain_text("Sample Health")
    desktop.get_by_role("button", name="Undo").click()
    expect(desktop.get_by_test_id("ja-pending")).to_have_count(0)
    desktop.clock.run_for(9000)
    assert sent == []
    assert not server.row("ex-009")["pending"]
    ui.item(desktop, "ex-009").get_by_test_id("ja-step-next").click()
    with desktop.expect_response(lambda r: r.url.endswith("/apps/ex-009/step")) as answer:
        desktop.clock.run_for(8100)
    assert answer.value.status == 200
    ui.toast(desktop, "Sample Health: asked for")
    assert server.row("ex-009")["pending"]


def test_a_batch_is_previewed_and_started(desktop, server):
    ui.apps(desktop, server)
    desktop.get_by_test_id("ja-batch-n-draft").fill("2")
    desktop.get_by_test_id("ja-batch-draft").click()
    expect(desktop.get_by_test_id("ja-confirm-preview")).to_contain_text("draft next 2")
    desktop.get_by_test_id("ja-confirm-go").click()
    ui.toast(desktop, "Started")


def test_cancelled_applications_are_hidden_and_shown_again(desktop, server):
    ui.apps(desktop, server, "?scope=closed")
    expect(ui.item(desktop, "ex-003")).to_be_visible()
    desktop.get_by_test_id("ja-hide-cancelled").click()
    expect(desktop.locator("dialog").last).to_contain_text("Example Clinic")
    desktop.get_by_role("button", name="Hide", exact=True).click()
    expect(ui.item(desktop, "ex-003")).to_have_count(0)
    desktop.get_by_test_id("ja-restore-hidden").click()
    expect(ui.item(desktop, "ex-003")).to_be_visible()


def test_the_prompt_is_seen_and_the_start_lands_on_the_agent(desktop, server):
    ui.apps(desktop, server)
    ui.detail(desktop, "ex-007").get_by_test_id("ja-start").click()
    desktop.get_by_test_id("ja-start-task").fill("trim the second page")
    desktop.get_by_test_id("ja-start-preview").click()
    out = desktop.get_by_test_id("ja-start-prompt")
    expect(out).to_contain_text("@app:ex-007")
    expect(out).to_contain_text("Do not submit the application or change its stage")
    expect(out).to_contain_text('Task: "trim the second page"')
    desktop.get_by_test_id("ja-start-task").fill("trim it")
    expect(out).to_be_hidden()  # an old prompt is not left under a new task
    desktop.get_by_test_id("ja-start-go").click()
    desktop.wait_for_url("**/app/agents/**")
    ui.apps(desktop, server)
    expect(ui.item(desktop, "ex-007").get_by_test_id("ja-agent")).to_be_visible()


def test_a_message_goes_only_to_the_assistant(desktop, server):
    ui.apps(desktop, server, "?id=ex-007")
    # the demo source is not the assistant, so there is no message button
    expect(ui.detail(desktop).get_by_test_id("ja-ask")).to_have_count(0)


def _carry(page, row, zone, *, shot: str = ""):
    start = ui.centre(page, row.locator(".ja-title"))
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + 20, start[1] + 20, steps=3)
    expect(zone).to_be_visible()
    box = zone.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    if shot:
        ui.shot(page, shot, keep_pointer=True)
    page.mouse.up()


def test_a_row_carried_to_a_zone_or_a_stage_asks_first(desktop, server):
    ui.apps(desktop, server)
    zone = desktop.locator('[data-ja-zone="submitted"]')
    _carry(desktop, ui.item(desktop, "ex-012"), zone, shot="desktop-light-drag")
    expect(desktop.get_by_test_id("ja-confirm-preview")).to_contain_text("mark applied")
    desktop.get_by_role("button", name="Cancel", exact=True).click()
    _carry(desktop, ui.item(desktop, "ex-012"), desktop.get_by_test_id("ja-chip-interview"))
    expect(desktop.get_by_test_id("ja-to")).to_have_value("interview")
    desktop.get_by_role("button", name="Cancel", exact=True).click()
    _carry(desktop, ui.item(desktop, "ex-012"), desktop.locator('[data-ja-zone="tags"]'))
    expect(ui.detail(desktop)).to_contain_text("Controls Engineer")


def test_an_application_carried_into_a_message_box(desktop, server):
    """Core's message box takes the drag kind `@app:` of this plugin, with its pill."""
    ref = agent_refs()["stream"]
    desktop.goto(server.url.rstrip("/") + f"/app/agents/{ref}")
    desktop.locator(".turn").first.wait_for()
    desktop.evaluate(
        """async () => {
          const { dnd } = await import('@actl/sdk');
          const source = document.createElement('button');
          source.textContent = 'An application';
          source.style.cssText = 'position:fixed;left:80px;top:8px;z-index:50';
          const payload = { id: 'ex-007', label: 'Example Software, Data Steward' };
          source.onpointerdown = (e) => dnd.start('app', payload, e);
          document.body.append(source);
        }"""
    )
    source = desktop.get_by_role("button", name="An application")
    box = desktop.locator("[data-composer]")
    start, end = ui.centre(desktop, source), ui.centre(desktop, box)
    desktop.mouse.move(*start)
    desktop.mouse.down()
    desktop.mouse.move(*end, steps=8)
    desktop.mouse.up()
    expect(box).to_have_value("@app:ex-007 ")
    expect(desktop.locator(".composer .refs-pill")).to_contain_text("Example Software")
