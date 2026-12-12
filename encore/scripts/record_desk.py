"""Record the handover demo on the finance desk, without a human at the keyboard.

    uv run python scripts/record_desk.py                       # all scenes, scripted answers (rehearsal)
    uv run python scripts/record_desk.py --scene handover --judge jev --headed

Each scene is one take: a fresh browser with recording on, the clerk's part played at a human
pace, then <out>/desk_<scene>.webm, .png (the plan card) and, if ffmpeg is installed, .mp4.

<out>/desk_<scene>.json is the take's timeline for cutting the video. Besides what happened when
("clerk clicks ...", "mode -> offer", ...) it holds one "belief" event per judged moment (the
probability that a process is under way and clear, the gate, the top three processes, the outcome
and its reason), an "agent cursor" event each time the agent moves its cursor (x, y in the page),
a "card box" event with where the card is drawn, and a "page says: ..." event per status the page
confirmed during the run. All of it is caught from the recorder's side; the scenes are unchanged.

Scenes:
  handover   a vague email, the statement is opened, the plan appears, one Tab, every step runs
  lookalike  the same kind of vague email, but the attachment is an invoice: a different plan
  stop       the plan is handed over and stopped with Esc after the first rows
  quiet      a newsletter is read and archived: no card at any point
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

from encore import matcher, tracing
from encore.browser import Bridge
from encore.cli import load_env
from encore.handover import DeskCompanion
from encore.judge import PoolConfig, make_judge
from encore.matcheval import load_desk_fitted
from encore.policy import Thresholds

ROOT = Path(__file__).resolve().parents[1]
CARD_MODES = ("offer", "ask")


class RehearsalDesk:
    """Fixed answers for a rehearsal take. This is NOT a model: nothing is judged, no API key is needed.

    It becomes sure once the attachment is open and picks the process whose keywords the
    attachment contains, so the takes show the loop and its timing, not model quality.
    """

    name = "rehearsal-script"

    async def ask(self, state: dict[str, Any], questions: list[Any]) -> dict[str, dict[str, float]]:
        seen = bool(state.get("open_attachment"))
        text = json.dumps([state.get("open_email"), state.get("open_attachment")], ensure_ascii=False).lower()
        out = {}
        for q in questions:
            base = q.id.removesuffix("::rev")
            if base == matcher.WORKING:
                out[q.id] = {"yes": 0.95 if seen else 0.25, "no": 0.05 if seen else 0.75}
            elif base == matcher.PROCESS:
                hits = {o.id: sum(1 for cue in o.payload.get("cues", []) if cue.lower() in text) for o in q.options}
                best = max(hits, key=hits.get)
                sure = 0.93 if seen and hits[best] else 0.3
                out[q.id] = {o.id: sure if o.id == best else (1 - sure) / (len(q.options) - 1) for o in q.options}
            else:  # a column: the header past runs used most
                best = max(q.options, key=lambda o: o.prior or 0).id
                out[q.id] = {o.id: 0.94 if o.id == best else 0.06 / max(len(q.options) - 1, 1) for o in q.options}
        return out


def belief_of(companion: DeskCompanion, match: matcher.Match) -> dict[str, Any]:
    """The companion's belief at one judged moment, as the video's side panel shows it."""
    process = companion.decisions.get(matcher.PROCESS)
    ranked = sorted(process.probabilities.items(), key=lambda kv: -kv[1])[:3] if process else []
    titles = {s.id: s.title for s in companion.corpus}
    return {
        "working": round(match.p_working, 4),  # "a process is under way and it is clear which", p of yes
        "gate": companion.th.gate,
        "include": companion.th.include,
        "processes": [{"id": k, "title": titles.get(k, k), "p": round(p, 4)} for k, p in ranked],
        "outcome": match.outcome,
        "reason": match.reason,
        "process": match.sop_id,
        "left": (companion.pending or {}).get("left", 0) if match.outcome != "quiet" else 0,
    }


class DeskTake(Take):
    """The clerk's hand on the desk: point at a control by its name, then click it."""

    def __init__(self, scene: str, bridge: Bridge, companion: DeskCompanion, out: Path, case_id: str) -> None:
        super().__init__(scene, bridge, companion, out)
        self.case_id = case_id
        data = json.loads((ROOT / f"desk/data/{case_id}.json").read_text())
        self.email = next(e for e in data["emails"] if e["id"] == data["work_item"]["email_id"])
        self.email_name = f"{self.email['from']} — {self.email['subject']}"
        self.events: list[dict[str, Any]] = []  # what happened when, for cutting and captioning the video

    def say(self, text: str) -> None:
        self.events.append({"t": round(time.monotonic() - self.started, 2), "text": text})
        super().say(text)

    def watch(self) -> None:
        """Write down what the companion believed at every judged moment, and where the agent's cursor went.

        Both are caught from this side, without changing what the companion or the scene does:
        `present` is called once per judged moment with the settled match (and again after a
        question is answered), and the agent moves its drawn cursor with `bridge.cursor_to`.
        """
        companion, bridge = self.companion, self.bridge
        present, cursor_to = companion.present, bridge.cursor_to

        async def present_and_note(match: matcher.Match) -> None:
            belief = belief_of(companion, match)
            self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "belief", "belief": belief})
            top = belief["processes"][0] if belief["processes"] else {"id": "-", "p": 0.0}
            super(DeskTake, self).say(f"belief: under way {belief['working']:.2f} (gate {belief['gate']:.2f}), "
                                      f"{top['id']} {top['p']:.2f} -> {belief['outcome']} ({belief['reason']})")
            await present(match)

        async def cursor_and_note(x: float, y: float, *args: Any, **kwargs: Any) -> None:
            self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "agent cursor",
                                "x": round(x, 1), "y": round(y, 1)})
            return await cursor_to(x, y, *args, **kwargs)

        log = companion.log

        def log_and_note(kind: str, **data: Any) -> None:
            log(kind, **data)
            if kind == "run_ended":  # what the page confirmed, step by step, for captions that quote it
                for text in data.get("confirmed") or []:
                    self.events.append({"t": round(time.monotonic() - self.started, 2),
                                        "text": "page says: " + str(text).removeprefix("The page says: ")})

        companion.present = present_and_note
        companion.log = log_and_note
        bridge.cursor_to = cursor_and_note

    async def narrate(self) -> None:
        """Every change of the companion's mode, and where its card is on the page once it is drawn."""
        last = None
        while True:
            if self.companion.mode != last:
                last = self.companion.mode
                self.say(f"mode -> {last}")
                if last in (*CARD_MODES, "running", "done"):
                    asyncio.ensure_future(self.note_card(last))
            await asyncio.sleep(0.05)

    async def note_card(self, mode: str) -> None:
        """A "card box" event: the card's rectangle in the page (= in the video), read after it has settled."""
        try:
            await asyncio.sleep(0.6)
            box = await self.page.evaluate(
                "() => { const c = document.querySelector('#encore-root .efb-card');"
                " if (!c) return null; const r = c.getBoundingClientRect();"
                " return r.width > 40 && r.height > 40 ? [r.x, r.y, r.width, r.height] : null; }")
        except Exception:  # the take ended meanwhile
            return
        if box:
            self.events.append({"t": round(time.monotonic() - self.started, 2), "text": "card box", "mode": mode,
                                "box": [round(v, 1) for v in box]})

    async def open(self) -> None:
        await self.bridge.open(f"/desk/index.html?case={self.case_id}")
        await self.page.mouse.move(self.x, self.y)
        self.say("page loaded")
        await self.pause(1.8)

    async def click(self, name: str, seconds: float = 0.8) -> None:
        box = await self.page.get_by_role("button", name=name, exact=True).first.bounding_box()
        x, y = box["x"] + min(box["width"] / 2, 160), box["y"] + box["height"] / 2
        await self.glide(x, y, seconds)
        await self.pause(0.25)
        await self.page.mouse.click(x, y)
        self.say(f"clerk clicks {name}")

    async def open_work_item(self, read: float = 2.6) -> None:
        await self.click(self.email_name, 1.0)
        await self.pause(read)  # reading the email
        if self.email.get("attachments"):
            await self.click(f"Open {self.email['attachments'][0]['filename']}")
            await self.glide(640, 360, 0.7)  # looking at the attachment

    async def shot(self) -> None:
        await asyncio.sleep(0.4)
        await self.page.screenshot(path=str(self.out / f"desk_{self.scene}.png"))

    async def card(self, timeout: float = 45) -> bool:
        if not await self.until(lambda: self.companion.mode in CARD_MODES, timeout):
            self.say("no card appeared")
            return False
        await self.shot()
        return True

    async def answer_questions(self) -> None:
        """A close-call column question: the clerk picks the first option after reading it."""
        while self.companion.mode == "ask":
            before = self.companion.last_ui
            await self.pause(2.5)
            await self.page.keyboard.press("1")
            self.say("clerk answers 1")
            await self.until(lambda: self.companion.last_ui is not before, 10)


