"""The hands: real mouse and keyboard input in the person's tab.

Targets are located on the live page at the moment of acting. Nothing is replayed from recorded
coordinates. A save is refused unless the person confirmed this exact case.
"""

from __future__ import annotations

import asyncio
from typing import Any

SHORT_DESCRIPTION = '[data-encore="short-description"]'
NOTICE = '[data-encore="notice"]'

WHEEL_STEP = 120  # pixels per notch of the mouse wheel
WHEEL_NOTCHES = 10  # how far to look in each direction before giving up

# Would a click on the centre of `el` land on it (or on something inside or around it)?
# Also says where its box is and how far things have scrolled under the wheel point `p`,
# so the caller can tell when the page has stopped moving.
_REACH = """(el, p) => {
  const r = el.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const inView = r.width > 0 && r.height > 0 && x >= 0 && y >= 0 && x < innerWidth && y < innerHeight;
  const top = inView ? document.elementFromPoint(x, y) : null;
  let scrolled = 0;
  for (let n = document.elementFromPoint(p.x, p.y); n; n = n.parentElement) scrolled += n.scrollTop;
  return {
    x: r.left, y: r.top, width: r.width, height: r.height, scrolled: scrolled,
    hit: !!top && (top === el || el.contains(top) || top.contains(el)),
    card: !!(top && top.closest && top.closest('#encore-root')),
  };
}"""

# A spot to turn the wheel over: on the page itself, not on the Encore card and not on a
# text box, which would scroll its own text instead of the page.
_WHEEL_POINT = """() => {
  const spots = [[0.5, 0.5], [0.5, 0.25], [0.5, 0.75], [0.25, 0.5], [0.75, 0.5]];
  const at = (s) => ({ x: Math.round(innerWidth * s[0]), y: Math.round(innerHeight * s[1]) });
  for (const s of spots) {
    const el = document.elementFromPoint(at(s).x, at(s).y);
    if (el && !el.closest('#encore-root, textarea, input, select, [contenteditable]')) return at(s);
  }
  return at(spots[0]);
}"""


class Aborted(Exception):
    """The person stopped the agent mid-run."""


class Executor:
    def __init__(self, bridge: Any, selectors: dict[str, str] | None = None) -> None:
        self.bridge = bridge
        self.selectors = {"short_description": SHORT_DESCRIPTION, "notice": NOTICE, "save": "Save",
                          "reveal": "Content"} | (selectors or {})
        self.abort = False
        self.consent: str | None = None  # case id the person confirmed a save for

    @property
    def page(self):
        return self.bridge.page

    def _check(self) -> None:
        if self.abort:
            raise Aborted()

    async def _field(self):
        field = self.page.locator(self.selectors["short_description"]).first
        if await field.count() == 0:
            field = self.page.get_by_label("Short Description").first
        return field

    async def _point_and_click(self, locator) -> None:
        await locator.scroll_into_view_if_needed()
        box = await self._bring_into_reach(locator)
        if box is None:  # scrolling around did not help: click where the target is, as before
            await locator.scroll_into_view_if_needed()
            box = await locator.bounding_box()
        if box is None:
            raise RuntimeError("Target is not visible on the page")
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await self.bridge.cursor_to(x, y)
        self._check()
        await self.page.mouse.click(x, y)

    async def _reach(self, locator, point: dict[str, float], settle: bool = False) -> dict[str, Any]:
        """Where the target is and whether a click on its centre would land on it.

        With `settle`, first wait until the page has stopped moving (scrolling, CSS transitions).
        """
        state = await locator.evaluate(_REACH, point)
        still = 0
        for _ in range(40 if settle else 0):  # two seconds at most
            await asyncio.sleep(0.05)
            latest = await locator.evaluate(_REACH, point)
            still = still + 1 if latest == state else 0
            state = latest
            if still >= 2:
                break
        if state.get("card"):
            # The agent's own card sits on what it is about to click: shrink it to its dot.
            await self.bridge.ui({"mode": "dot"})
            await asyncio.sleep(0.15)
            state = await locator.evaluate(_REACH, point)
        return state

    async def _bring_into_reach(self, locator) -> dict[str, Any] | None:
        """Scroll with the mouse wheel, like a person would, until the target can be clicked.

        Some controls are in the page but out of reach: a bar that slides in only after scrolling
        down, or a button with something else on top of it. Returns the target's box once a click
        on its centre would land on it, or None when scrolling did not help.
        """
        point = await self.page.evaluate(_WHEEL_POINT)
        state = await self._reach(locator, point)
        if state["hit"]:
            return state
        await self.page.mouse.move(point["x"], point["y"])  # the wheel scrolls what is under the pointer
        notches = 0  # how far down we went
        for direction in (1, -1):  # down first, then up
            if direction < 0 and notches:  # going down did not help: return to the start in one go
                await self.page.mouse.wheel(0, -notches * WHEEL_STEP)
                state = await self._reach(locator, point, settle=True)
            for _ in range(WHEEL_NOTCHES):
                self._check()
                await self.page.mouse.wheel(0, direction * WHEEL_STEP)
                latest = await self._reach(locator, point, settle=True)
                if latest["hit"]:
                    return latest
                if latest["scrolled"] == state["scrolled"]:
                    break  # the page does not scroll any further this way
                state = latest
                notches += 1 if direction > 0 else 0
        return None

    async def read_short_description(self) -> str:
        return await (await self._field()).input_value()

    async def prepare_quote(self, quotes: str | list[str]) -> tuple[str, str]:
        """Click into Short Description and type the quotes after the existing copy. Does not save."""
        quotes = [quotes] if isinstance(quotes, str) else list(quotes)
        self.abort = False
        field = await self._field()
        await self.bridge.set_acting(True)
        try:
            if not await field.is_visible():  # the field sits in a collapsed section: open it like a person would
                await self._point_and_click(self.page.get_by_text(self.selectors["reveal"], exact=True).first)
        finally:
            await self.bridge.set_acting(False)
        before = await field.input_value()
        addition = ("" if not before or before[-1] in " \n" else " ") + " ".join(f"“{q}”" for q in quotes)
        await self.bridge.set_acting(True)
        try:
            await self._point_and_click(field)
            await self.page.keyboard.press("Control+End")
            for start in range(0, len(addition), 6):  # short bursts so a stop takes effect at once
                self._check()
                await self.page.keyboard.type(addition[start:start + 6], delay=12)
        except Aborted:
            await field.fill(before)  # leave the field exactly as the person had it
            raise
        finally:
            await self.bridge.set_acting(False)
        return before, await field.input_value()

    async def restore(self, text: str) -> None:
        """Put the field back as it was (after a cancelled or stopped run)."""
        await self.bridge.set_acting(True)
        try:
            await (await self._field()).fill(text)
        finally:
            await self.bridge.set_acting(False)

    async def commit(self, case_id: str, expected: str) -> dict[str, Any]:
        """Click Save, then read the result back from the page and compare."""
        if self.consent != case_id:
            raise PermissionError("Save refused: the person has not confirmed this case")
        self.abort = False
        save = self.page.get_by_role("button", name=self.selectors["save"], exact=True).first
        await self.bridge.set_acting(True)
        try:
            await self._point_and_click(save)
        finally:
            await self.bridge.set_acting(False)
            self.consent = None  # one confirmation, one save
        notice = ""
        for _ in range(30):
            facts = await self.bridge.facts()
            notice = (facts or {}).get("notice") or ""
            if notice:
                break
            await asyncio.sleep(0.1)
        saved = await self.read_short_description()
        return {"verified": bool(notice) and saved == expected, "notice": notice, "saved": saved}
