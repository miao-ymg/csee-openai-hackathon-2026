"""The same loop on the case-driven dev site, with a real case pack."""

import json
from pathlib import Path

from encore.browser import Bridge
from encore.companion import Companion
from tests.test_companion import ScriptedJudge, quoted, until

ROOT = Path(__file__).resolve().parents[1]
CASE = "seed-544-selene-hoodie"


async def test_case_pack_end_to_end_on_dev_site(tmp_path):
    case = json.loads((ROOT / f"cases/{CASE}.json").read_text())
    bridge = Bridge(ROOT, headless=True)
    await bridge.start()
    try:
        companion = Companion(bridge, ScriptedJudge(), CASE, log_path=None)
        page = await bridge.open(f"/devsite/index.html?case={CASE}")
        shown = await page.inner_text("body")
        assert "quote_spans" not in shown and "final_text_rule" not in shown  # evaluation labels never reach the page
        await page.get_by_role("button", name="Catalog").click()
        await page.get_by_role("button", name=f"Edit {case['product']['name']}").click()
        assert companion.mode == "idle"  # product open, no reviews read yet: nothing to offer
        await page.get_by_text("Product Reviews", exact=True).click()
        await until(lambda: companion.mode == "offer")
        quotes = companion.pending["quotes"]
        approved = [r["text"] for r in case["reviews"] if r["status"] == "Approved"]
        assert quotes and all(any(q["quote"] in text for text in approved) for q in quotes)  # exact excerpts only

        await page.keyboard.press("Tab")
        await until(lambda: companion.mode == "confirm")
        await page.keyboard.press("Enter")
        await until(lambda: companion.mode == "done")
        saved = next(h for h in companion.history if h["kind"] == "saved")
        assert saved["verified"]
        assert saved["saved"] == case["product"]["short_description"] + " " + quoted(quotes)
        assert await page.get_by_label("Description", exact=True).input_value() == ""  # other field untouched
    finally:
        await bridge.stop()
