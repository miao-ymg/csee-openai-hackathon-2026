"""Record the companion on the team's Cedarbridge ERP, without a human at the keyboard.

    uv run python scripts/record_cedarbridge.py                          # the four scenes, keyword baseline
    uv run python scripts/record_cedarbridge.py --judge openai           # the same with the model
    uv run python scripts/record_cedarbridge.py --scene stop --headed
    uv run python scripts/record_cedarbridge.py --sweep --judge openai   # every inbox email, no video

Each scene is one take in a fresh browser with a freshly seeded Cedarbridge: the clerk opens the
email from the inbox at a human pace, expands the attachment preview, and the companion decides.
Takes go to <out>/cedarbridge_<scene>.webm, .mp4 (with ffmpeg), .png (the card) and .json, the
timeline in the same format as record_desk.py, so scripts/make_video.py can cut them
(docs/video_shots_cedarbridge.json).

Scenes:
  handover  case 04, a PDF statement: the plan appears, one Tab, every step runs, read back after reload
  inline    case 06, rows in the email body without premium or rate: blanks stay, Needs review stays
  ask       case 09, a renewal notice for one policy: one question instead of a plan
  quiet     case 08, a marketing brochure from a carrier: no card at any point
  stop      case 07, a ledger export: handed over, then stopped with Esc after a few rows

--sweep opens every one of the ten emails the same way (no video), hands over whenever there is an
offer, and prints one line per email: offer / ask / quiet, and whether the save read back.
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
from typing import Any

from record_demo import POINTER_JS, Take
from record_desk import CARD_MODES, DeskTake

from encore import matcher, tracing
from encore.cedarbridge import SCENARIO_DATA, CedarbridgeBridge, CedarbridgeCompanion
from encore.cli import load_env
from encore.judge import make_judge
from encore.matcheval import load_desk_fitted

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((SCENARIO_DATA / "manifest.json").read_text())


def subject_of(case: str) -> str:
    return json.loads((SCENARIO_DATA / case / "email.json").read_text())["subject"]


def belief_of(companion: CedarbridgeCompanion, result: dict[str, Any]) -> dict[str, Any]:
    """The companion's belief at one judged moment, in the shape the video's side panel reads."""
    match = result.get("match")
    process = (result.get("decisions") or {}).get(matcher.PROCESS)
    ranked = sorted(process.probabilities.items(), key=lambda kv: -kv[1])[:3] if process else []
    titles = {s.id: s.title for s in companion.corpus}
    return {
        "working": round(match.p_working, 4) if match else 0.0,
        "gate": companion.th.gate, "include": companion.th.include,
        "processes": [{"id": k, "title": titles.get(k, k), "p": round(p, 4)} for k, p in ranked],
        "outcome": result["outcome"], "reason": result["reason"],
        "process": match.sop_id if match else None,
        "left": result.get("left", 0) if result["outcome"] == "offer" else 0,
    }


class CedarbridgeTake(DeskTake):
    """The clerk's hand on Cedarbridge. Timeline events as in record_desk.py."""

    def __init__(self, scene: str, bridge: CedarbridgeBridge, companion: CedarbridgeCompanion, out: Path, case: str) -> None:
        Take.__init__(self, scene, bridge, companion, out)
        self.case, self.subject = case, subject_of(case)
        self.events: list[dict[str, Any]] = []

    def watch(self) -> None:
        companion, bridge = self.companion, self.bridge
        present, cursor_to, log = companion.present, bridge.cursor_to, companion.log

        async def present_and_note(result: dict[str, Any]) -> None:
            belief = belief_of(companion, result)
            self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "belief", "belief": belief})
            top = belief["processes"][0] if belief["processes"] else {"id": "-", "p": 0.0}
            Take.say(self, f"belief: under way {belief['working']:.2f} (gate {belief['gate']:.2f}), "
                           f"{top['id']} {top['p']:.2f} -> {belief['outcome']} ({belief['reason']})")
            await present(result)

        async def cursor_and_note(x: float, y: float, *args: Any, **kwargs: Any) -> None:
            self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "agent cursor",
                                "x": round(x, 1), "y": round(y, 1)})
            return await cursor_to(x, y, *args, **kwargs)

        def log_and_note(kind: str, **data: Any) -> None:
            log(kind, **data)
            if kind == "run_ended":
                for text in data.get("confirmed") or []:
                    self.events.append({"t": round(time.monotonic() - self.started, 2),
                                        "text": "page says: " + str(text).removeprefix("The page says: ")})

        companion.present, companion.log, bridge.cursor_to = present_and_note, log_and_note, cursor_and_note

    async def open(self) -> None:
        await self.bridge.open("/mail")
        await self.page.mouse.move(self.x, self.y)
        self.say("page loaded")
        await self.pause(1.6)

    async def click_locator(self, locator: Any, name: str, seconds: float = 0.8) -> None:
        await locator.scroll_into_view_if_needed()
        box = await locator.bounding_box()
        x, y = box["x"] + min(box["width"] / 2, 160), box["y"] + box["height"] / 2
        await self.glide(x, y, seconds)
        await self.pause(0.25)
        await self.page.mouse.click(x, y)
        self.say(f"clerk clicks {name}")

    async def open_work_item(self, read: float = 2.4) -> None:
        item = self.page.locator(".mail-items a", has_text=self.subject).first
        await self.click_locator(item, self.subject, 1.0)
        await self.page.locator("#mail-message").wait_for()
        await self.pause(read)  # reading the email
        preview = self.page.locator("details.attachment summary")
        if await preview.count():
            await self.click_locator(preview.first, "Attachment preview")
            await self.glide(560, 420, 0.7)  # looking at the attachment

    async def shot(self) -> None:
        await asyncio.sleep(0.4)
        await self.page.screenshot(path=str(self.out / f"cedarbridge_{self.scene}.png"))

    async def answer_with(self, key: str) -> None:
        await self.pause(3.0)  # reading the question
        await self.page.keyboard.press(key)
        self.say(f"clerk answers {key}")