# ---------------------------------------------------------------------- scenes


async def scene_handover(t: DeskTake) -> bool:
    await t.open()
    await t.open_work_item()
    if not await t.card():
        return False
    await t.answer_questions()
    if t.companion.mode != "offer":
        return False
    left = t.companion.pending["left"]
    await t.pause(4.4)  # reading the plan
    await t.glide(28, 828, 0.6)  # hand off the mouse: the clerk's pointer leaves the page to the agent
    await t.page.keyboard.press("Tab")
    t.say(f"clerk presses Tab: {left} actions handed over")
    if not await t.until(lambda: t.companion.mode == "done", 120):
        return False
    await t.pause(4.0)
    ended = next(h for h in t.companion.history if h["kind"] == "run_ended")
    t.say(f"run ended: {ended['problem'] or 'all steps confirmed'} in {ended['agent_ms'] / 1000:.0f} s")
    return ended["problem"] is None and not ended["left"]


async def scene_stop(t: DeskTake) -> bool:
    await t.open()
    await t.open_work_item(read=1.5)
    if not await t.card():
        return False
    await t.answer_questions()
    await t.pause(1.9)
    await t.glide(28, 828, 0.6)  # out of the agent's way, as in the handover scene
    await t.page.keyboard.press("Tab")
    await t.until(lambda: t.companion.mode == "running", 10)
    await t.pause(7.0)  # the agent is a few rows in
    await t.page.keyboard.press("Escape")
    t.say("clerk presses Esc")
    if not await t.until(lambda: t.companion.mode == "done", 20):
        return False
    await t.pause(4.0)
    ended = next(h for h in t.companion.history if h["kind"] == "run_ended")
    t.say(f"stopped with {len(ended['left'])} steps left")
    return bool(ended["problem"]) and bool(ended["left"])


