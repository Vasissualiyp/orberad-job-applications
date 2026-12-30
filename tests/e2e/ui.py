"""What the browser tests share: the two sizes, a paired page, the page itself, the checks of a
page and the screenshots."""

from __future__ import annotations

import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from agentctl_core.testing import browser
from playwright.sync_api import Page, expect

NOW = "2030-03-15T10:00:00+00:00"
DESKTOP = {"viewport": {"width": 1440, "height": 900}}
PHONE = browser.PHONE
SHOTS = Path(__file__).parent / "shots"
PAGE = "/app/x/job-applications"


@contextmanager
def opened(server, size, theme: str = "light", allow: tuple[str, ...] = ()):
    """A paired page; on leaving, it must have reported no error."""
    with browser.browser_page(viewport=size, color_scheme=theme, timezone_id="UTC") as page:
        watch = browser.watch_console(page)
        for pattern in allow:
            watch.allow(pattern)
        # the broken section of the sample plugin says so in the console
        watch.allow("broken on purpose")
        watch.allow("detail item broken failed")
        page.clock.install(time=datetime.fromisoformat(NOW))
        browser.paired_page(server, page, server.link())
        yield page
        browser.assert_clean(watch)


def go(page: Page, server, query: str = "") -> Page:
    page.goto(server.url.rstrip("/") + PAGE + query)
    expect(page.get_by_test_id("ja-page")).to_be_visible()
    return page


def apps(page: Page, server, query: str = "") -> Page:
    """The page with its list loaded."""
    go(page, server, query)
    expect(items(page).first).to_be_visible()
    return page


def items(page: Page):
    return page.locator('[data-testid="ja-row"], [data-testid="ja-card"]')


def item(page: Page, app_id: str):
    return page.locator(f'.ja-item[data-id="{app_id}"]')


def ids(page: Page) -> list[str]:
    return items(page).evaluate_all("els => els.map((el) => el.dataset.id)")


def detail(page: Page, app_id: str = "") -> object:
    """The detail sheet with the source's answer in it."""
    if app_id:
        item(page, app_id).locator(".ja-co").first.click()
    found = page.get_by_test_id("ja-detail")
    expect(found.get_by_test_id("ja-timeline")).to_be_attached()
    return found


def toast(page: Page, text: str) -> None:
    expect(page.locator(".toast").filter(has_text=re.compile(text)).first).to_be_visible()


def shot(page: Page, name: str, *, keep_pointer: bool = False) -> None:
    SHOTS.mkdir(exist_ok=True)
    if not keep_pointer:
        page.mouse.move(0, 0)
    page.screenshot(path=SHOTS / f"{name}.png", animations="disabled")


def no_sideways_scroll(page: Page) -> None:
    wide = page.evaluate(
        """() => [...document.querySelectorAll('*')]
          .filter((el) => el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 1
            && ['auto', 'scroll'].includes(getComputedStyle(el).overflowX)
            && !el.matches('input, textarea, select'))
          .map((el) => el.className)"""
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert wide == [], "something scrolls sideways"


def small_targets(page: Page, root: str) -> list[str]:
    """Controls under `root` that a finger would miss (smaller than 44 px either way)."""
    return page.evaluate(
        """(root) => [...document.querySelector(root).querySelectorAll(
            'button, a.btn, select, input, textarea, summary')]
          .filter((el) => el.getClientRects().length && getComputedStyle(el).opacity !== '0')
          .map((el) => {
            const r = el.getBoundingClientRect();
            return r.width >= 43.5 && r.height >= 43.5 ? '' :
              `${el.tagName} ${el.className} ${el.textContent.trim().slice(0, 20)} `
              + `${Math.round(r.width)}x${Math.round(r.height)}`;
          }).filter(Boolean)""",
        root,
    )


def centre(page: Page, locator) -> tuple[float, float]:
    expect(locator).to_be_visible()
    locator.scroll_into_view_if_needed()
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
