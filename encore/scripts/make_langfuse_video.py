"""The one-minute Langfuse video, built from real screenshots of our Langfuse project.

Each shot is a screenshot (out/langfuse_shots, 1512x785 as captured) with a slow camera, yellow
boxes on the parts that matter and a caption band, or a plain slide. Frames are drawn with Pillow
and piped to ffmpeg, so the only inputs are the screenshots and this file.

    python3 scripts/make_langfuse_video.py                       # out/langfuse_video/final.mp4
    python3 scripts/make_langfuse_video.py --with-calibration    # adds the calibration slide at the end
    python3 scripts/make_langfuse_video.py --clip                # out/langfuse_video/insert_5min.mp4,
                                                                 # the 9 s insert for the 5-minute video

Runs with the system python3 (Pillow and numpy), like scripts/experiments.py.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "out/langfuse_shots"
OUT = ROOT / "out/langfuse_video"
W, H, FPS = 1920, 1080, 30
FONT = "/usr/share/fonts/truetype/lato/Lato-{}.ttf"
YELLOW = (255, 233, 77)
DARK = (17, 17, 17)
PAPER = (245, 243, 239)
INK = (28, 28, 30)
BLUE = (60, 72, 200)
FADE = 0.35


def font(weight: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT.format(weight), px)


FULL = (0, 0, 1512, 785)

# Coordinates are in screenshot pixels (1512x785). camera: (t, rect) keyframes; boxes: (t, rect, label);
# captions: (t, kicker, text). A slide has "slide" instead of "image".
STORY = [
    {"slide": {"kicker": "Encore × Langfuse",
               "title": "Our companion has to decide when to step in.",
               "lines": [(0.8, "So its confidence has to be honest, and we have to see when it is not."),
                         (2.4, "Langfuse is where we watched it, found the failures and measured every fix.")]},
     "seconds": 6.0},
    {"image": "01_home.jpg", "seconds": 7.0,
     "camera": [(0, FULL), (1.2, FULL), (4.0, (700, 150, 1512, 571))],
     "boxes": [(0.6, (204, 183, 1487, 384), None, 3.6), (4.2, (851, 490, 1487, 715), None)],
     "captions": [(0, "1 · Trace", "Every judged click on the desk is a trace: 10,950 traces and 46,000 observations today."),
                  (4.0, "1 · Trace", "eval.moment is one judged moment. experiment-item-run is one dataset experiment item.")]},
    {"image": "02_trace_v1_failure.jpg", "seconds": 14.0,
     "camera": [(0, FULL), (0.8, (190, 140, 1512, 825 - 140)), (5.0, (190, 40, 1290, 611)), (10.0, (190, 40, 1290, 611)),
                (11.5, (150, 140, 1062, 613))],
     "boxes": [(1.2, (588, 360, 1480, 785), None, 4.6),
               (5.6, (463, 86, 576, 108), "p(clear) 0.03", 10.6), (6.6, (1003, 86, 1124, 108), "p(right process) 1.00", 10.6),
               (7.6, (897, 86, 998, 108), None, 10.6), (11.8, (200, 250, 560, 335), "2 model calls", None, "right")],
     "captions": [(0, "1 · Trace", "A trace holds what the model saw: the last minute of clicks, the open email and the file's columns."),
                  (5.0, "2 · Score", "Scores on every trace. Here the process is right at 1.00, but the gate says “not clear” at 0.03."),
                  (10.0, "2 · Score", "Two judge.ask generations, 1.3 s and 2.0 s, each with model, tokens and log-probabilities.")]},
    {"slide": {"kicker": "3 · Look at the data first",
               "title": "Filtered to correct = false: 32 of 192 moments wrong.",
               "lines": [(0.6, "31 of them looked like that trace: right process, gate saying no."),
                         (2.0, "Our improvement agent pulls the wrong moments through the Langfuse API"),
                         (2.0, "and sorts them by cause (scripts/langfuse_findings.py)."),
                         (4.0, "The gate was answering “has the clerk started?”, not “is it clear which process?”")]},
     "seconds": 7.5},
    {"image": "03_prompt_versions.jpg", "seconds": 9.0,
     "camera": [(0, FULL), (0.8, (193, 100, 1193, 619))],
     "boxes": [(1.2, (222, 255, 512, 322), None), (1.8, (537, 126, 1105, 180), "production", 5.2),
               (5.6, (222, 175, 512, 240), "v6: no gain, not used", None, "right")],
     "captions": [(0, "4 · Experiment", "The fix is a prompt version: v5, written from those traces, labelled production."),
                  (5.4, "4 · Experiment", "The matcher fetches the production label at run time. v6 was tried and left unlabelled.")]},
    {"image": "04_dataset_items.jpg", "seconds": 6.0,
     "camera": [(0, FULL), (1.0, (193, 40, 1500, 718))],
     "boxes": [(1.2, (925, 245, 1163, 340), "expected output")],
     "captions": [(0, "5 · Datasets", "Every moment became a dataset item with its expected process: desk-moments, 429 items.")]},
    {"image": "05_experiments_compare.jpg", "seconds": 12.0,
     "camera": [(0, FULL), (0.8, (300, 150, 1512, 779)), (6.5, (300, 150, 1512, 779)), (7.5, (330, 300, 1400, 856 - 300))],
     "boxes": [(1.0, (425, 215, 1480, 352), None, 6.8), (7.8, (430, 448, 1200, 500), "rejected", None, "right")],
     "captions": [(0, "6 · Evaluate", "Each change is an experiment run on the same dataset, side by side: 12 runs tonight."),
                  (7.5, "6 · Evaluate", "Two changes that looked good were rejected: gate v6, and a lower gate the sealed cases caught.")]},
    {"slide": {"kicker": "What it changed",
               "title": "Langfuse found the failures. A sealed set judged the fixes.",
               "rows": [(0.4, "Wrong moments, gate wording v1 to v5", "32  →  5"),
                        (1.6, "24 fresh cases: handovers right / wrong / missed", "15 / 1 / 2  →  18 / 0 / 0"),
                        (2.8, "20 sealed cases, never traced: right / wrong of 13", "8 / 7  →  10 / 5")]},
     "seconds": 9.0},
]

CALIBRATION = {"slide": {"kicker": "Is the confidence honest?",
                         "title": "PLACEHOLDER: calibration on the 110 new scenarios",
                         "lines": [(0.5, "Fill in from docs/calibration.md before building with --with-calibration.")]},
               "seconds": 7.0}

# The 9 s insert for the 5-minute video: the failing trace, then the experiment runs. No caption band,
# the 5-minute video frames it with its own title and caption.
CLIP = [
    {"image": "02_trace_v1_failure.jpg", "seconds": 4.6,
     "camera": [(0, FULL), (0.6, (190, 40, 1290, 611))],
     "boxes": [(1.0, (463, 86, 576, 108), "0.03"), (1.6, (1003, 86, 1124, 108), "1.00"), (2.2, (897, 86, 998, 108), None)]},
    {"image": "05_experiments_compare.jpg", "seconds": 4.4,
     "camera": [(0, FULL), (0.6, (300, 150, 1512, 779))],
     "boxes": [(0.8, (425, 215, 1480, 352), None)]},
]


def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def camera_at(keys: list, t: float) -> tuple[float, ...]:
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, r0), (t1, r1) in zip(keys, keys[1:]):
        if t < t1:
            k = ease((t - t0) / max(t1 - t0, 1e-6))
            return tuple(a + (b - a) * k for a, b in zip(r0, r1))
    return keys[-1][1]


def fit(rect: tuple[float, ...], aspect: float) -> tuple[float, ...]:
    """Grow the rect to the view's aspect, centred, kept inside the screenshot where possible."""
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    if w / h > aspect:
        h = w / aspect
    else:
        w = h * aspect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    x0, y0 = cx - w / 2, cy - h / 2
    x0 = min(max(x0, 0), max(1512 - w, 0)) if w <= 1512 else (1512 - w) / 2
    y0 = min(max(y0, 0), max(785 - h, 0)) if h <= 785 else (785 - h) / 2
    return x0, y0, x0 + w, y0 + h


def wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


def image_frame(shot: dict, t: float, view: tuple[int, int, int, int], band: bool) -> Image.Image:
    src = shot["_img"]
    vx, vy, vw, vh = view
    rect = fit(camera_at(shot["camera"], t), vw / vh)
    x0, y0, x1, y1 = rect
    canvas = Image.new("RGB", (W, H), DARK)
    crop = src.crop((int(x0), int(y0), int(x1), int(y1))).resize((vw, vh), Image.BILINEAR)
    canvas.paste(crop, (vx, vy))
    sx, sy = vw / (x1 - x0), vh / (y1 - y0)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for item in shot.get("boxes", []):
        at, box, label = item[:3]
        until = item[3] if len(item) > 3 and item[3] else 1e9
        side = item[4] if len(item) > 4 else "below"
        if t < at or t > until:
            continue
        a = ease((t - at) / 0.35) * ease((until - t) / 0.3)
        bx0, by0 = vx + (box[0] - x0) * sx - 6, vy + (box[1] - y0) * sy - 6
        bx1, by1 = vx + (box[2] - x0) * sx + 6, vy + (box[3] - y0) * sy + 6
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=10, outline=YELLOW + (int(255 * a),), width=5)
        if label:
            f = font("Bold", 30)
            tw = d.textlength(label, font=f)
            if side == "right":
                lx, ly = bx1 + 14, (by0 + by1) / 2 - 22
            else:
                ly = by1 + 10 if by1 + 56 < vy + vh else by0 - 52
                lx = min(max(bx0, vx + 10), vx + vw - tw - 30)
            d.rounded_rectangle((lx, ly, lx + tw + 24, ly + 44), radius=8, fill=YELLOW + (int(240 * a),))
            d.text((lx + 12, ly + 5), label, font=f, fill=(20, 20, 20, int(255 * a)))
    clipped = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    clipped.paste(over.crop((vx, vy, vx + vw, vy + vh)), (vx, vy))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), clipped).convert("RGB")
    if band:
        d = ImageDraw.Draw(canvas)
        caps = [c for c in shot.get("captions", []) if c[0] <= t] or shot.get("captions", [])[:1]
        if caps:
            at, kicker, text = caps[-1]
            a = ease((t - at) / 0.3) if at > 0 else 1.0
            col = tuple(int(DARK[i] + (c - DARK[i]) * a) for i, c in enumerate((240, 240, 240)))
            kcol = tuple(int(DARK[i] + (c - DARK[i]) * a) for i, c in enumerate(YELLOW))
            d.text((64, vy + vh + 18), kicker.upper(), font=font("Bold", 24), fill=kcol)
            for i, line in enumerate(wrap(d, text, font("Medium", 38), W - 128)[:2]):
                d.text((64, vy + vh + 52 + i * 46), line, font=font("Medium", 38), fill=col)
    return canvas


