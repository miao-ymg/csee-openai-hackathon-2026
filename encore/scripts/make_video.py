"""Cut the recorded screen takes into one captioned demo video.

    uv run python scripts/make_video.py             # docs/video_shots.json -> out/demo/final.mp4
    uv run python scripts/make_video.py --frames    # also save a still from the middle of every shot to out/demo/frames/
    uv run python scripts/make_video.py --plan      # print the cut plan only, render nothing
    uv run python scripts/make_video.py --output out/demo/next.mp4   # build somewhere else

The shot list in docs/video_shots.json is meant to be edited by hand. A shot is either a card
(title, line, small print) or a stretch of a take. Where a stretch starts and ends is given as
a timeline event of that take (out/demo/<take>.json, written by record_desk.py), so the cut
still fits after the takes are recorded again. A time is one of:

    12.5                                        seconds into the take
    "start" / "end"                             the first / last frame of the take
    {"event": "mode -> offer", "offset": 3}     the first event whose text starts like this, plus seconds
                                                ("which": "last" or a number picks another match)

Per shot: "speed" (a factor) or "fit_seconds" (speed up until the stretch lasts this long),
"min_seconds" (hold a still frame until the shot is this long), "hold" (which frame is held:
"start", "end", or seconds into the stretch) and "captions". A caption stays until the next one
or the end of the shot; "at" (seconds into the shot as shown, or a time as above) moves its
start. A shot is never shorter than its captions need to be read: it is held on a still frame.
A caption's "fill" puts text from the timeline into it, e.g. the number of actions handed over.

What else a take shot can carry:
    "section": ["Timing", "Quiet while it cannot tell"]   the criterion it answers, in the top band;
        or a list of {"at": <time>, "name": ..., "words": ...} to change it within the shot
    "camera": [{"at": <time>, "to": "card_top", "scale": 1.5, "ease": 1.2}, ...]
        a slow zoom toward a region of the take ("regions" under "layout", in take pixels; a region
        whose name starts with "card" follows the card's measured position sideways when the
        timeline has a "card box" event), "full" for the whole take, or "cursor" with "until" to
        follow the agent's cursor ("agent cursor" events), smoothed over "smooth" seconds; "lean":
        [x, weight] pulls it sideways toward x so a fixed thing (the card) stays in view.
        "align": "top" / "bottom" frames that edge of a region taller than the view. Each shot
        starts where the previous shot of the same take left the camera. Times are seconds into
        the shot as shown, or a time of the take as above.
    "belief": false   leave out the side panel "What Encore believes" (default: shown when the
        take's timeline has belief events). The panel is drawn from those events only.

Besides cards and takes (see scripts/video/extras.py):
    {"slide": {"kicker": ..., "title": ..., "lines": [...], "image": "out/figures/x.png", "caption": ...}, "seconds": 8}
        a still page; a line given as {"text": ..., "at": 2.5} appears 2.5 s into the slide
    {"insert": "langfuse", "title": ..., "caption": ..., "seconds": 8, "max_seconds": 20, "placeholder": {...}}
    {"insert_or": "agent_simple", "max_seconds": 40, "shots": [...]}
        with --insert agent_simple=clip.mp4 the clip plays (sped up to max_seconds if longer); without it
        the listed shots play as they are. For recordings of the native orb made on a teammate's Mac.
        a slot for a screen recording made elsewhere. With --insert langfuse=path/to/clip.mp4 the clip
        is placed in it (sped up if longer than max_seconds); without, a placeholder slide is shown
    "counter": true on a take shot   the side panel counts clicks, keystrokes and time instead
        (the "count" events written by scripts/record_manual.py)

A take whose timeline names a judge listed under "honesty" (keyword baseline, scripted answers)
carries that small fixed label; a take without a timeline can name its judge in the shot
("judge": "rehearsal-script"). Takes judged by a model (jev, openai) carry none.

The timeline's clock and the video do not start together, and the gap differs from take to take
(0.1 to 0.3 s). It is measured per take: the first click of the clerk is looked up in the video
as the frame where the page changes ("sync" in the shot list). An event time then points at the
frame that shows it. If that fails, "timeline_offset" is used.

Every shot is built to out/demo/video_build/NN_<id>.mp4 and the files are then joined without
encoding again. Between takes the picture dips to the background colour; shots that continue the
same take are cut straight. Captions, labels, cards and the panel are drawn by Chromium
(Playwright), system fonts only.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video import camera, extras, panel  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
FONT = '"Lato", "Ubuntu Sans", "Liberation Sans", "DejaVu Sans", Arial, sans-serif'
CRITERIA = ("Timing", "Trust", "Depth", "Fit")

LAYOUT = {  # every value can be overridden under "layout" in the shot list; the colours are the deck's
    "background": "#f7f6f2", "ink": "#14171d", "muted": "#5a616e", "grey": "#8b919d", "faint": "#c3c6cc",
    "accent": "#3346d3", "line": "#dad7cf", "warn": "#9a6400",
    "margin": 40,          # left and right of the picture
    "top_band": 60,        # room above the take for the criterion, the honesty label and the speed tag
    "gap": 32,             # between the take and the belief panel
    "panel_width": 528,
    "caption_height": 150, "caption_gap": 10,
    "caption_px": 38, "caption_min_px": 30, "caption_width": 1760, "label_px": 18,
    "transition": 0.35,    # dip to the background between takes
    "caption_fade": 0.25,
    "regions": {"card": [925, 8, 345, 844]},
}


def run(cmd: list[Any]) -> None:
    done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if done.returncode != 0:
        shown = " ".join(str(c) if len(str(c)) < 300 else str(c)[:300] + "…" for c in cmd)
        raise SystemExit(f"ffmpeg failed:\n  {shown}\n{done.stderr[-3000:]}")


def probe(path: Path, entries: str = "format=duration") -> str:
    done = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", entries,
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def ff_colour(css: str) -> str:
    return "0x" + css.lstrip("#")


# ---------------------------------------------------------------------- takes and times


class Take:
    """One recorded take: the video, and its timeline if record_desk.py wrote one."""

    def __init__(self, name: str, folder: Path, sync: dict[str, Any], fallback: float) -> None:
        self.name, self.video = name, folder / f"{name}.mp4"
        if not self.video.exists():
            raise SystemExit(f"take not found: {self.video}")
        self.seconds = float(probe(self.video))
        self.width, self.height = (int(v) for v in probe(self.video, "stream=width,height").split(",")[:2])
        self.judge, self.events, self.offset, self.synced = None, [], 0.0, False
        timeline = folder / f"{name}.json"
        if timeline.exists():
            data = json.loads(timeline.read_text())
            self.judge = data.get("judge")
            raw = data.get("events", [])
            measured = self.measure(raw, sync) if sync else None
            self.offset, self.synced = (measured, True) if measured is not None else (fallback, False)
            self.events = sorted(({**e, "t": e["t"] + self.offset} for e in raw), key=lambda e: e["t"])

    @property
    def beliefs(self) -> list[dict[str, Any]]:
        return [e for e in self.events if e["text"] == "belief" and isinstance(e.get("belief"), dict)]

    def measure(self, events: list[dict[str, Any]], sync: dict[str, Any]) -> float | None:
        """Seconds to add to an event time to get video time, read off the frame where the first click shows."""
        hit = next((e for e in events if e["text"].startswith(sync.get("event", "clerk clicks"))), None)
        if not hit:
            return None
        before, after = sync.get("before", 1.0), sync.get("after", 0.5)
        begin = max(hit["t"] - before, 0.0)
        done = subprocess.run(
            [FFMPEG, "-nostdin", "-loglevel", "error", "-ss", f"{begin:.3f}", "-t", f"{before + after:.3f}", "-i", str(self.video),
             "-vf", "select='gte(scene,0)',metadata=print:file=-", "-an", "-f", "null", "-"], capture_output=True, text=True)
        changes = re.findall(r"pts_time:([\d.]+)\s+lavfi\.scene_score=([\d.]+)", done.stdout)
        if not changes:
            return None
        at, change = max(((float(t), float(c)) for t, c in changes), key=lambda pair: pair[1])
        return begin + at - hit["t"] if change >= sync.get("min_change", 0.02) else None

    def event(self, prefix: str, which: Any = "first") -> dict[str, Any]:
        hits = [e for e in self.events if e["text"].startswith(prefix)]
        if not hits:
            seen = "\n".join(f"    {e['t']:6.2f}  {e['text']}" for e in self.events if e["text"] != "agent cursor")
            raise SystemExit(f"take {self.name}: no timeline event starts with {prefix!r}. It has:\n{seen or '    (no timeline file)'}")
        return hits[0] if which == "first" else hits[-1] if which == "last" else hits[int(which) - 1]

    def at(self, spec: Any) -> float:
        """A time from the shot list as seconds into the video file."""
        if isinstance(spec, (int, float)):
            t = float(spec)
        elif spec == "start":
            t = 0.0
        elif spec == "end":
            t = self.seconds
        elif isinstance(spec, dict) and "event" in spec:
            t = self.event(spec["event"], spec.get("which", "first"))["t"] + spec.get("offset", 0.0)
        else:
            raise SystemExit(f"take {self.name}: cannot read the time {spec!r}")
        return min(max(t, 0.0), self.seconds)

    def card_box(self, before: float) -> list[float] | None:
        """Where the card was drawn, as measured by the recorder, last before this video time."""
        boxes = [e["box"] for e in self.events if e["text"] == "card box" and e["t"] <= before + 1.0 and e.get("box")]
        return boxes[-1] if boxes else None


def caption_text(cap: dict[str, Any], take: Take) -> str:
    """The caption with its {placeholders} filled from the timeline, e.g. the number of actions handed over."""
    text = cap["text"]
    for key, rule in cap.get("fill", {}).items():
        value = str(rule.get("default", ""))
        for e in take.events:
            found = re.search(rule["pattern"], e["text"]) if e["text"].startswith(rule["event"]) else None
            if found:
                value = found.group(1)
                break
        text = text.replace("{" + key + "}", value)
    return text


def speed_tag(speed: float) -> str:
    return f"{speed:.1f}".rstrip("0").rstrip(".") + "× speed"


def clock(shot: dict[str, Any], t: float) -> float:
    """A video time of the take as seconds into the shot as shown (after the speed-up and the held frame)."""
    s = (t - shot["a"]) / shot["speed"]
    return s + shot["held"] if s > shot["hold_at"] + 1e-6 else s


def plan_shot(index: int, cfg: dict[str, Any], takes: dict[str, Take], spec: dict[str, Any]) -> dict[str, Any]:
    shot = {"index": index, "id": cfg.get("id", f"shot{index}"), "notes": [], "cfg": cfg}
    if "card" in cfg:
        return shot | {"kind": "card", "card": cfg["card"], "seconds": float(cfg.get("seconds", 3)), "captions": [],
                       "take": None, "sections": []}
    if "insert" in cfg:
        clip = spec.get("_inserts", {}).get(cfg["insert"])
        if clip:
            length = float(probe(clip))
            speed = max(length / float(cfg.get("max_seconds", 20)), 1.0)
            return shot | {"kind": "clip", "clip": clip, "speed": speed, "seconds": length / speed, "captions": [],
                           "take": None, "sections": []}
        ph = cfg.get("placeholder", {}) | {"small": f"make_video.py --insert {cfg['insert']}=<your clip.mp4>"}
        cfg = {**cfg, "slide": {"kicker": cfg.get("kicker", ""), "title": cfg.get("title", ""),
                                "placeholder": ph, "caption": cfg.get("caption")}}
        shot["notes"].append(f"placeholder: no clip given for {cfg['insert']!r}")
    if "slide" in cfg:
        reading = spec.get("reading", {})
        cap = cfg["slide"].get("caption") or ""
        need = max(reading.get("min_seconds", 2.5), len(cap) / reading.get("chars_per_second", 14)) if cap else 0
        seconds = max(float(cfg.get("seconds", 4)), need, extras.slide_states(cfg["slide"])[-1] + 2.0)
        return shot | {"kind": "slide", "slide": cfg["slide"], "seconds": seconds, "captions": [],
                       "take": None, "sections": []}
    take = takes[cfg["take"]]
    a, b = take.at(cfg.get("start", "start")), take.at(cfg.get("end", "end"))
    if b - a < 0.2:
        raise SystemExit(f"shot {shot['id']}: it ends before it starts ({a:.2f} s to {b:.2f} s of {take.name})")
    speed = float(cfg.get("speed", 1.0))
    if "fit_seconds" in cfg:
        speed = max((b - a) / float(cfg["fit_seconds"]), 1.0)  # never slowed down
    played = (b - a) / speed

    reading = spec.get("reading", {})
    rate, least = reading.get("chars_per_second", 14), reading.get("min_seconds", 2.5)
    caps = cfg.get("captions", [])
    texts = [caption_text(c, take) for c in caps]
    needs = [max(least, len(t) / rate) for t in texts]
    total = max(played, float(cfg.get("min_seconds", 0)), sum(needs))
    hold = cfg.get("hold", "end")  # where the still frame is held, in seconds of the shot as shown
    hold_at = 0.0 if hold == "start" else played if hold == "end" else min(max(float(hold) / speed, 0.0), played)
    timed = any("at" in c for c in caps)
    starts: list[float] = []
    for _ in range(3):
        stretch = 1.0 if timed or not needs else total / sum(needs)  # untimed captions share the shot by length
        starts, now = [], 0.0
        for cap, need in zip(caps, needs):
            at = cap.get("at", now)
            if isinstance(at, (int, float)):
                start = float(at)
            else:  # an event of the take: after the held frame it comes later by the hold
                start = (take.at(at) - a) / speed
                start += total - played if start > hold_at else 0.0
            starts.append(start)
            now = start + need * stretch
        if not starts or starts[-1] + needs[-1] <= total + 0.001:
            break
        total = starts[-1] + needs[-1]  # the last caption still has to be read
    captions = []
    for i, (cap, text, need, start) in enumerate(zip(caps, texts, needs, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        if "for" in cap:
            end = min(end, start + float(cap["for"]))
        if end - start < need - 0.05:
            shot["notes"].append(f"caption {i + 1} is up for {end - start:.1f} s, reading it takes {need:.1f} s")
        captions.append({"text": text, "start": start, "end": end})
    held = total - played
    if held > 0.05:
        where = "first frame" if hold_at <= 0 else "last frame" if hold_at >= played else f"frame at {hold_at:.1f} s"
        shot["notes"].append(f"held on the {where} for {held:.1f} s")
    honesty = dict(spec.get("honesty", {}))
    if "rehearsal" in spec:  # the older single-judge form
        honesty.setdefault(spec["rehearsal"]["judge"], spec["rehearsal"]["label"])
    judge = take.judge or cfg.get("judge")  # the timeline says who judged; a take without one can name it in the shot
    shot |= {
        "kind": "take", "take": take, "a": a, "b": b, "speed": speed, "played": played,
        "hold_at": hold_at, "held": held, "seconds": total, "captions": captions, "judge": judge,
        "label": honesty.get(judge) if judge else None,
        "tag": speed_tag(speed) if abs(speed - 1.0) > 0.01 else None,
        "with_panel": bool(cfg.get("counter")) or (bool(cfg.get("belief", True)) and bool(take.beliefs)),
    }
    shot["sections"] = plan_sections(shot)
    return shot


def shot_seconds(shot: dict[str, Any], spec: Any) -> float:
    """A time of the shot list as seconds into the shot as shown: a number is already that."""
    if isinstance(spec, (int, float)):
        return float(spec)
    return min(max(clock(shot, shot["take"].at(spec)), 0.0), shot["seconds"])


def plan_sections(shot: dict[str, Any]) -> list[dict[str, Any]]:
    sec = shot["cfg"].get("section")
    if not sec:
        return []
    items = [{"at": 0, "name": sec[0], "words": sec[1] if len(sec) > 1 else ""}] if isinstance(sec[0], str) else sec
    out = sorted(({"start": shot_seconds(shot, it.get("at", 0)), "name": it["name"], "words": it.get("words", "")}
                  for it in items), key=lambda s: s["start"])
    for i, s in enumerate(out):
        s["end"] = out[i + 1]["start"] if i + 1 < len(out) else shot["seconds"]
    return out


def plan_camera(shot: dict[str, Any], start: camera.Rect, lay: dict[str, Any]) -> camera.Rect:
    """Turn the shot's camera moves into knots; returns where the camera ends, for the next shot."""
    take = shot["take"]
    tw, th = take.width, take.height
    moves = []
    for m in shot["cfg"].get("camera", []):
        t, ease, to = shot_seconds(shot, m.get("at", 0)), float(m.get("ease", 1.2)), m.get("to", "full")
        scale = float(m.get("scale", 1.0))
        if to == "full":
            moves.append({"t": t, "ease": ease, "rect": camera.full(tw, th)})
        elif to == "cursor":
            until = shot_seconds(shot, m["until"]) if "until" in m else shot["seconds"]
            points = [(clock(shot, e["t"]), e["x"], e["y"]) for e in take.events if e["text"] == "agent cursor"]
            lean = (float(m["lean"][0]), float(m["lean"][1])) if m.get("lean") else None
            path = camera.follow(points, t + ease, until, scale, float(m.get("smooth", 1.0)), tw, th, lean=lean)
            if path:
                moves.append({"t": t, "ease": ease, "path": path})
            else:
                shot["notes"].append("no agent cursor in the timeline: the camera does not follow")
        else:
            box = list(lay["regions"][to]) if isinstance(to, str) else list(to)
            measured = take.card_box(shot["a"] + t * shot["speed"]) if isinstance(to, str) and to.startswith("card") else None
            if measured:  # the card may have moved since the regions were written down: follow it sideways
                box[0] += measured[0] - lay["regions"]["card"][0]
            moves.append({"t": t, "ease": ease, "rect": camera.region(box, scale, m.get("align", "center"), tw, th)})
    shot["knots"], end = camera.knots(start, moves, shot["seconds"])
    note = camera.describe(shot["knots"], tw)
    if note:
        shot["notes"].append(note)
    return end