def ended(t: CedarbridgeTake) -> dict[str, Any]:
    return next(h for h in t.companion.history if h["kind"] == "run_ended")


async def scene_handover(t: CedarbridgeTake) -> bool:
    await t.open()
    await t.open_work_item()
    if not await t.card():
        return False
    if t.companion.mode != "offer":
        t.say(f"a {t.companion.mode} card instead of an offer")
        return False
    left = t.companion.result["left"]
    await t.pause(4.4)  # reading the plan
    await t.glide(28, 828, 0.6)  # the clerk's pointer leaves the page to the agent
    await t.page.keyboard.press("Tab")
    t.say(f"clerk presses Tab: {left} actions handed over")
    if not await t.until(lambda: t.companion.mode == "done", 180):
        return False
    await t.pause(4.0)
    end = ended(t)
    t.say(f"run ended: {end['problem'] or 'all steps confirmed'} in {end['agent_ms'] / 1000:.0f} s")
    if end["checked"]:
        t.say("page says: " + end["checked"]["text"])
    return end["problem"] is None and not end["left"]


async def scene_ask(t: CedarbridgeTake) -> bool:
    await t.open()
    await t.open_work_item(read=2.0)
    if not await t.card():
        return False
    if t.companion.mode != "ask":
        return False
    await t.answer_with("1")
    await t.until(lambda: t.companion.mode == "done", 10)
    await t.pause(3.0)
    return t.companion.result["reason"] == "single_policy_notice"


async def scene_quiet(t: CedarbridgeTake) -> bool:
    await t.open()
    await t.open_work_item(read=3.0)
    await t.pause(4.0)  # time for the judge to answer, and nothing appears
    await t.glide(520, 300, 0.8)  # reads on, then moves on without doing anything
    await t.pause(2.0)
    shown = any(h["kind"] == "moment" and h["outcome"] != "quiet" for h in t.companion.history)
    judged = any(h["kind"] == "moment" for h in t.companion.history)
    t.say("no card at any point" if not shown else "a card was shown")
    await t.shot()
    return judged and not shown