def slide_frame(shot: dict, t: float) -> Image.Image:
    s = shot["slide"]
    canvas = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(canvas)
    y = 300 if "rows" not in s else 230
    d.text((140, y), s["kicker"].upper(), font=font("Bold", 30), fill=BLUE)
    y += 56
    for line in wrap(d, s["title"], font("Bold", 64), W - 280):
        d.text((140, y), line, font=font("Bold", 64), fill=INK)
        y += 78
    y += 30
    for at, text in s.get("lines", []):
        a = ease((t - at) / 0.4)
        if a <= 0:
            y += 60
            continue
        col = tuple(int(PAPER[i] + (INK[i] - PAPER[i]) * a) for i in range(3))
        d.text((140, y), text, font=font("Medium", 40), fill=col)
        y += 60
    for at, label, value in s.get("rows", []):
        a = ease((t - at) / 0.4)
        if a > 0:
            col = tuple(int(PAPER[i] + (INK[i] - PAPER[i]) * a) for i in range(3))
            vcol = tuple(int(PAPER[i] + (BLUE[i] - PAPER[i]) * a) for i in range(3))
            d.text((140, y + 14), label, font=font("Medium", 40), fill=col)
            d.text((1150, y), value, font=font("Bold", 60), fill=vcol)
            d.line((140, y + 96, W - 140, y + 96), fill=(215, 212, 205), width=2)
        y += 130
    return canvas


def render(story: list[dict], out: Path, band: bool) -> float:
    view = (64, 24, 1792, 930) if band else (0, int((H - W * 785 / 1512) / 2), W, int(W * 785 / 1512))
    for shot in story:
        if "image" in shot:
            shot["_img"] = Image.open(SHOTS / shot["image"]).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "18", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    total = 0.0
    for n, shot in enumerate(story):
        frames = int(round(shot["seconds"] * FPS))
        for i in range(frames):
            t = i / FPS
            img = slide_frame(shot, t) if "slide" in shot else image_frame(shot, t, view, band)
            fade = 1.0
            if n > 0:
                fade = min(fade, ease(t / FADE))
            if n < len(story) - 1:
                fade = min(fade, ease((shot["seconds"] - t) / FADE))
            if fade < 1.0:
                img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, fade)
            ff.stdin.write(img.tobytes())
        total += frames / FPS
    ff.stdin.close()
    ff.wait()
    return total


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--with-calibration", action="store_true", help="add the calibration slide at the end")
    p.add_argument("--clip", action="store_true", help="build the 9 s insert for the 5-minute video instead")
    p.add_argument("--still", type=float, default=None, help="write one PNG per shot at this second instead")
    a = p.parse_args()
    if a.clip:
        story, out, band = CLIP, OUT / "insert_5min.mp4", False
    else:
        story = STORY + ([CALIBRATION] if a.with_calibration else [])
        out, band = OUT / "final.mp4", True
    if a.still is not None:
        view = (64, 24, 1792, 930) if band else (0, int((H - W * 785 / 1512) / 2), W, int(W * 785 / 1512))
        (OUT / "stills").mkdir(parents=True, exist_ok=True)
        for n, shot in enumerate(story):
            if "image" in shot:
                shot["_img"] = Image.open(SHOTS / shot["image"]).convert("RGB")
            t = min(a.still, shot["seconds"] - 0.05)
            img = slide_frame(shot, t) if "slide" in shot else image_frame(shot, t, view, band)
            img.save(OUT / "stills" / f"{n:02d}{'_clip' if a.clip else ''}.png")
        return
    print(f"{out}  {render(story, out, band):.1f} s")


if __name__ == "__main__":
    main()
