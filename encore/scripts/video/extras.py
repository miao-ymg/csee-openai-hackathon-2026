"""Slides, inserted clips and the by-hand counter for scripts/make_video.py.

A slide is a still page drawn by Chromium: a kicker (which part of the video), a title, then lines,
a figure, or a placeholder box, and a caption at the bottom. Lines with "at" appear one after the
other. An insert is a slot for a screen recording that is made elsewhere (e.g. the Langfuse UI in a
logged-in browser): with --insert name=file the clip is placed in the slot, without it the slot is
a placeholder slide that says what goes there. The counter is the side panel of a take recorded by
scripts/record_manual.py: clicks, keystrokes, rows typed and the clerk's time, from "count" events.
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path
from typing import Any, Callable

e = html.escape


def _page(body: str, lay: dict[str, Any], w: int, h: int, font: str, background: str) -> str:
    return f"""<!doctype html><html style="background:{background}"><head><meta charset="utf-8"></head>
      <body style="margin:0;background:{background};font-family:{e(font)};color:{lay['ink']}">
      <div id="box" style="width:{w}px;height:{h}px;position:relative;overflow:hidden">{body}</div></body></html>"""


def slide_states(slide: dict[str, Any]) -> list[float]:
    """The times (seconds into the slide) at which a new line appears; always starts with 0."""
    ats = {0.0}
    for line in slide.get("lines", []):
        if isinstance(line, dict) and "at" in line:
            ats.add(float(line["at"]))
    return sorted(ats)


def slide_html(slide: dict[str, Any], lay: dict[str, Any], w: int, h: int, font: str, root: Path,
               shown_at: float = 1e9, caption: str | None = None) -> str:
    """One state of a slide: every line whose "at" is not later than shown_at."""
    m = 110
    kicker = slide.get("kicker", "")
    parts = [f'<div style="font:700 24px/1 {e(font)};letter-spacing:3px;text-transform:uppercase;color:{lay["accent"]}">{e(kicker)}</div>'
             if kicker else ""]
    size = int(slide.get("title_px", 64))
    parts.append(f'<div style="margin-top:22px;font-size:{size}px;font-weight:800;letter-spacing:-1px;line-height:1.12;'
                 f'max-width:{w - 2 * m}px;text-wrap:balance">{e(slide.get("title", ""))}</div>')
    lines = slide.get("lines", [])
    if lines:
        items = []
        for line in lines:
            line = {"text": line} if isinstance(line, str) else line
            visible = float(line.get("at", 0)) <= shown_at + 1e-6
            sub = (f'<div style="font-size:30px;color:{lay["muted"]};margin-top:8px;line-height:1.3">{e(line["sub"])}</div>'
                   if line.get("sub") else "")
            mark = line.get("mark", "")
            num = (f'<div style="flex:0 0 86px;font-weight:900;font-size:44px;color:{lay["accent"]};line-height:1.15">{e(mark)}</div>'
                   if mark else "")
            text = (f'<div style="font-size:{int(slide.get("line_px", 42))}px;line-height:1.25;text-wrap:pretty;'
                    f'font-weight:{line.get("weight", 400)}">{e(line["text"])}</div>')
            items.append(f'<div style="display:flex;gap:18px;margin-top:{int(slide.get("line_gap", 30))}px;'
                         f'opacity:{1 if visible else 0}">{num}<div style="flex:1">{text}{sub}</div></div>')
        parts.append(f'<div style="margin-top:26px;max-width:{w - 2 * m}px">{"".join(items)}</div>')
    if slide.get("image") and slide.get("image_parts"):
        # pieces of one figure, stacked (e.g. two rows of a tall grid and its legend), cut with CSS
        path = (root / slide["image"]).resolve()
        raw = path.read_bytes()
        iw = int.from_bytes(raw[16:20], "big")  # PNG header: width
        data = "data:image/png;base64," + base64.b64encode(raw).decode()
        pieces = slide["image_parts"]
        k = min((w - 2 * m - 28) / max(p[2] for p in pieces), int(slide.get("image_height", 640)) / sum(p[3] for p in pieces))
        divs = "".join(f'<div style="width:{p[2] * k:.0f}px;height:{p[3] * k:.0f}px;background:url({data}) no-repeat;'
                       f'background-size:{iw * k:.1f}px auto;background-position:{-p[0] * k:.1f}px {-p[1] * k:.1f}px;margin:0 auto"></div>'
                       for p in pieces)
        parts.append(f'<div style="margin-top:30px;display:flex;justify-content:center"><div style="background:#fff;'
                     f'border:1px solid {lay["line"]};border-radius:10px;padding:14px">{divs}</div></div>')
    elif slide.get("image"):
        path = (root / slide["image"]).resolve()
        ih = int(slide.get("image_height", 640))
        data = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()  # the page is about:blank
        parts.append(f'<div style="margin-top:30px;display:flex;justify-content:center">'
                     f'<img src="{data}" style="max-width:{w - 2 * m}px;max-height:{ih}px;object-fit:contain;'
                     f'background:#fff;border:1px solid {lay["line"]};border-radius:10px;padding:14px"></div>')
    if slide.get("placeholder"):
        ph = slide["placeholder"]
        parts.append(f'<div style="margin-top:34px;height:{int(ph.get("height", 560))}px;border:4px dashed {lay["faint"]};border-radius:18px;'
                     f'display:flex;flex-direction:column;align-items:center;justify-content:center;background:#fff;text-align:center">'
                     f'<div style="font-size:46px;font-weight:700">{e(ph.get("text", "Screen recording goes here"))}</div>'
                     f'<div style="font-size:26px;color:{lay["muted"]};margin-top:22px;font-family:monospace">{e(ph.get("small", ""))}</div></div>')
    cap = caption if caption is not None else slide.get("caption")
    foot = ""
    if cap:
        foot = (f'<div style="position:absolute;left:0;right:0;bottom:0;height:{lay["caption_height"]}px;display:flex;'
                f'align-items:center;justify-content:center"><div style="max-width:{lay["caption_width"]}px;'
                f'font:400 {lay["caption_px"]}px/1.3 {e(font)};text-align:center;text-wrap:balance">{e(cap)}</div></div>')
    source = (f'<div style="position:absolute;right:{m}px;top:62px;font-size:20px;color:{lay["grey"]}">{e(slide["source"])}</div>'
              if slide.get("source") else "")
    bottom = lay["caption_height"] if cap else 70
    body = (f'<div style="position:absolute;left:{m}px;right:{m}px;top:60px;bottom:{bottom}px;display:flex;flex-direction:column;'
            f'justify-content:center"><div>{"".join(parts)}</div></div>{source}{foot}')
    return _page(body, lay, w, h, font, lay["background"])


def clip_frame_html(title: str, caption: str, lay: dict[str, Any], w: int, h: int, font: str,
                    box: tuple[int, int, int, int]) -> str:
    """The frame around an inserted clip: a title above it, a caption below, a white box under it."""
    x, y, bw, bh = box
    body = (f'<div style="position:absolute;left:{lay["margin"]}px;top:0;height:{lay["top_band"]}px;display:flex;align-items:center;'
            f'font:700 22px/1 {e(font)};letter-spacing:2.6px;text-transform:uppercase;color:{lay["accent"]}">{e(title)}</div>'
            f'<div style="position:absolute;left:{x - 1}px;top:{y - 1}px;width:{bw}px;height:{bh}px;border:1px solid {lay["line"]};background:#fff"></div>'
            f'<div style="position:absolute;left:0;right:0;bottom:0;height:{lay["caption_height"]}px;display:flex;align-items:center;'
            f'justify-content:center"><div style="max-width:{lay["caption_width"]}px;font:400 {lay["caption_px"]}px/1.3 {e(font)};'
            f'text-align:center;text-wrap:balance">{e(caption)}</div></div>')
    return _page(body, lay, w, h, font, lay["background"])


# ---------------------------------------------------------------------- the by-hand counter


def counter_states(events: list[dict[str, Any]], clock: Callable[[float], float], begin: float, end: float,
                   total_seconds: float) -> tuple[dict[str, Any], list[tuple[float, dict[str, Any]]]]:
    """The counter at the start of the shot and at every change, in seconds of the shot."""
    start = next((ev["t"] for ev in events if ev["text"].startswith("clerk clicks")), 0.0)
    rows_total = 0
    for ev in events:
        found = re.match(r"row \d+ of (\d+) typed", ev["text"])
        if found:
            rows_total = int(found.group(1))
    state = {"clicks": 0, "keys": 0, "rows": 0, "of": rows_total, "seconds": 0.0, "saved": False}
    first, out = dict(state), []
    for ev in events:
        if ev["t"] > end + 0.01:
            break
        changed = False
        if ev["text"] == "count":
            state |= {"clicks": ev["clicks"], "keys": ev["keys"]}
            changed = True
        elif ev["text"].startswith("row "):
            found = re.match(r"row (\d+) of", ev["text"])
            if found:
                state["rows"], changed = int(found.group(1)), True
        elif ev["text"].startswith("page says: Save"):
            state["saved"], changed = True, True
        if changed:
            state["seconds"] = max(ev["t"] - start, 0.0)
            at = clock(ev["t"]) if ev["t"] > begin else 0.0
            if at <= 0:
                first = dict(state)
            else:
                out.append((at, dict(state)))
    return first, out


def counter_html(state: dict[str, Any], lay: dict[str, Any], pw: int, ph: int, font: str) -> str:
    s = int(round(state["seconds"]))
    clock = f"{s // 60}:{s % 60:02d}"

    def stat(n: str, label: str, big: bool = False) -> str:
        return (f'<div style="margin-top:{28 if big else 22}px"><div style="font-weight:900;font-size:{96 if big else 64}px;line-height:1;'
                f'color:{lay["accent"] if big else lay["ink"]};font-variant-numeric:tabular-nums">{e(n)}</div>'
                f'<div style="font-size:21px;color:{lay["muted"]};margin-top:6px">{e(label)}</div></div>')

    done = (f'<div style="margin-top:auto;border-top:1px solid {lay["line"]};padding-top:16px;font-size:22px;font-weight:700">'
            f'{"Saved. One statement done." if state["saved"] else "&nbsp;"}</div>')
    body = (f'<div id="panel" style="box-sizing:border-box;width:{pw}px;height:{ph}px;padding:30px 34px 24px;background:#fff;'
            f'border:1px solid {lay["line"]};border-radius:14px;display:flex;flex-direction:column">'
            f'<div style="font-weight:700;font-size:17px;letter-spacing:2.6px;text-transform:uppercase;color:{lay["accent"]}">By hand, no companion</div>'
            f'<div style="font-size:18px;color:{lay["muted"]};margin-top:10px;line-height:1.3">Counted from this take: every click and every key the clerk pressed.</div>'
            + stat(clock, "minutes of clerk time", True)
            + stat(str(state["clicks"]), "clicks")
            + stat(str(state["keys"]), "keystrokes")
            + stat(f'{state["rows"]} of {state["of"]}' if state["of"] else str(state["rows"]), "policy lines typed from the PDF")
            + done
            + f'<div style="margin-top:12px;font-size:14px;color:{lay["grey"]};line-height:1.3">A steady typist who never stops to look anything up.</div></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0;background:transparent;
      font-family:{e(font)};color:{lay['ink']}">{body}</body></html>"""