async def scene_stop(t: CedarbridgeTake) -> bool:
    await t.open()
    await t.open_work_item(read=1.5)
    if not await t.card() or t.companion.mode != "offer":
        return False
    await t.pause(1.9)
    await t.glide(28, 828, 0.6)
    await t.page.keyboard.press("Tab")
    t.say(f"clerk presses Tab: {t.companion.result['left']} actions handed over")
    if not await t.until(lambda: ": 3 done" in t.companion.last_progress, 120):  # the agent is three rows in
        return False
    await t.pause(0.6)
    await t.page.keyboard.press("Escape")
    t.say("clerk presses Esc")
    if not await t.until(lambda: t.companion.mode == "done", 20):
        return False
    await t.pause(4.0)
    end = ended(t)
    t.say(f"stopped with {len(end['left'])} steps left")
    record = next(r for r in t.bridge.workspace.snapshot()["records"] if r["source"] == t.case)
    return bool(end["problem"]) and bool(end["left"]) and record["revision"] == 0


async def scene_closeout(t: CedarbridgeTake) -> bool:
    """Two items in one email: the companion asks which one, the clerk picks, then it offers and does it."""
    await t.open()
    await t.open_work_item(read=3.0)
    if not await t.card():
        return False
    t.say(f"card: {t.companion.mode}")
    if t.companion.mode == "ask":
        await t.answer_with("1")
        if not await t.until(lambda: t.companion.mode in ("offer", "done"), 60):
            return False
    if t.companion.mode != "offer":
        return False
    left = t.companion.result["left"]
    await t.pause(4.0)
    await t.glide(28, 828, 0.6)
    await t.page.keyboard.press("Tab")
    t.say(f"clerk presses Tab: {left} actions handed over")
    if not await t.until(lambda: t.companion.mode == "done", 180):
        return False
    await t.pause(4.0)
    end = ended(t)
    t.say(f"run ended: {end['problem'] or 'all steps confirmed'} in {end['agent_ms'] / 1000:.0f} s")
    if end["checked"]:
        t.say("page says: " + end["checked"]["text"])
    return end["problem"] is None and not end["left"]


SCENES = {
    "simple": (scene_handover, "scenario_05"),
    "closeout": (scene_closeout, "scenario_11"),
    "handover": (scene_handover, "scenario_04"),
    "inline": (scene_handover, "scenario_06"),
    "ask": (scene_ask, "scenario_09"),
    "quiet": (scene_quiet, "scenario_08"),
    "stop": (scene_stop, "scenario_07"),
}
DEFAULT = ("handover", "ask", "quiet", "stop")


async def record(scene: str, judge: Any, settings: tuple, out: Path, headed: bool) -> tuple[bool, list[Path]]:
    play, case = SCENES[scene]
    cfg, cols, th = settings
    raw = out / f".raw-cedarbridge-{scene}"
    shutil.rmtree(raw, ignore_errors=True)
    bridge = CedarbridgeBridge(headless=not headed, record_dir=raw)
    await bridge.start()
    ok, narrator, take = False, None, None
    try:
        await bridge.page.context.add_init_script(script=POINTER_JS)
        companion = CedarbridgeCompanion(bridge, judge, cfg, th, cfg_columns=cols, log_path=None)
        take = CedarbridgeTake(scene, bridge, companion, out, case)
        take.watch()
        narrator = asyncio.ensure_future(take.narrate())
        ok = await play(take)
    except Exception as error:
        print(f"[{scene}] stopped by an error: {error!r}", flush=True)
    finally:
        if narrator:
            narrator.cancel()
        await bridge.stop()
    print(f"{'PASS' if ok else 'FAIL'}: scene {scene} ({case})", flush=True)
    name = f"cedarbridge_{scene}"
    if take:
        (out / f"{name}.json").write_text(json.dumps(
            {"scene": scene, "case": case, "judge": judge.name, "ok": ok, "events": take.events}, indent=2) + "\n")
    files = []
    video = await bridge.video_path()
    if video and video.exists():
        webm = out / f"{name}.webm"
        shutil.move(str(video), webm)
        files.append(webm)
        if shutil.which("ffmpeg"):
            mp4 = out / f"{name}.mp4"
            done = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264",
                                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)])
            if done.returncode == 0:
                files.append(mp4)
    shutil.rmtree(raw, ignore_errors=True)
    still = out / f"{name}.png"
    if still.exists():
        files.append(still)
    return ok, files


