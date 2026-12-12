"""Bridge, capture script and fallback overlay against tests/fixtures/mini_site."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

import pytest

import encore.browser as browser_module
from encore.browser import Bridge
from encore.schema import PageEvent, UiMessage

MINI_SITE = Path(__file__).parent / "fixtures" / "mini_site"
CARD = "#encore-root .efb-card"
TEXTAREA = '[data-encore="short-description"]'
ORIGINAL_TEXT = "A soft pullover for the studio and the walk home."
OFFER = {
    "mode": "offer",
    "title": "Add a customer quote to Short Description",
    "meta": "5 past runs · 3 steps left",
    "steps": [
        {"label": "Open the product", "state": "done"},
        {"label": "Read the reviews", "state": "next"},
        {"label": "Save", "state": "todo"},
    ],
    "evidence": [{"label": "Review 197 · Beatris · Approved", "quote": "the best hoodie ive ever owned."}],
    "note": "Not enough examples yet",
}


class Session:
    """A started bridge on the mini site, with everything it reported."""

    def __init__(self, bridge: Bridge) -> None:
        self.bridge = bridge
        self.events: list[PageEvent] = []
        self.ui: list[dict] = []
        bridge.on_event(self.events.append)
        bridge.on_ui(self.ui.append)

    @property
    def page(self):
        return self.bridge.page

    async def wait_event(self, predicate, timeout: float = 5.0) -> PageEvent:
        return await _wait_for(self.events, predicate, timeout)

    async def wait_ui(self, predicate, timeout: float = 5.0) -> dict:
        return await _wait_for(self.ui, predicate, timeout)


async def _wait_for(items: list, predicate, timeout: float):
    deadline = time.monotonic() + timeout
    while True:
        for item in items:
            if predicate(item):
                return item
        if time.monotonic() > deadline:
            raise AssertionError(f"nothing matched within {timeout}s; received: {items!r}")
        await asyncio.sleep(0.02)


@pytest.fixture
async def session(tmp_path, monkeypatch):
    # Always exercise the fallback overlay, whatever is in overlay/ right now.
    monkeypatch.setattr(browser_module, "OVERLAY_DIR", tmp_path / "no-overlay")
    bridge = Bridge(MINI_SITE, headless=True)
    await bridge.start()
    try:
        current = Session(bridge)
        await bridge.open("/index.html")
        yield current
    finally:
        await bridge.stop()


async def test_load_event_has_request_and_no_visible_reviews(session):
    load = await session.wait_event(lambda e: e.type == "load")
    assert isinstance(load, PageEvent)
    assert load.actor == "user"
    assert load.url == session.bridge.base_url + "/index.html"
    assert load.title == "Mini Catalog Admin"
    assert load.facts["request"].startswith("Highlight positive customer feedback")
    assert load.facts["reviews"] == []
    assert load.facts["product"] == {"id": "1108", "sku": "WH05", "name": "Selene Yoga Hoodie"}
    assert load.facts["short_description"] == ORIGINAL_TEXT
    assert load.facts["notice"] is None
    assert "Selene Yoga Hoodie" in load.facts["visible_text"]
    assert "the best hoodie" not in load.facts["visible_text"]


async def test_click_reports_target_and_facts_after_the_click(session):
    await session.page.get_by_role("button", name="Reviews").click()
    click = await session.wait_event(lambda e: e.type == "click")
    assert click.target == "Reviews"
    assert click.role == "button"
    assert click.actor == "user"
    assert click.x is not None and click.y is not None
    assert await session.page.locator(click.selector).count() == 1
    reviews = click.facts["reviews"]
    assert [(r["id"], r["status"]) for r in reviews] == [("197", "Approved"), ("198", "Pending")]
    assert reviews[0] == {
        "id": "197",
        "status": "Approved",
        "product_id": "1108",
        "author": "Beatris",
        "text": "I wear it to every class. It is the best hoodie ive ever owned.",
    }
    assert "the best hoodie ive ever owned." in click.facts["visible_text"]


async def test_typing_yields_one_debounced_input_event(session):
    field = session.page.locator(TEXTAREA)
    await field.click()
    await session.page.keyboard.type("Loved it", delay=20)
    event = await session.wait_event(lambda e: e.type == "input")
    value = await field.input_value()
    assert "Loved it" in value
    assert event.value == value
    assert event.typing is True
    assert event.target == "Short Description"
    assert event.role == "textbox"
    assert event.selector == "#short-description"
    assert event.facts["short_description"] == value
    assert event.facts["active"]["name"] == "Short Description"
    await asyncio.sleep(0.5)
    assert len([e for e in session.events if e.type == "input"]) == 1  # not one per key
    assert not [e for e in session.events if e.type == "keydown"]


async def test_offer_card_tab_accepts_without_touching_the_field(session):
    field = session.page.locator(TEXTAREA)
    await field.click()
    await session.bridge.ui(OFFER)
    card = session.page.locator(CARD)
    await card.wait_for(state="visible")
    assert "Add a customer quote to Short Description" in await card.inner_text()
    assert "the best hoodie ive ever owned." in await card.inner_text()
    assert "%" not in await card.inner_text()

    await session.page.keyboard.press("Tab")
    message = await session.wait_ui(lambda m: m.get("action") == "accept")
    assert message["kind"] == "ui"
    assert await field.input_value() == ORIGINAL_TEXT
    assert await field.evaluate("el => document.activeElement === el")  # focus did not move
    # The overlay is not the person's work, and its text is not page text.
    assert not [e for e in session.events if e.type == "keydown"]
    assert "Add a customer quote" not in (await session.bridge.facts())["visible_text"]


async def test_escape_dismisses_and_hides_the_card(session):
    await session.bridge.ui(UiMessage(mode="offer", title="Add a customer quote"))
    card = session.page.locator(CARD)
    await card.wait_for(state="visible")
    await session.page.keyboard.press("Escape")
    await session.wait_ui(lambda m: m.get("action") == "dismiss")
    await card.wait_for(state="detached")
    assert not [m for m in session.ui if m.get("action") == "accept"]


async def test_tab_passes_through_when_no_card_is_showing(session):
    field = session.page.locator(TEXTAREA)
    await field.click()
    await session.page.keyboard.press("Tab")
    await session.wait_event(lambda e: e.type == "focus" and e.target == "Save")
    assert await session.page.evaluate("document.activeElement.textContent") == "Save"

    # A dot is not a card either.
    await session.bridge.ui({"mode": "dot"})
    await field.click()
    await session.page.keyboard.press("Tab")
    assert await session.page.evaluate("document.activeElement.textContent") == "Save"
    await asyncio.sleep(0.2)
    assert session.ui == []


async def test_ask_and_confirm_keys(session):
    await session.page.locator(TEXTAREA).click()
    await session.bridge.ui({
        "mode": "ask",
        "title": "Which quote?",
        "options": [
            {"key": "1", "label": "the best hoodie ive ever owned.", "detail": "Review 197"},
            {"key": "2", "label": "Soft and warm", "detail": "Review 198"},
        ],
    })
    await session.page.locator(CARD).wait_for(state="visible")
    await session.page.keyboard.press("Enter")  # not a key of ask mode: goes to the page
    await session.page.keyboard.press("2")
    chosen = await session.wait_ui(lambda m: m.get("action") == "choose")
    assert chosen["value"] == "2"
    value = await session.page.locator(TEXTAREA).input_value()
    assert "2" not in value and "\n" in value

    await session.bridge.ui({
        "mode": "confirm",
        "title": "Save this change?",
        "preview": {"field": "Short Description", "before": "A soft pullover.", "after": "A soft pullover. Loved it."},
    })
    assert "Loved it." in await session.page.locator(CARD).inner_text()
    await session.page.keyboard.press("Enter")
    confirmed = await session.wait_ui(lambda m: m.get("action") == "confirm")
    assert confirmed["value"] is True
    assert await session.page.locator(TEXTAREA).input_value() == value

    await session.bridge.ui({"mode": "hide"})
    assert await session.page.locator("#encore-root *").count() == 0


async def test_set_acting_marks_events_as_agent(session):
    await session.bridge.set_acting(True)
    await session.page.get_by_role("button", name="Save").click()
    click = await session.wait_event(lambda e: e.type == "click" and e.target == "Save")
    assert click.actor == "agent"
    assert click.facts["notice"] == "Saved."

    await session.bridge.set_acting(False)
    await session.page.get_by_role("button", name="Reviews").click()
    click = await session.wait_event(lambda e: e.type == "click" and e.target == "Reviews")
    assert click.actor == "user"


async def test_cursor_to_resolves_at_the_point(session):
    await asyncio.wait_for(session.bridge.cursor_to(400, 300), timeout=5)
    await asyncio.wait_for(session.bridge.cursor_to(200, 120, label="Encore"), timeout=5)
    cursor = session.page.locator("#encore-root .efb-cursor")
    box = await cursor.bounding_box()
    assert abs(box["x"] - 200) <= 2 and abs(box["y"] - 120) <= 2
    assert "Encore" in await cursor.inner_text()
    # The drawn cursor never swallows the real click that follows.
    reviews = await session.page.get_by_role("button", name="Reviews").bounding_box()
    x, y = reviews["x"] + reviews["width"] / 2, reviews["y"] + reviews["height"] / 2
    await session.bridge.cursor_to(x, y)
    await session.page.mouse.click(x, y)
    click = await session.wait_event(lambda e: e.type == "click")
    assert click.target == "Reviews"
    assert len(click.facts["reviews"]) == 2


async def test_facts_reads_the_page_now(session):
    facts = await session.bridge.facts()
    assert facts["reviews"] == []
    assert facts["notice"] is None
    await session.page.get_by_role("button", name="Save").click()
    facts = await session.bridge.facts()
    assert facts["notice"] == "Saved."
    assert facts["active"]["name"] == "Save"
    assert facts["url"].endswith("/index.html")


async def test_callbacks_may_be_async_and_failures_are_logged(session, caplog):
    seen: list[str] = []

    def broken(event: PageEvent) -> None:
        raise RuntimeError("boom in sync callback")

    async def broken_async(event: PageEvent) -> None:
        raise RuntimeError("boom in async callback")

    async def slow(event: PageEvent) -> None:
        await asyncio.sleep(0.01)
        seen.append(event.type)

    session.bridge.on_event(broken)
    session.bridge.on_event(broken_async)
    session.bridge.on_event(slow)
    with caplog.at_level(logging.ERROR, logger="encore.browser"):
        await session.page.get_by_role("button", name="Reviews").click()
        await session.wait_event(lambda e: e.type == "click")
        await _wait_for(seen, lambda kind: kind == "click", 5)
    assert "boom in sync callback" in caplog.text
    assert "boom in async callback" in caplog.text
    # The browser is still alive and reporting.
    await session.page.get_by_role("button", name="Save").click()
    await session.wait_event(lambda e: e.type == "click" and e.target == "Save")
