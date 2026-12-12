"""The whole loop on the team's mockup page, unchanged, with the original task 544 request and reviews."""

import asyncio
import json
from pathlib import Path

import pytest

from encore.browser import Bridge
from encore.companion import Companion
from tests.test_companion import ScriptedJudge, until

ROOT = Path(__file__).resolve().parents[1]
TEAM_ROOT = ROOT.parent
CASE = "wb-544-selene-hoodie"

pytestmark = pytest.mark.skipif(not (TEAM_ROOT / "webapp-mockup/index.html").exists(), reason="mockup page not present")


async def test_original_task_on_the_mockup_page():
    case = json.loads((ROOT / f"cases/{CASE}.json").read_text())
    # Scripted answers: two excerpts are clearly not quotable, "Great value." is a close call.
    judge = ScriptedJudge(excerpts={"unit:197.1": 0.05, "unit:198.2": 0.05, "unit:198.4": 0.5})
    bridge = Bridge(TEAM_ROOT, headless=True, adapter="webapp_mockup")
    await bridge.start()
    try:
        companion = Companion(bridge, judge, CASE, log_path=None)
        page = await bridge.open("/webapp-mockup/index.html")
        await asyncio.sleep(0.6)
        assert companion.mode == "idle"  # the reviews are far below; nothing has been read yet
        assert not any(h["kind"] == "decision" and h["outcome"] != "quiet" for h in companion.history)

        await page.locator('table[aria-label="Product Reviews"]').scroll_into_view_if_needed()
        await until(lambda: companion.mode == "ask")  # the person reached the reviews
        assert companion.ask_unit["quote"] == "Great value."
        await page.keyboard.press("1")  # yes, quote it

        await until(lambda: companion.mode == "confirm", timeout=20)
        text = await page.locator("#short-description").input_value()
        for required in case["expected"]["include"]:  # what the dataset's own check requires
            assert required in text
        assert "not my style" not in text and "misleading" not in text
        assert not any(h["kind"] == "saved" for h in companion.history)  # nothing saved before Enter

        await page.keyboard.press("Enter")
        await until(lambda: companion.mode == "done", timeout=20)
        saved = next(h for h in companion.history if h["kind"] == "saved")
        assert saved["verified"] and saved["saved"] == text
    finally:
        await bridge.stop()