async def sweep(judge: Any, settings: tuple) -> list[dict[str, Any]]:
    """Every inbox email as a clerk would open it; hand over whenever there is an offer."""
    cfg, cols, th = settings
    rows = []
    for entry in CASES:
        case = entry["scenario_id"]
        async with CedarbridgeBridge(headless=True) as bridge:
            companion = CedarbridgeCompanion(bridge, judge, cfg, th, cfg_columns=cols, log_path=None, fast=True)
            page = await bridge.open("/mail")
            await page.locator(".mail-items a", has_text=subject_of(case)).first.click()
            await page.locator("#mail-message").wait_for()
            await asyncio.sleep(0.5)
            preview = page.locator("details.attachment summary")
            if await preview.count():
                await preview.first.click()
            moments = lambda: [h for h in companion.history if h["kind"] == "moment"]  # noqa: E731
            want = 2 if await preview.count() else 1
            for _ in range(600):
                if len(moments()) >= want and not companion.lock.locked():
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.3)
            last = moments()[-1] if moments() else {"outcome": "none", "reason": "no moment judged"}
            row = {"case": case, "expected": entry["expected_sop"], "outcome": last["outcome"], "reason": last["reason"],
                   "process": last.get("sop"), "p_working": last.get("p_working"), "saved": None, "check": ""}
            if companion.mode == "offer":
                await page.keyboard.press("Tab")
                for _ in range(1200):
                    if companion.mode == "done":
                        break
                    await asyncio.sleep(0.1)
                end = next((h for h in companion.history if h["kind"] == "run_ended"), None)
                row["saved"] = bool(end and end["problem"] is None)
                row["check"] = (end["checked"] or {}).get("text") if end and end["checked"] else (end or {}).get("problem")
            rows.append(row)
            print(f"{case}  {row['outcome']:<5} {row['reason']:<22} {str(row['process']):<26} "
                  f"saved+read back: {'-' if row['saved'] is None else 'yes' if row['saved'] else 'NO'}  {row['check'] or ''}",
                  flush=True)
    return rows


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scene", choices=[*SCENES, "all"], default="default")
    parser.add_argument("--judge", choices=["stub", "jev", "openai"], default="stub")
    parser.add_argument("--out", default=str(ROOT / "out/cedarbridge"))
    parser.add_argument("--headed", action="store_true", help="show the browser window while recording")
    parser.add_argument("--sweep", action="store_true", help="every inbox email, no video, one line each")
    args = parser.parse_args()
    load_env()
    judge = make_judge(args.judge)
    settings = load_desk_fitted(judge.name)
    print(f"judge: {judge.name}", flush=True)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.sweep:
        rows = await sweep(judge, settings)
        (out / f"sweep_{judge.name}.json").write_text(json.dumps(rows, indent=2) + "\n")
        tracing.flush()
        return 0
    scenes = SCENES if args.scene == "all" else DEFAULT if args.scene == "default" else [args.scene]
    results = {scene: await record(scene, judge, settings, out, args.headed) for scene in scenes}
    tracing.flush()
    print("\nOutput:")
    for scene, (ok, files) in results.items():
        for path in files:
            print(f"  {'PASS' if ok else 'FAIL'}  {scene:<9} {path}  ({path.stat().st_size / 1024:.0f} KB)")
    return 0 if all(ok for ok, _ in results.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