# ---------------------------------------------------------------------- slides from the improvement log

BOLD = re.compile(r"^\s*(?:[-*]\s*)?\*\*(.+?)\*\*\s*(.*)$")


def field_of(label: str) -> str | None:
    """Which part of an entry a bold label in the log starts: problem, idea, method or result."""
    label = label.lower().strip(" .:")
    if "before" in label and "after" in label or label in ("result", "measured", "measured change"):
        return "result"
    if "idea" in label:
        return "idea"
    if "problem" in label or "langfuse showed" in label or "failure" in label:
        return "problem"
    if label in ("steps", "method", "fix", "what we changed"):
        return "method"
    return "other"  # cost, change, what it does not fix: kept out of the slide


def _sentences(text: str, limit: int) -> str:
    """The first sentences of text that fit in limit characters (at least the first, cut if it must be)."""
    text = re.sub(r"\s+", " ", re.sub(r"[`*]", "", text)).strip()
    out = ""
    for part in re.split(r"(?<=[.!?])\s+", text):
        if len(out) + len(part) + 1 > limit:
            break
        out = f"{out} {part}".strip()
    return out or (text[: limit - 1].rstrip() + "…" if len(text) > limit else text)


def log_entries(path: Path) -> list[dict[str, str]]:
    """Entries of docs/improvement_log.md: "## Loop N. Title", then bold-labelled paragraphs
    (what Langfuse showed / the problem, how the idea formed, steps, before and after, ...)."""
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    key = None
    for line in path.read_text().splitlines():
        heading = re.match(r"^##\s+(?!#)(.*)", line)
        if heading:
            title = re.sub(r"^(loop|entry|step)?\s*\d+[.:)]?\s*", "", heading.group(1).strip(), flags=re.I)
            current, key = {"title": title}, None
            entries.append(current)
            continue
        if current is None:
            continue
        image = re.search(r"!\[[^\]]*\]\(([^)]+)\)", line)
        if image:
            current.setdefault("image", image.group(1))
            continue
        found = BOLD.match(line)
        if found:
            key = field_of(found.group(1))
            if key and key != "other" and key in current:
                key = "other"  # the first paragraph of each kind is the one shown
            current[key] = (current.get(key, "") + " " + found.group(2)).strip()
        elif key and line.strip():
            current[key] = (current.get(key, "") + " " + line.strip()).strip()
    return [e for e in entries if e.get("problem") and e.get("result")]


def log_slides(path: Path, kicker: str, most: int, root: Path) -> list[dict[str, Any]]:
    out = []
    for i, entry in enumerate(log_entries(path)[:most]):
        lines = [{"text": "Problem: " + _sentences(entry["problem"], 150)}]
        if entry.get("idea"):
            lines.append({"text": "How the idea formed: " + _sentences(entry["idea"], 150), "at": 2.0, "line_px": 34})
        if entry.get("method"):
            lines.append({"text": "Fix: " + _sentences(entry["method"], 150), "at": 4.0})
        slide: dict[str, Any] = {"kicker": f"{kicker} · Fix {i + 1}", "title": _sentences(entry["title"], 110),
                                 "title_px": 52, "line_px": 32, "line_gap": 22, "lines": lines,
                                 "caption": _sentences(entry["result"], 150)}
        image = entry.get("image")
        if image:
            resolved = (path.parent / image).resolve()
            if resolved.exists():
                slide |= {"image": str(resolved.relative_to(root)) if resolved.is_relative_to(root) else str(resolved),
                          "image_height": 380, "lines": lines[:1]}
        out.append({"id": f"log{i + 1}", "slide": slide, "seconds": 11})
    return out
