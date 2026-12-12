"""Record the demo video of the companion on the team's mockup page, without a human at the keyboard.

    uv run python scripts/record_demo.py                      # all three scenes, scripted answers
    uv run python scripts/record_demo.py --scene main --judge jev --headed

Each scene is one take: a fresh browser with recording on, the person's part played at a human
pace, then <out>/<scene>.webm, <scene>.png (the first card) and, if ffmpeg is installed, <scene>.mp4.

Scenes:
  main    read the reviews, answer or accept the card, check the edit, Enter, saved
  typing  the card comes up, the person types the description by hand, the card withdraws
  escape  the card comes up, the person presses Esc, nothing comes back
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from encore.browser import Bridge
from encore.cli import load_env, load_fitted
from encore.companion import Companion
from encore.judge import PoolConfig, make_judge
from encore.policy import Thresholds
from encore.schema import NO, YES

ROOT = Path(__file__).resolve().parents[1]
TEAM_ROOT = ROOT.parent  # served as the site root, so the mockup page is used unchanged
PAGE = "/webapp-mockup/index.html"
CASE = "wb-544-selene-hoodie"
REVIEWS = 'table[aria-label="Product Reviews"]'
FIELD = "#short-description"
CARD_MODES = ("offer", "ask", "ask_product")
SENTENCE = "Customers love how warm it is."


class RehearsalAnswers:
    """Fixed answers for a rehearsal take. This is NOT a model: nothing is judged, no API key is needed."""

    name = "rehearsal-script"
    excerpts = {"unit:197.1": 0.06, "unit:198.2": 0.08, "unit:198.4": 0.52}  # two clear noes, one close call

    async def ask(self, state: dict[str, Any], questions: list[Any]) -> dict[str, dict[str, float]]:
        out = {}
        for q in questions:
            if q.kind == "noul":
                p = self.excerpts.get(q.id, 0.95)
                out[q.id] = {YES: p, NO: 1 - p}
            else:
                ids = sorted(q.option_ids())
                best = "open_reviews" if "open_reviews" in ids else ids[0]
                out[q.id] = {i: (0.9 if i == best else 0.1 / max(len(ids) - 1, 1)) for i in ids}
        return out


# Playwright recordings do not show the mouse pointer, so the page draws one for the person.
# It lives in a shadow root outside #encore-root and outside <body>: moving it changes nothing
# that the page, the capture script or the overlay can see. While the agent uses the real mouse
# (window.__encoreActing) it stays where the person left it.
POINTER_JS = """(() => {
  if (window.top !== window || window.__demoPointer || location.href === 'about:blank') return;
  window.__demoPointer = true;
  const host = document.createElement('div');
  host.id = 'demo-pointer';
  host.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;z-index:2147483647;pointer-events:none;';
  const shadow = host.attachShadow({ mode: 'open' });
  shadow.innerHTML = '<div id="p" style="position:fixed;left:0;top:0;display:none;pointer-events:none;">' +
    '<svg width="22" height="22" viewBox="0 0 22 22" style="display:block">' +
    '<path d="M3 2 L3 18 L7.5 14 L10.5 20.5 L13 19.3 L10 13 L16 13 Z" fill="#111" stroke="#fff" ' +
    'stroke-width="1.5" stroke-linejoin="round"/></svg>' +
    '<span style="position:absolute;left:15px;top:19px;font:600 11px/1 system-ui,sans-serif;color:#fff;' +
    'background:#111;border:1px solid #fff;border-radius:4px;padding:2px 5px;">You</span></div>';
  const pointer = shadow.getElementById('p');
  const mount = () => {
    if (!host.isConnected && document.documentElement) document.documentElement.appendChild(host);
  };
  mount();
  document.addEventListener('DOMContentLoaded', mount);
  document.addEventListener('mousemove', (e) => {
    if (window.__encoreActing) return;
    mount();
    pointer.style.display = 'block';
    pointer.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)';
  }, { capture: true, passive: true });
})();"""


class Take:
    """One recording: the browser, the companion, and the person's hand at a human pace."""

    def __init__(self, scene: str, bridge: Bridge, companion: Companion, out: Path) -> None:
        self.scene, self.bridge, self.companion, self.out = scene, bridge, companion, out
        self.page = bridge.page
        self.started = time.monotonic()  # the recording starts with the tab
        self.x, self.y = 420.0, 260.0  # where the person's pointer is

    def say(self, text: str) -> None:
        print(f"[{self.scene} {time.monotonic() - self.started:5.1f}s] {text}", flush=True)

    async def narrate(self) -> None:
        """Print every change of the companion's mode with the time into the take."""
        last = None
        while True:
            if self.companion.mode != last:
                last = self.companion.mode
                self.say(f"mode -> {last}")
            await asyncio.sleep(0.05)

    async def pause(self, seconds: float) -> None:
        await asyncio.sleep(seconds)

    async def open(self) -> None:
        await self.bridge.open(PAGE)
        await self.page.mouse.move(self.x, self.y)  # the pointer shows up
        self.say("page loaded")
        await self.pause(1.5)

    async def glide(self, x: float, y: float, seconds: float = 0.6) -> None:
        """Move the pointer to (x, y) in small steps, slow enough to follow on video."""
        await self.page.mouse.move(self.x, self.y)  # the agent may have used the real mouse since
        hops, start = max(round(seconds / 0.03), 1), time.monotonic()
        for i in range(1, hops + 1):
            f = i / hops
            f = f * f * (3 - 2 * f)  # start and stop gently
            await self.page.mouse.move(self.x + (x - self.x) * f, self.y + (y - self.y) * f, steps=2)
            await asyncio.sleep(max(start + seconds * i / hops - time.monotonic(), 0))  # keep to the clock
        self.x, self.y = x, y

    async def box(self, selector: str) -> dict[str, float]:
        """Where the first match is in the viewport right now, plus the scroll position."""
        return await self.page.locator(selector).first.evaluate(
            """(el) => { const r = el.getBoundingClientRect(); return {
              left: r.left, top: r.top, right: r.right, bottom: r.bottom, view: innerHeight,
              at_top: scrollY <= 0, at_end: scrollY + innerHeight >= document.documentElement.scrollHeight - 2 }; }""")

    async def wheel(self, direction: int, notches: int = 1) -> None:
        for _ in range(notches):
            await self.page.mouse.wheel(0, 120 * direction)
            await asyncio.sleep(0.11)

    async def scroll_to_reviews(self) -> None:
        """Wheel down, one notch at a time, until the whole reviews table is on screen."""
        await self.glide(520, 430, 0.5)  # over the page, away from the corner where the card sits
        for _ in range(80):
            b = await self.box(REVIEWS)
            if b["bottom"] <= b["view"] - 120 or b["at_end"]:
                break
            await self.wheel(1)
        self.say("reviews in view")

    async def scroll_to_field(self) -> None:
        for _ in range(80):
            b = await self.box(FIELD)
            if b["top"] >= 220 or b["at_top"]:
                break
            await self.wheel(-1)

    async def read_reviews(self) -> None:
        """Run the pointer along the first review, as someone reading would."""
        b = await self.box(f"{REVIEWS} tbody tr td.review-text")
        await self.glide(b["left"] + 20, b["top"] + 18, 0.5)
        await self.glide(b["left"] + 110, b["top"] + 22, 0.9)  # stops short of where the card comes up

    async def until(self, predicate: Any, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            await asyncio.sleep(0.05)
        return predicate()

    async def shot(self) -> None:
        """A still of the first card, to check afterwards that the recording is not blank."""
        await asyncio.sleep(0.4)  # let the card finish drawing
        await self.page.screenshot(path=str(self.out / f"{self.scene}.png"))

    async def first_card(self, timeout: float = 45) -> bool:
        """Scroll to the reviews and wait for the companion to show a card."""
        await self.scroll_to_reviews()
        await self.read_reviews()
        if not await self.until(lambda: self.companion.mode in CARD_MODES, timeout):
            self.say("no card appeared")
            return False
        await self.shot()
        return True

    def count(self, kind: str) -> int:
        return sum(1 for h in self.companion.history if h["kind"] == kind)


# ---------------------------------------------------------------------- scenes


async def scene_main(t: Take) -> bool:
    """The whole task: read the reviews, answer or accept, check the prepared edit, Enter, saved."""
    c = t.companion
    await t.open()
    title = await t.box("h1.description-title")
    await t.glide(title["left"] + 10, title["top"] + 20, 0.6)
    await t.glide(title["left"] + 300, title["top"] + 24, 0.9)
    await t.pause(0.6)
    await t.scroll_to_reviews()
    await t.read_reviews()

    def moment() -> tuple[str, Any]:  # changes when the card changes, also from one question to the next
        return c.mode, (c.ask_unit or {}).get("id") if c.mode == "ask" else None

    shot_taken = False
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        seen, seen_at = moment(), time.monotonic()
        mode = seen[0]
        if mode in CARD_MODES and not shot_taken:
            shot_taken = True
            await t.shot()
        if mode == "done":
            await t.pause(3)
            break
        wait, key = {"ask_product": (2.0, "1"), "ask": (2.0, "1"), "offer": (2.5, "Tab"),
                     "confirm": (3.0, "Enter")}.get(mode, (0.0, None))
        if key is None:  # idle or running: nothing for the person to do
            await asyncio.sleep(0.1)
            continue
        await t.pause(max(wait - (time.monotonic() - seen_at), 0))  # time to read the card
        if moment() != seen:
            continue
        t.say(f"person presses {key}")
        await t.page.keyboard.press(key)
        await t.until(lambda: moment() != seen, 8)
    saved = [h for h in c.history if h["kind"] == "saved"]
    return c.mode == "done" and bool(saved) and bool(saved[-1]["verified"])


async def scene_typing(t: Take) -> bool:
    """The person writes the description by hand: the card must withdraw and stay away."""
    c = t.companion
    await t.open()
    if not await t.first_card():
        return False
    await t.pause(1.5)
    await t.scroll_to_field()
    b = await t.box(FIELD)
    await t.glide(b["left"] + 60, b["top"] + 30, 0.7)
    await t.page.mouse.click(t.x, t.y)
    await t.pause(0.5)
    t.say("person starts typing")
    words = SENTENCE.split(" ")
    for i, word in enumerate(words):  # slowly, with the small gap people leave between words
        await t.page.keyboard.type(word + (" " if i < len(words) - 1 else ""), delay=95)
        await t.pause(0.4)
    await t.until(lambda: t.count("withdrawn") > 0, 3)
    await t.pause(2)
    typed = await t.page.locator(FIELD).input_value()
    return c.mode == "idle" and t.count("withdrawn") > 0 and typed.endswith(SENTENCE)


async def scene_escape(t: Take) -> bool:
    """One Esc: the card goes away and no new one appears, whatever the person does next."""
    c = t.companion
    await t.open()
    if not await t.first_card():
        return False
    await t.pause(1.5)
    t.say("person presses Escape")
    await t.page.keyboard.press("Escape")
    if not await t.until(lambda: c.dismissed, 3):
        return False
    judged, quiet = t.count("decision"), True
    for direction in (-1, 1):  # up and down again, about 3 s
        for _ in range(13):
            await t.wheel(direction)
            quiet = quiet and c.mode == "idle"
    await t.pause(0.6)  # a scroll is reported once it has come to rest
    return c.dismissed and quiet and c.mode == "idle" and t.count("decision") == judged


SCENES = {"main": scene_main, "typing": scene_typing, "escape": scene_escape}


# ----------------------------------------------------------------------- takes


async def record(scene: str, judge: Any, cfg: PoolConfig, th: Thresholds, out: Path, headed: bool) -> tuple[bool, list[Path]]:
    raw = out / f".raw-{scene}"  # Playwright picks a random file name; it is renamed below
    shutil.rmtree(raw, ignore_errors=True)
    bridge = Bridge(TEAM_ROOT, headless=not headed, adapter="webapp_mockup", record_dir=raw)
    await bridge.start()
    ok, narrator = False, None
    try:
        await bridge.page.context.add_init_script(script=POINTER_JS)
        take = Take(scene, bridge, Companion(bridge, judge, CASE, cfg, th, log_path=None), out)
        narrator = asyncio.ensure_future(take.narrate())
        ok = await SCENES[scene](take)
    except Exception as error:
        print(f"[{scene}] stopped by an error: {error!r}", flush=True)
    finally:
        if narrator:
            narrator.cancel()
        await bridge.stop()  # the video file is complete only after this
    print(f"{'PASS' if ok else 'FAIL'}: scene {scene}", flush=True)

    files = []
    video = await bridge.video_path()
    if video and video.exists():
        webm = out / f"{scene}.webm"
        shutil.move(str(video), webm)
        files.append(webm)
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            mp4 = out / f"{scene}.mp4"
            done = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264",
                                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)])
            if done.returncode == 0:
                files.append(mp4)
    shutil.rmtree(raw, ignore_errors=True)
    still = out / f"{scene}.png"
    if still.exists():
        files.append(still)
    return ok, files


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scene", choices=[*SCENES, "all"], default="all")
    parser.add_argument("--judge", choices=["scripted", "stub", "jev", "openai"], default="scripted")
    parser.add_argument("--out", default="out/demo")
    parser.add_argument("--headed", action="store_true", help="show the browser window while recording")
    args = parser.parse_args()

    if args.judge == "scripted":
        print("REHEARSAL: scripted answers, not a model", flush=True)
        judge, cfg, th = RehearsalAnswers(), PoolConfig(), Thresholds()
    else:
        load_env()  # API keys from .env, as the CLI does
        judge = make_judge(args.judge)
        cfg, th = load_fitted(judge.name)
        print(f"judge: {judge.name}", flush=True)

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    for scene in (SCENES if args.scene == "all" else [args.scene]):
        results[scene] = await record(scene, judge, cfg, th, out, args.headed)

    print("\nOutput:")
    for scene, (ok, files) in results.items():
        for path in files:
            print(f"  {'PASS' if ok else 'FAIL'}  {scene:<7} {path}  ({path.stat().st_size / 1024:.0f} KB)")
    return 0 if all(ok for ok, _ in results.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