# ---------------------------------------------------------------------- geometry


def place(lay: dict[str, Any], w: int, h: int, take: Take, with_panel: bool) -> tuple[tuple[int, ...], tuple[int, ...] | None]:
    """The take's box on screen (x, y, w, h) and the panel's box beside it, if any."""
    room_h = h - lay["top_band"] - lay["caption_height"] - lay["caption_gap"]
    room_w = w - 2 * lay["margin"] - ((lay["gap"] + lay["panel_width"]) if with_panel else 0)
    scale = min(room_w / take.width, room_h / take.height)
    tw, th = int(take.width * scale / 2) * 2, int(take.height * scale / 2) * 2
    y = lay["top_band"] + (room_h - th) // 2
    if not with_panel:
        return ((w - tw) // 2, y, tw, th), None
    x = lay["margin"]
    px = x + tw + lay["gap"]
    return (x, y, tw, th), (px, y, w - lay["margin"] - px, th)


# ---------------------------------------------------------------------- pictures (Chromium)


def page_html(body: str, lay: dict[str, Any], w: int, h: int, background: str = "transparent") -> str:
    return f"""<!doctype html><html style="background:{background}"><head><meta charset="utf-8"></head>
      <body style="margin:0;background:{background};font-family:{html.escape(FONT)};color:{lay['ink']}">
      <div id="box" style="width:{w}px;height:{h}px;position:relative">{body}</div></body></html>"""


def card_html(card: dict[str, str], lay: dict[str, Any], w: int, h: int) -> str:
    e = html.escape
    body = f"""<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center">
      <div style="font-size:176px;font-weight:900;letter-spacing:-3px;line-height:1">{e(card['title'])}</div>
      <div style="width:120px;height:6px;border-radius:3px;background:{lay['accent']};margin:44px 0 40px"></div>
      <div style="font-size:54px;font-weight:400;max-width:1800px;text-align:center;line-height:1.25;text-wrap:balance">{e(card.get('line', ''))}</div>
      <div style="font-size:28px;font-weight:400;color:{lay['muted']};margin-top:64px;letter-spacing:0.3px">{e(card.get('small', ''))}</div>
    </div>"""
    return page_html(body, lay, w, h, lay["background"])


def background_html(lay: dict[str, Any], w: int, h: int, box: tuple[int, ...], panel_box: tuple[int, ...] | None) -> str:
    shadow = "0 1px 2px rgba(20,23,29,.06), 0 10px 30px rgba(20,23,29,.08)"
    x, y, tw, th = box
    body = (f'<div style="position:absolute;left:{x - 1}px;top:{y - 1}px;width:{tw}px;height:{th}px;'
            f'border:1px solid {lay["line"]};box-shadow:{shadow};background:#fff"></div>')
    if panel_box:
        px, py, pw, ph = panel_box
        body += (f'<div style="position:absolute;left:{px}px;top:{py}px;width:{pw}px;height:{ph}px;'
                 f'border-radius:14px;box-shadow:{shadow};background:#fff"></div>')
    return page_html(body, lay, w, h, lay["background"])


def caption_html(text: str, lay: dict[str, Any], w: int, px: int) -> str:
    body = f"""<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center">
      <div id="text" style="max-width:{lay['caption_width']}px;font:400 {px}px/1.3 {html.escape(FONT)};color:{lay['ink']};
        text-align:center;text-wrap:balance">{html.escape(text)}</div></div>"""
    return page_html(body, lay, w, lay["caption_height"])


def section_html(name: str, words: str, lay: dict[str, Any], w: int, left: int) -> str:
    """The four criteria in a row, the one this shot answers in the accent colour, then what it shows."""
    items = "".join(
        f'<span style="color:{lay["accent"] if c.lower() == name.lower() else lay["faint"]}">{html.escape(c)}</span>'
        for c in CRITERIA)
    body = f"""<div style="position:absolute;left:{left}px;top:0;height:100%;display:flex;align-items:center;gap:22px;white-space:nowrap">
      <div style="display:flex;gap:20px;font:700 18px/1 {html.escape(FONT)};letter-spacing:2.6px;text-transform:uppercase">{items}</div>
      <div style="width:1px;height:24px;background:{lay['line']}"></div>
      <div style="font:400 23px/1 {html.escape(FONT)};color:{lay['ink']}">{html.escape(words)}</div></div>"""
    return page_html(body, lay, w, lay["top_band"])


def band_html(text: str, lay: dict[str, Any], w: int, right: int, colour: str, dot: bool) -> str:
    """A small label in the band above the take, its right end at `right`."""
    mark = f'<span style="width:9px;height:9px;border-radius:50%;background:{colour};margin-right:10px"></span>' if dot else ""
    body = f"""<div id="label" style="position:absolute;right:{w - right}px;top:0;height:100%;display:flex;align-items:center;
      font:600 {lay['label_px']}px/1 {html.escape(FONT)};color:{colour};letter-spacing:0.3px;white-space:nowrap">{mark}{html.escape(text)}</div>"""
    return page_html(body, lay, w, lay["top_band"])


def panel_template(lay: dict[str, Any], pw: int, ph: int) -> str:
    text = panel.TEMPLATE.read_text()
    for key, value in {"__W__": pw, "__H__": ph, "__FONT__": FONT, "__INK__": lay["ink"], "__MUTED__": lay["muted"],
                       "__GREY__": lay["grey"], "__FAINT__": lay["faint"], "__ACCENT__": lay["accent"],
                       "__LINE__": lay["line"]}.items():
        text = text.replace(key, str(value))
    return text


def draw_pictures(shots: list[dict[str, Any]], lay: dict[str, Any], w: int, h: int, fps: int, build: Path) -> None:
    """Draw every card, caption, label and panel frame once, in one browser, and note the files on their shot."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        backgrounds: dict[tuple, Path] = {}
        for shot in shots:
            stem = build / f"{shot['index']:02d}_{shot['id']}"
            if shot["kind"] == "card":
                shot["picture"] = Path(f"{stem}_card.png")
                page.set_content(card_html(shot["card"], lay, w, h))
                page.screenshot(path=str(shot["picture"]))
                continue
            if shot["kind"] == "slide":
                shot["pictures"] = []
                for i, at in enumerate(extras.slide_states(shot["slide"])):
                    picture = Path(f"{stem}_slide{i + 1}.png")
                    page.set_content(extras.slide_html(shot["slide"], lay, w, h, FONT, ROOT, at))
                    page.wait_for_load_state("load")
                    page.screenshot(path=str(picture))
                    shot["pictures"].append((at, picture))
                continue
            if shot["kind"] == "clip":
                top, bottom = lay["top_band"], lay["caption_height"] + lay["caption_gap"]
                cw, ch = (int(v) for v in probe(shot["clip"], "stream=width,height").split(",")[:2])
                room_w, room_h = w - 2 * lay["margin"], h - top - bottom
                scale = min(room_w / cw, room_h / ch)
                bw, bh = int(cw * scale / 2) * 2, int(ch * scale / 2) * 2
                shot["box"] = ((w - bw) // 2, top + (room_h - bh) // 2, bw, bh)
                shot["picture"] = Path(f"{stem}_frame.png")
                page.set_content(extras.clip_frame_html(shot["cfg"].get("title", ""), shot["cfg"].get("caption", ""),
                                                        lay, w, h, FONT, shot["box"]))
                page.screenshot(path=str(shot["picture"]))
                continue
            key = (shot["box"], shot["panel_box"])
            if key not in backgrounds:
                backgrounds[key] = build / f"background_{len(backgrounds)}.png"
                page.set_content(background_html(lay, w, h, shot["box"], shot["panel_box"]))
                page.screenshot(path=str(backgrounds[key]))
            shot["background"] = backgrounds[key]
            for i, cap in enumerate(shot["captions"]):
                px = lay["caption_px"]
                while True:
                    page.set_content(caption_html(cap["text"], lay, w, px))
                    lines = page.evaluate(
                        "() => Math.round(document.getElementById('text').getBoundingClientRect().height"
                        " / parseFloat(getComputedStyle(document.getElementById('text')).lineHeight))")
                    if lines <= 2 or px <= lay["caption_min_px"]:
                        break
                    px -= 2
                if lines > 2:
                    raise SystemExit(f"shot {shot['id']}: caption {i + 1} does not fit in two lines, shorten it:\n  {cap['text']}")
                if px != lay["caption_px"]:
                    shot["notes"].append(f"caption {i + 1} set at {px} px to fit two lines")
                cap["picture"] = Path(f"{stem}_caption{i + 1}.png")
                page.locator("#box").screenshot(path=str(cap["picture"]), omit_background=True)
            x, _, tw, _ = shot["box"]
            right = (shot["panel_box"][0] + shot["panel_box"][2]) if shot["panel_box"] else x + tw
            for i, sec in enumerate(shot["sections"]):
                sec["picture"] = Path(f"{stem}_section{i + 1}.png")
                page.set_content(section_html(sec["name"], sec["words"], lay, w, x))
                page.locator("#box").screenshot(path=str(sec["picture"]), omit_background=True)
            label_width = 0
            if shot["label"]:
                shot["label_picture"] = Path(f"{stem}_label.png")
                page.set_content(band_html(shot["label"], lay, w, right, lay["warn"], True))
                label_width = page.evaluate("() => document.getElementById('label').getBoundingClientRect().width")
                page.locator("#box").screenshot(path=str(shot["label_picture"]), omit_background=True)
            if shot["tag"]:
                tag_right = x + tw if shot["panel_box"] else right - (label_width + 28 if label_width else 0)
                shot["tag_picture"] = Path(f"{stem}_tag.png")
                page.set_content(band_html(shot["tag"], lay, w, int(tag_right), lay["muted"], False))
                page.locator("#box").screenshot(path=str(shot["tag_picture"]), omit_background=True)
            if shot["panel_box"] and shot["cfg"].get("counter"):
                draw_counter(page, shot, lay, fps, stem)
            elif shot["panel_box"]:
                draw_panel(page, shot, lay, fps, build, stem)
        browser.close()


def draw_panel(page: Any, shot: dict[str, Any], lay: dict[str, Any], fps: int, build: Path, stem: Path) -> None:
    """The panel's frames for this shot, as a concat list of pictures and how long each is shown."""
    _, _, pw, ph = shot["panel_box"]
    page.set_content(panel_template(lay, pw, ph))
    page.evaluate("() => document.fonts.ready")
    store = build / "panel"
    store.mkdir(exist_ok=True)
    drawn: dict[str, Path] = {}

    def draw(state: dict[str, Any]) -> Path:
        key = hashlib.sha1(json.dumps([state, pw, ph], sort_keys=True).encode()).hexdigest()[:16]
        if key not in drawn:
            path = store / f"{key}.png"
            if not path.exists():
                page.evaluate("s => render(s)", state)
                page.locator("#panel").screenshot(path=str(path), omit_background=True)
            drawn[key] = path
        return drawn[key]

    take = shot["take"]
    first, steps = panel.changes(take.events, shot["judge"], lambda t: clock(shot, t), shot["a"], shot["b"])
    shown = panel.frames(first, steps, shot["seconds"], fps, draw)
    listing = Path(f"{stem}_panel.txt")
    lines = ["ffconcat version 1.0"]
    for path, seconds in shown:
        lines += [f"file '{path}'", f"duration {seconds:.4f}"]
    lines.append(f"file '{shown[-1][0]}'")
    listing.write_text("\n".join(lines) + "\n")
    shot["panel_list"] = listing
    shot["panel_changes"] = len(steps)


def draw_counter(page: Any, shot: dict[str, Any], lay: dict[str, Any], fps: int, stem: Path) -> None:
    """The by-hand counter's frames for this shot, as a concat list like the belief panel's."""
    _, _, pw, ph = shot["panel_box"]
    first, steps = extras.counter_states(shot["take"].events, lambda t: clock(shot, t), shot["a"], shot["b"], shot["seconds"])
    states, drawn = [(0.0, first), *steps], []
    for i, (at, state) in enumerate(states):
        path = Path(f"{stem}_counter{i:03d}.png")
        page.set_content(extras.counter_html(state, lay, pw, ph, FONT))
        page.locator("#panel").screenshot(path=str(path), omit_background=True)
        drawn.append((min(at, shot["seconds"]), path))
    lines = ["ffconcat version 1.0"]
    for i, (at, path) in enumerate(drawn):
        until = drawn[i + 1][0] if i + 1 < len(drawn) else shot["seconds"]
        lines += [f"file '{path}'", f"duration {max(until - at, 1 / fps):.4f}"]
    lines.append(f"file '{drawn[-1][1]}'")
    listing = Path(f"{stem}_panel.txt")
    listing.write_text("\n".join(lines) + "\n")
    shot["panel_list"], shot["panel_changes"] = listing, len(steps)


# ---------------------------------------------------------------------- video (ffmpeg)


def encode(fps: int) -> list[str]:
    return ["-r", str(fps), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-an", "-movflags", "+faststart"]


def dips(shot: dict[str, Any], lay: dict[str, Any]) -> list[str]:
    """Fade from and to the background colour where the shot meets another take or a card."""
    paper, total, out = ff_colour(lay["background"]), shot["seconds"], []
    if shot["fade_in"]:
        out.append(f"fade=t=in:st=0:d={min(shot['fade_in'], total / 3):.3f}:color={paper}")
    if shot["fade_out"]:
        d = min(shot["fade_out"], total / 3)
        out.append(f"fade=t=out:st={total - d:.3f}:d={d:.3f}:color={paper}")
    return out


def build_card(shot: dict[str, Any], lay: dict[str, Any], fps: int, out: Path) -> None:
    run([FFMPEG, "-nostdin", "-y", "-loglevel", "error", "-loop", "1", "-framerate", fps, "-t", f"{shot['seconds']:.3f}",
         "-i", shot["picture"], "-vf", ",".join([*dips(shot, lay), "format=yuv420p"]), *encode(fps), out])


def build_slide(shot: dict[str, Any], lay: dict[str, Any], fps: int, out: Path) -> None:
    """A slide: one still, or one still per line that appears, joined at their times."""
    pics = shot["pictures"]
    lines = ["ffconcat version 1.0"]
    for i, (at, path) in enumerate(pics):
        until = pics[i + 1][0] if i + 1 < len(pics) else shot["seconds"]
        lines += [f"file '{path}'", f"duration {until - at:.4f}"]
    lines.append(f"file '{pics[-1][1]}'")
    listing = out.with_suffix(".txt")
    listing.write_text("\n".join(lines) + "\n")
    run([FFMPEG, "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
         "-vf", ",".join([f"fps={fps}", *dips(shot, lay), "format=yuv420p"]), "-t", f"{shot['seconds']:.3f}", *encode(fps), out])


def build_clip(shot: dict[str, Any], lay: dict[str, Any], fps: int, out: Path) -> None:
    """An inserted screen recording, scaled into its box on the frame."""
    x, y, bw, bh = shot["box"]
    graph = (f"[1:v]setpts=(PTS-STARTPTS)/{shot['speed']:.6f},fps={fps},scale={bw}:{bh}:flags=lanczos,setsar=1[c];"
             f"[0:v][c]overlay={x}:{y}:eof_action=repeat,{','.join([*dips(shot, lay), 'format=yuv420p'])}[out]")
    run([FFMPEG, "-nostdin", "-y", "-loglevel", "error", "-loop", "1", "-framerate", fps, "-t", f"{shot['seconds']:.3f}",
         "-i", shot["picture"], "-i", shot["clip"], "-filter_complex", graph, "-map", "[out]",
         "-t", f"{shot['seconds']:.3f}", *encode(fps), out])


def build_take(shot: dict[str, Any], lay: dict[str, Any], w: int, h: int, fps: int, out: Path) -> None:
    x, y, tw, th = shot["box"]
    total, hold_at, held, take = shot["seconds"], shot["hold_at"], shot["held"], shot["take"]
    loop = ["-loop", "1", "-framerate", str(fps), "-t", f"{total:.3f}"]
    cmd = [FFMPEG, "-nostdin", "-y", "-loglevel", "error", *loop, "-i", shot["background"],
           "-ss", f"{shot['a']:.3f}", "-t", f"{shot['b'] - shot['a']:.3f}", "-i", take.video]
    chain = [
        # frames after the held one are moved later by the hold; fps then repeats the held frame to fill the gap
        f"setpts='(PTS-STARTPTS)/{shot['speed']:.6f}+gt(T-STARTT,{hold_at * shot['speed'] + 0.001:.3f})*{held:.3f}/TB'",
        f"fps={fps}", f"tpad=stop_mode=clone:stop_duration={held + 1:.3f}",
    ]
    persp = camera.perspective(shot["knots"], fps, take.width, take.height)
    if persp:
        chain.append(persp)
    if (tw, th) != (take.width, take.height):
        chain.append(f"scale={tw}:{th}:flags=lanczos")
    graph = [f"[1:v]{','.join(chain)},setsar=1[take]", f"[0:v][take]overlay={x}:{y}:eof_action=repeat[v0]"]
    n, inputs = 0, 2
    if shot.get("panel_list"):
        px, py, _, _ = shot["panel_box"]
        cmd += ["-f", "concat", "-safe", "0", "-i", shot["panel_list"]]
        graph += [f"[{inputs}:v]fps={fps},format=rgba[p{inputs}]", f"[v{n}][p{inputs}]overlay={px}:{py}:eof_action=repeat[v{n + 1}]"]
        n, inputs = n + 1, inputs + 1

    fade = lay["caption_fade"]
    over = []  # (picture, y, fade in at, fade out at, enable window)
    for c in shot["captions"]:
        fin = c["start"] if (c["start"] > 0.05 or not shot["fade_in"]) else None
        fout = c["end"] - fade if c["end"] < total - 0.05 else None
        over.append((c["picture"], h - lay["caption_height"], fin, fout, ("in", c["start"], c["end"])))
    for i, sec in enumerate(shot["sections"]):
        fin = sec["start"] if (i > 0 or shot["section_fades"]) and not (sec["start"] < 0.05 and shot["fade_in"]) else None
        fout = sec["end"] - fade if sec["end"] < total - 0.05 else None
        over.append((sec["picture"], 0, fin, fout, ("in", sec["start"], sec["end"])))
    if shot.get("label_picture"):
        over.append((shot["label_picture"], 0, None, None, None))
    if shot.get("tag_picture"):  # not while the still frame is held
        over.append((shot["tag_picture"], 0, None, None, ("out", hold_at, hold_at + held) if held > 0.05 else None))
    for picture, oy, fin, fout, window in over:
        cmd += [*loop, "-i", picture]
        fades = ["format=rgba"]
        if fin is not None:
            fades.append(f"fade=t=in:st={fin:.3f}:d={fade:.3f}:alpha=1")
        if fout is not None:
            fades.append(f"fade=t=out:st={fout:.3f}:d={fade:.3f}:alpha=1")
        if window is None:
            enable = ""
        elif window[0] == "out":
            enable = f":enable='lt(t,{window[1]:.3f})+gte(t,{window[2]:.3f})'"
        else:
            enable = f":enable='between(t,{window[1]:.3f},{window[2]:.3f})'"
        graph += [f"[{inputs}:v]{','.join(fades)}[o{inputs}]", f"[v{n}][o{inputs}]overlay=0:{oy}{enable}[v{n + 1}]"]
        n, inputs = n + 1, inputs + 1
    graph.append(f"[v{n}]{','.join([*dips(shot, lay), 'format=yuv420p'])}[out]")
    script = out.with_suffix(".graph.txt")
    script.write_text(";\n".join(graph))
    run([*cmd, "-/filter_complex", script, "-map", "[out]", "-t", f"{total:.3f}", *encode(fps), out])


def mmss(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def contiguous(u: dict[str, Any] | None, v: dict[str, Any] | None) -> bool:
    """Does shot v carry straight on from shot u (same take, no jump)?"""
    return bool(u and v and u["kind"] == v["kind"] == "take" and u["take"] is v["take"] and abs(u["b"] - v["a"]) < 0.5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shots", default="docs/video_shots.json", help="the shot list")
    parser.add_argument("--output", help="where the video goes (default: \"output\" in the shot list)")
    parser.add_argument("--frames", action="store_true", help="save a still from the middle of every shot for checking")
    parser.add_argument("--plan", action="store_true", help="print the cut plan and stop")
    parser.add_argument("--insert", action="append", default=[], metavar="NAME=FILE",
                        help="put a screen recording into the insert slot NAME (e.g. langfuse=out/langfuse.mp4)")
    parser.add_argument("--from-log", action="store_true",
                        help="build the from_log slides straight from the log even where the shot list keeps hand-written ones")
    args = parser.parse_args()
    if not FFMPEG or not FFPROBE:
        raise SystemExit("ffmpeg and ffprobe are needed")

    spec = json.loads((ROOT / args.shots).read_text())
    w, h, fps = (spec.get("video", {}).get(k, v) for k, v in (("width", 1920), ("height", 1080), ("fps", 30)))
    lay = LAYOUT | spec.get("layout", {})
    lay["regions"] = LAYOUT["regions"] | spec.get("layout", {}).get("regions", {})
    folder = ROOT / spec.get("takes", "out/demo")
    final = Path(args.output).resolve() if args.output else ROOT / spec.get("output", "out/demo/final.mp4")
    build = final.parent / "video_build"

    spec["_inserts"] = {}
    for item in args.insert:
        name, _, path = item.partition("=")
        clip = Path(path).expanduser().resolve()
        if not clip.exists():
            raise SystemExit(f"--insert {item}: no such file")
        spec["_inserts"][name] = clip
    expanded = []
    for cfg in spec["shots"]:  # a "from_log" shot becomes one slide per entry of the log, or its fallback
        if "from_log" in cfg:
            log = ROOT / cfg["from_log"]
            auto = args.from_log or cfg.get("auto", True)
            made = extras.log_slides(log, cfg.get("kicker", ""), int(cfg.get("max", 4)), ROOT) if auto and log.exists() else []
            print(f"{cfg['from_log']}: {len(made)} entries used" if made else f"{cfg['from_log']}: the slides written by hand are used")
            expanded += made or cfg.get("fallback", [])
        elif "insert_or" in cfg:  # a clip recorded elsewhere when one is given, else the shots we recorded ourselves
            if cfg["insert_or"] in spec["_inserts"]:
                expanded.append({"id": cfg.get("id", cfg["insert_or"]), "insert": cfg["insert_or"],
                                 "max_seconds": cfg.get("max_seconds", 30)})
                print(f"--insert {cfg['insert_or']}: the given clip replaces {len(cfg.get('shots', []))} shots")
            else:
                expanded += cfg.get("shots", [])
        else:
            expanded.append(cfg)
    spec["shots"] = expanded
    names = {s["take"] for s in spec["shots"] if "take" in s}
    takes = {name: Take(name, folder, spec.get("sync", {}), float(spec.get("timeline_offset", 0.0))) for name in sorted(names)}
    for take in takes.values():
        how = "measured at the first click" if take.synced else "from timeline_offset" if take.events else "no timeline, cut by seconds"
        print(f"{take.name}: {take.seconds:.2f} s, judge {take.judge or 'unknown'}, events {take.offset:+.2f} s ({how}), "
              f"{len(take.beliefs)} belief events")
    shots = [plan_shot(i, cfg, takes, spec) for i, cfg in enumerate(spec["shots"])]

    # where everything goes, how shots join, and the camera (which carries over within a take)
    rect, previous = None, None
    for i, s in enumerate(shots):
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        d = float(lay["transition"])
        s["fade_in"] = float(s["cfg"].get("fade_in", 0.0 if contiguous(previous, s) else d))
        s["fade_out"] = float(s["cfg"].get("fade_out", 0.0 if contiguous(s, nxt) else d))
        if s["kind"] == "take":
            s["box"], s["panel_box"] = place(lay, w, h, s["take"], s["with_panel"])
            start = rect if contiguous(previous, s) and rect else camera.full(s["take"].width, s["take"].height)
            rect = plan_camera(s, start, lay)
            last = previous["sections"][-1] if previous and previous.get("sections") else None
            first = s["sections"][0] if s["sections"] else None
            s["section_fades"] = not (contiguous(previous, s) and last and first
                                      and (last["name"], last["words"]) == (first["name"], first["words"]))
        previous = s

    print(f"{'#':>2} {'shot':<10} {'take':<15} {'from':>6} {'to':>6} {'speed':>6} {'shown':>6}  notes")
    for s in shots:
        cut = (f"{s['take'].name:<15} {s['a']:6.2f} {s['b']:6.2f} {s['speed']:5.2f}x" if s["kind"] == "take"
               else f"{'(' + s['kind'] + ')':<15} {'':6} {'':6} {'':6}")
        print(f"{s['index']:>2} {s['id']:<10} {cut} {s['seconds']:6.2f}  {'; '.join(s['notes'])}")
    print(f"planned length {mmss(sum(s['seconds'] for s in shots))}")
    if args.plan:
        return 0

    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True, exist_ok=True)
    draw_pictures(shots, lay, w, h, fps, build)
    for s in shots:
        s["file"] = build / f"{s['index']:02d}_{s['id']}.mp4"
        if s["kind"] == "card":
            build_card(s, lay, fps, s["file"])
        elif s["kind"] == "slide":
            build_slide(s, lay, fps, s["file"])
        elif s["kind"] == "clip":
            build_clip(s, lay, fps, s["file"])
        else:
            build_take(s, lay, w, h, fps, s["file"])
        s["built"] = float(probe(s["file"]))
        extra = f", belief panel changes {s['panel_changes']}" if s.get("panel_changes") is not None else ""
        print(f"built {s['file'].name}: {s['built']:.2f} s{extra}", flush=True)

    listing = build / "concat.txt"
    listing.write_text("".join(f"file '{s['file']}'\n" for s in shots))
    final.parent.mkdir(parents=True, exist_ok=True)
    run([FFMPEG, "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
         "-c", "copy", "-movflags", "+faststart", final])

    length = float(probe(final))
    print("\nPer shot:")
    for s in shots:
        print(f"  {s['index']:>2} {s['id']:<10} {s['built']:6.2f} s")
    print(f"Final: {final}  {mmss(length)} ({length:.2f} s)  {probe(final, 'stream=codec_name,width,height,pix_fmt,r_frame_rate')}")
    low, high = spec.get("target_seconds", [80, 120])
    if not low <= length <= high:
        print(f"NOTE: the length is outside the target of {mmss(low)} to {mmss(high)}")

    if args.frames:
        frames = final.parent / "frames"
        shutil.rmtree(frames, ignore_errors=True)
        frames.mkdir(parents=True)
        begin = 0.0
        for s in shots:
            spots = [("mid", s["built"] / 2)]
            if len(s["captions"]) > 1:  # also the middle of every caption
                spots += [(f"caption{i + 1}", (c["start"] + c["end"]) / 2) for i, c in enumerate(s["captions"])]
            for name, t in spots:
                run([FFMPEG, "-nostdin", "-y", "-loglevel", "error", "-ss", f"{begin + t:.3f}", "-i", final,
                     "-frames:v", "1", frames / f"{s['index']:02d}_{s['id']}_{name}.png"])
            begin += s["built"]
        print(f"Frames: {frames}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
