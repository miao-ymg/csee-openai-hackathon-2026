"""Record the clerk reconciling a commission statement on Cedarbridge by hand, with no companion.

    uv run python scripts/record_manual.py              # case 05, the same statement as the simple agent take
    uv run python scripts/record_manual.py --headed

The clerk opens the statement email, opens the PDF preview and reads it, opens the reconciliation,
goes to Policy Lines, adds the missing rows, types every cell from the PDF and saves. No model is
loaded and nothing is judged. The pace is a steady typist who never stops to look anything up, so
the time is a floor for the real job, not an estimate of it.

Writes out/cedarbridge/manual.mp4 (.webm) and manual.json: the timeline in the same format as the
other takes, plus a "count" event after every click and every field with the running totals
(clicks, keystrokes), which scripts/make_video.py shows as a counter next to the take.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from record_cedarbridge import CedarbridgeTake
from record_demo import POINTER_JS

from encore import scenarios
from encore.cedarbridge import SCENARIO_DATA, TABLE, CedarbridgeBridge

ROOT = Path(__file__).resolve().parents[1]
CASE = "scenario_05"  # "comission report attached (sorry for delay)", the same statement as the simple agent take
CHAR_SECONDS = 0.16  # about 6 characters a second, a quick typist copying figures


def statement_rows(case: str) -> list[list[str]]:
    """The rows as Cedarbridge wants them, read straight from the PDF the clerk is looking at."""
    pdf = scenarios.read_pdf((SCENARIO_DATA / case / "attachment.pdf").read_bytes())
    rows = []
    for cells in pdf["rows"]:
        number, name, premium, rate, commission = cells[:5]
        money = lambda v: v.replace("$", "").replace(",", "").strip()  # noqa: E731
        rows.append([number, name, money(premium), rate.replace("%", "").strip(), money(commission)])
    return rows


class ManualTake(CedarbridgeTake):
    def __init__(self, bridge: CedarbridgeBridge, out: Path, case: str) -> None:
        super().__init__("manual", bridge, SimpleNamespace(mode="by hand"), out, case)
        self.clicks = self.keys = 0

    def count(self) -> None:
        self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "count",
                            "clicks": self.clicks, "keys": self.keys})

    async def click_locator(self, locator: Any, name: str, seconds: float = 0.8) -> None:
        await super().click_locator(locator, name, seconds)
        self.clicks += 1
        self.count()

    async def type_cell(self, label: str, value: str) -> None:
        field = self.page.get_by_label(label, exact=True).first
        await self.click_locator(field, label, 0.45)
        for ch in value:
            await self.page.keyboard.type(ch)
            self.keys += 1
            await asyncio.sleep(CHAR_SECONDS)
        self.count()


async def play(t: ManualTake) -> bool:
    page, rows = t.page, statement_rows(t.case)
    await t.open()
    await t.open_work_item(read=2.4)
    await t.pause(6.0)  # reading the PDF preview from top to bottom
    await t.click_locator(page.get_by_role("link", name="Open reconciliation").first, "Open reconciliation")
    await page.locator("#statement-record").wait_for(timeout=10000)
    # The practice data seeds the draft with the lines already filled in. A clerk starts from empty
    # lines, so the cells are cleared before the tab is shown and the clerk types every one of them.
    await page.evaluate("""() => document.querySelectorAll('#policy-lines tbody input').forEach(i => {
        i.value = ''; i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); })""")
    await t.pause(1.2)
    await t.click_locator(page.get_by_role("button", name="Policy Lines", exact=True).first, "Policy Lines")
    await page.locator("#policy-lines").wait_for(state="visible", timeout=5000)
    await t.pause(1.0)
    body = page.locator("#policy-lines tbody tr")
    while await body.count() < len(rows):
        await t.click_locator(page.get_by_role("button", name="Add policy row", exact=True).first, "Add policy row", 0.4)
        await t.pause(0.3)
    while await body.count() > len(rows):
        n = await body.count()
        await t.click_locator(page.get_by_role("button", name=f"Remove policy row {n}", exact=True).first, "Remove row", 0.4)
    for i, row in enumerate(rows):
        await t.pause(1.0)  # finding the next line on the PDF
        for column, value in zip(TABLE, row):
            await t.type_cell(f"{column}, row {i + 1}", value)
        t.say(f"row {i + 1} of {len(rows)} typed")
    await t.pause(1.0)
    await t.click_locator(page.get_by_role("button", name="Save statement", exact=True).first, "Save statement")
    banner = page.locator('#statement-record [data-outcome="saved"], #statement-record [data-outcome="failed"]')
    await banner.first.wait_for(timeout=10000)
    outcome = await banner.first.get_attribute("data-outcome")
    t.say(f"page says: {await banner.first.inner_text()}")
    t.say(f"by hand: {t.clicks} clicks, {t.keys} keystrokes, {len(rows)} rows, "
          f"{time.monotonic() - t.started:.0f} s")
    await t.pause(3.0)
    return outcome == "saved"


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(ROOT / "out/cedarbridge"))
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    raw = out / ".raw-manual"
    shutil.rmtree(raw, ignore_errors=True)
    bridge = CedarbridgeBridge(headless=not args.headed, record_dir=raw)
    await bridge.start()
    ok, take = False, None
    try:
        await bridge.page.context.add_init_script(script=POINTER_JS)
        take = ManualTake(bridge, out, CASE)
        ok = await play(take)
    except Exception as error:
        print(f"[manual] stopped by an error: {error!r}", flush=True)
    finally:
        await bridge.stop()
    print(f"{'PASS' if ok else 'FAIL'}: manual ({CASE})", flush=True)
    if take:
        (out / "manual.json").write_text(json.dumps(
            {"scene": "manual", "case": CASE, "judge": None, "ok": ok, "events": take.events}, indent=2) + "\n")
    video = await bridge.video_path()
    if video and video.exists():
        webm = out / "manual.webm"
        shutil.move(str(video), webm)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "manual.mp4")], check=True)
    shutil.rmtree(raw, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