async def scene_quiet(t: DeskTake) -> bool:
    await t.open()
    await t.open_work_item(read=3.5)
    await t.pause(2.0)
    await t.click("Archive")
    await t.pause(2.5)
    shown = any(h["kind"] == "moment" and h["outcome"] != "quiet" for h in t.companion.history)
    t.say("no card at any point" if not shown else "a card was shown")
    await t.page.screenshot(path=str(t.out / f"desk_{t.scene}.png"))
    return not shown


SCENES = {
    "handover": (scene_handover, "recon-vague-pdf"),
    "lookalike": (scene_handover, "invoice-lookalike"),
    "stop": (scene_stop, "recon-northwind-oct"),
    "quiet": (scene_quiet, None),  # the first case whose work item starts no process
}


def quiet_case() -> str:
    for path in sorted((ROOT / "desk/data").glob("*.json")):
        case = json.loads(path.read_text())
        if case["work_item"]["sop"] == "none" and case.get("split") != "fresh":  # fresh cases stay untouched
            return path.stem
    raise SystemExit("no desk case with a work item that starts no process")


async def record(scene: str, judge: Any, settings: tuple, out: Path, headed: bool) -> tuple[bool, list[Path]]:
    play, case_id = SCENES[scene]
    case_id = case_id or quiet_case()
    cfg, cols, th = settings
    raw = out / f".raw-desk-{scene}"
    shutil.rmtree(raw, ignore_errors=True)
    bridge = Bridge(ROOT, headless=not headed, record_dir=raw)
    await bridge.start()
    ok, narrator, take = False, None, None
    try:
        await bridge.page.context.add_init_script(script=POINTER_JS)
        companion = DeskCompanion(bridge, judge, case_id, cfg, th, log_path=None, cfg_columns=cols)
        take = DeskTake(scene, bridge, companion, out, case_id)
        take.watch()
        narrator = asyncio.ensure_future(take.narrate())
        ok = await play(take)
    except Exception as error:
        print(f"[{scene}] stopped by an error: {error!r}", flush=True)
    finally:
        if narrator:
            narrator.cancel()
        await bridge.stop()  # the video file is complete only after this
    print(f"{'PASS' if ok else 'FAIL'}: scene {scene} ({case_id})", flush=True)
    if take:
        (out / f"desk_{scene}.json").write_text(json.dumps(
            {"scene": scene, "case": case_id, "judge": judge.name, "ok": ok, "events": take.events}, indent=2) + "\n")

    files = []
    video = await bridge.video_path()
    if video and video.exists():
        webm = out / f"desk_{scene}.webm"
        shutil.move(str(video), webm)
        files.append(webm)
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            mp4 = out / f"desk_{scene}.mp4"
            done = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264",
                                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)])
            if done.returncode == 0:
                files.append(mp4)
    shutil.rmtree(raw, ignore_errors=True)
    still = out / f"desk_{scene}.png"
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
        judge, settings = RehearsalDesk(), (PoolConfig(), PoolConfig(a=1.0), Thresholds())
    else:
        load_env()
        judge = make_judge(args.judge)
        settings = load_desk_fitted(judge.name)
        print(f"judge: {judge.name}", flush=True)

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    for scene in (SCENES if args.scene == "all" else [args.scene]):
        results[scene] = await record(scene, judge, settings, out, args.headed)

    tracing.flush()
    print("\nOutput:")
    for scene, (ok, files) in results.items():
        for path in files:
            print(f"  {'PASS' if ok else 'FAIL'}  {scene:<9} {path}  ({path.stat().st_size / 1024:.0f} KB)")
    return 0 if all(ok for ok, _ in results.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
