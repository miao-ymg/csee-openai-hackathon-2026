"""The hands: real mouse and keyboard input in the person's tab.

Targets are located on the live page at the moment of acting. Nothing is replayed from recorded
coordinates. A save is refused unless the person confirmed this exact case.
"""

from __future__ import annotations

import asyncio
from typing import Any

SHORT_DESCRIPTION = '[data-encore="short-description"]'
NOTICE = '[data-encore="notice"]'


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
        box = await locator.bounding_box()
        if box is None:
            raise RuntimeError("Target is not visible on the page")
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await self.bridge.cursor_to(x, y)
        self._check()
        await self.page.mouse.click(x, y)

    async def read_short_description(self) -> str:
        return await (await self._field()).input_value()

    async def prepare_quote(self, quote: str) -> tuple[str, str]:
        """Click into Short Description and type the quote after the existing copy. Does not save."""
        self.abort = False
        field = await self._field()
        await self.bridge.set_acting(True)
        try:
            if not await field.is_visible():  # the field sits in a collapsed section: open it like a person would
                await self._point_and_click(self.page.get_by_text(self.selectors["reveal"], exact=True).first)
        finally:
            await self.bridge.set_acting(False)
        before = await field.input_value()
        addition = ("" if not before or before[-1] in " \n" else " ") + f"“{quote}”"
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
