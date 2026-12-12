"""The teammate's page (webapp-mockup/index.html), served untouched, with the webapp_mockup adapter."""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path

import pytest

import encore.browser as browser_module
from encore.browser import Bridge
from encore.executor import Executor
from encore.schema import PageEvent

TEAM_ROOT = Path(__file__).resolve().parents[2]  # the team repo: the parent of the encore project
PAGE = "/webapp-mockup/index.html"

if not (TEAM_ROOT / "webapp-mockup" / "index.html").is_file():
    pytest.skip("webapp-mockup/index.html is not in this checkout", allow_module_level=True)

# The page asks the network for a web font. The tests must not depend on it.
FONT_HOSTS = re.compile(r"^https?://fonts\.(googleapis|gstatic)\.com/")
REVIEWS_TABLE = 'table[aria-label="Product Reviews"]'
FIELD = "textarea#short-description"
PRODUCT = {"id": "WH05", "sku": "WH05", "name": "Selene Yoga Hoodie"}
REVIEWS = [
    {
        "id": "197",
        "status": "Approved",
        "product_id": "WH05",
        "author": "Jeanelle",
        "text": "So I borrowed this from my mom and I have to say it's not my style but I was super cold "
                "and it did the job.",
    },
    {
        "id": "198",
        "status": "Approved",
        "product_id": "WH05",
        "author": "Oma",
        "text": "The sleeves are definitely thicker than you realize, which is a good thing! The photo is a "
                "little misleading because it makes the hoodie look thin but it's really quite substantial! "
                "Great value.",
    },
    {
        "id": "199",
        "status": "Approved",
        "product_id": "WH05",
        "author": "Beatris",
        "text": "im planning on buying another one of these in another color, the best hoodie ive ever owned.",
    },
]
QUOTE = "the best hoodie ive ever owned."
CASE = "544-selene-hoodie"


class Session:
    """A started bridge on the teammate's page, with every event it reported."""

    def __init__(self, bridge: Bridge) -> None:
        self.bridge = bridge
        self.events: list[PageEvent] = []
        bridge.on_event(self.events.append)

    @property
    def page(self):
        return self.bridge.page

    def of_type(self, kind: str) -> list[PageEvent]:
        return [e for e in self.events if e.type == kind]

    async def wait_event(self, predicate, timeout: float = 5.0) -> PageEvent:
        deadline = time.monotonic() + timeout
        while True:
            for event in self.events:
                if predicate(event):
                    return event
            if time.monotonic() > deadline:
                raise AssertionError(f"nothing matched within {timeout}s; received: {self.events!r}")
            await asyncio.sleep(0.02)


@pytest.fixture
async def session(tmp_path, monkeypatch):
    # Always the fallback overlay, whatever is in overlay/ right now (as in test_bridge).
    monkeypatch.setattr(browser_module, "OVERLAY_DIR", tmp_path / "no-overlay")
    bridge = Bridge(TEAM_ROOT, headless=True, adapter="webapp_mockup")
    await bridge.start()
    try:
        await bridge.page.route(FONT_HOSTS, lambda route: route.abort())
        current = Session(bridge)
        await bridge.open(PAGE)
        yield current
    finally:
        await bridge.stop()


def test_unknown_adapter_is_refused():
    with pytest.raises(FileNotFoundError):
        Bridge(TEAM_ROOT, headless=True, adapter="no_such_adapter")


async def test_load_reports_the_product_and_no_reviews(session):
    load = await session.wait_event(lambda e: e.type == "load")
    assert load.url == session.bridge.base_url + PAGE
    assert load.facts["product"] == PRODUCT
    assert load.facts["reviews"] == []  # in the page, but the person has not scrolled down to them
    assert load.facts["short_description"] == ""
    assert load.facts["request"] is None  # this page shows no request
    assert load.facts["notice"] is None
    now = await session.bridge.facts()
    assert now["product"] == PRODUCT and now["reviews"] == []


async def test_reviews_are_reported_once_scrolled_into_view(session):
    await session.wait_event(lambda e: e.type == "load")
    assert session.of_type("scroll") == []

    await session.page.locator(REVIEWS_TABLE).scroll_into_view_if_needed()
    scroll = await session.wait_event(lambda e: e.type == "scroll")
    assert scroll.actor == "user"
    assert scroll.role == "document"
    assert scroll.facts["reviews"] == REVIEWS
    assert scroll.facts["product"] == PRODUCT
    await asyncio.sleep(0.5)
    assert len(session.of_type("scroll")) == 1  # one event per scroll, sent once it has settled

    # Once read, the reviews stay reported after scrolling away from them.
    await session.page.evaluate("window.scrollTo(0, 0)")
    await session.wait_event(lambda e: e.type == "scroll" and e.value == "0")
    assert (await session.bridge.facts())["reviews"] == REVIEWS


async def test_executor_reaches_the_hidden_save_bar(session):
    """Straight after load the Save bar is off screen: the executor has to scroll before it can click."""
    await session.wait_event(lambda e: e.type == "load")
    page = session.page
    assert (await page.locator("#save-btn").bounding_box())["y"] < 0
    executor = Executor(session.bridge)

    before, after = await executor.prepare_quote(QUOTE)
    assert before == ""
    assert QUOTE in after
    assert await page.locator(FIELD).input_value() == after

    with pytest.raises(PermissionError):  # typing is allowed, saving needs the person's confirmation
        await executor.commit(CASE, after)
    executor.consent = CASE
    result = await executor.commit(CASE, after)
    assert result == {"verified": True, "notice": "Product changes saved.", "saved": after}
    assert await page.locator(FIELD).input_value() == after
    assert executor.consent is None  # one confirmation, one save

    click = await session.wait_event(lambda e: e.type == "click" and e.target == "Save")
    assert click.actor == "agent"
    assert click.facts["notice"] == "Product changes saved."
    wheel = await session.wait_event(lambda e: e.type == "scroll")  # the scroll that brought the bar in
    assert wheel.actor == "agent"


async def test_read_the_reviews_then_quote_and_save(session):
    """The whole path: the person scrolls down to the reviews, then the agent types the quote and saves."""
    await session.wait_event(lambda e: e.type == "load")
    page = session.page
    await page.locator(REVIEWS_TABLE).scroll_into_view_if_needed()
    scroll = await session.wait_event(lambda e: e.type == "scroll")
    assert [r["id"] for r in scroll.facts["reviews"]] == ["197", "198", "199"]

    executor = Executor(session.bridge)
    before, after = await executor.prepare_quote(QUOTE)
    assert before == ""
    assert QUOTE in after
    executor.consent = CASE
    result = await executor.commit(CASE, after)
    assert result["verified"] is True
    assert result["notice"] == "Product changes saved."
    assert result["saved"] == after
    assert await page.locator(FIELD).input_value() == after
    assert (await session.bridge.facts())["reviews"] == REVIEWS
