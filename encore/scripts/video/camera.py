"""A slow virtual camera over a take, turned into an ffmpeg `perspective` filter.

The camera is the part of the take that fills the take's box on screen: a rectangle (left, top,
width) in take pixels with the take's aspect ratio. It starts where the previous shot of the same
take left it, eases toward a region (the plan card) or follows the agent's cursor, smoothed so it
never shakes. Moves are cubic (Hermite) segments in the frame number, so the zoom is sub-pixel
smooth: `perspective` samples the take at fractional positions with cubic interpolation.
"""

from __future__ import annotations

import math
from typing import Any

Rect = tuple[float, float, float]  # left, top, width; the height follows from the take's aspect ratio
ZERO: Rect = (0.0, 0.0, 0.0)


def full(tw: int, th: int) -> Rect:
    return (0.0, 0.0, float(tw))


def centred(cx: float, cy: float, scale: float, tw: int, th: int) -> Rect:
    """The rectangle `scale` times closer, centred on (cx, cy) as far as the take's edges allow."""
    scale = max(scale, 1.0)
    w, h = tw / scale, th / scale
    return (min(max(cx - w / 2, 0.0), tw - w), min(max(cy - h / 2, 0.0), th - h), w)


def region(box: list[float], scale: float, align: str, tw: int, th: int) -> Rect:
    """Frame a region of the take: its centre, or its top or bottom edge when it is taller than the view."""
    x, y, w, h = box
    view_h = th / max(scale, 1.0)
    cy = {"top": y + view_h / 2 - 10, "bottom": y + h - view_h / 2 + 10}.get(align, y + h / 2)
    return centred(x + w / 2, cy, scale, tw, th)


def follow(points: list[tuple[float, float, float]], t0: float, t1: float, scale: float, smooth: float,
           tw: int, th: int, step: float = 0.6, lean: tuple[float, float] | None = None) -> list[tuple[float, Rect]]:
    """Rectangles from t0 to t1 that follow the cursor targets (shot time, x, y), Gaussian-smoothed.

    `lean` = (x, weight) pulls the followed point sideways toward x, so that something at a fixed
    place (the card ticking off the steps) stays in view while the camera drifts with the cursor.
    """
    lean_x, lean_w = lean if lean else (0.0, 0.0)
    if not points or t1 - t0 < step:
        return []

    def target(s: float) -> tuple[float, float]:
        here = points[0][1:]
        for t, x, y in points:
            if t > s:
                break
            here = (x, y)
        return here

    out = []
    n = max(round((t1 - t0) / step), 1)
    for k in range(n + 1):
        s = t0 + (t1 - t0) * k / n
        total = xs = ys = 0.0
        for j in range(-30, 31):  # +-3 sigma
            weight = math.exp(-0.5 * (j / 10) ** 2)
            x, y = target(s + j * smooth / 10)
            total, xs, ys = total + weight, xs + weight * x, ys + weight * y
        cx = (1 - lean_w) * xs / total + lean_w * lean_x
        out.append((s, centred(cx, ys / total, scale, tw, th)))
    return out


def knots(start: Rect, moves: list[dict[str, Any]], total: float) -> tuple[list[tuple[float, Rect, Rect]], Rect]:
    """(time, rectangle, slope) knots for the whole shot, and the rectangle it ends on.

    A move is {"t", "ease", "rect"} (ease toward a rectangle) or {"t", "ease", "path"} (a followed
    path of (time, rectangle) samples, entered over `ease` seconds).
    """
    out: list[tuple[float, Rect, Rect]] = [(0.0, start, ZERO)]
    here = start
    for move in sorted(moves, key=lambda m: m["t"]):
        t = min(max(move["t"], out[-1][0]), total)
        if "path" in move:
            samples = [(s, r) for s, r in move["path"] if t + move["ease"] <= s <= total]
            if not samples:
                continue
            out.append((t, here, ZERO))
            for i, (s, r) in enumerate(samples):
                if 0 < i < len(samples) - 1:
                    (sa, ra), (sb, rb) = samples[i - 1], samples[i + 1]
                    slope = tuple((b - a) / (sb - sa) for a, b in zip(ra, rb))
                else:
                    slope = ZERO
                out.append((s, r, slope))  # type: ignore[arg-type]
            here = samples[-1][1]
        else:
            end = min(t + move["ease"], total)
            if end - t < 0.05:
                continue
            out += [(t, here, ZERO), (end, move["rect"], ZERO)]
            here = move["rect"]
    if out[-1][0] < total:
        out.append((total, here, ZERO))
    clean: list[tuple[float, Rect, Rect]] = []
    for k in out:  # one knot per moment, the later one wins
        if clean and k[0] - clean[-1][0] < 1e-3:
            clean[-1] = k
        else:
            clean.append(k)
    return clean, here


def _num(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) >= 0.0005 else "0"


def _expr(ks: list[tuple[float, Rect, Rect]], c: int, fps: int) -> str:
    """One coordinate as a piecewise cubic in `in`, the frame number of the shot."""
    expr = _num(ks[-1][1][c])
    for (t0, r0, m0), (t1, r1, m1) in reversed(list(zip(ks, ks[1:]))):
        p0, p1, h = r0[c], r1[c], t1 - t0
        v0, v1 = m0[c] * h, m1[c] * h
        if abs(p1 - p0) < 1e-3 and abs(v0) < 1e-3 and abs(v1) < 1e-3:
            seg = _num(p0)
        else:
            b, cc, d = v0, -3 * p0 - 2 * v0 + 3 * p1 - v1, 2 * p0 + v0 - 2 * p1 + v1
            u = f"(in-{_num(t0 * fps)})/{_num(h * fps)}"
            seg = f"{_num(p0)}+{u}*({_num(b)}+{u}*({_num(cc)}+{u}*({_num(d)})))"
        expr = f"if(lt(in,{_num(t1 * fps)}),{seg},{expr})" if expr != seg else seg
    return expr


def is_still(ks: list[tuple[float, Rect, Rect]], tw: int, th: int) -> bool:
    return all(abs(r[0]) < 0.5 and abs(r[1]) < 0.5 and abs(r[2] - tw) < 0.5 for _, r, _ in ks)


def perspective(ks: list[tuple[float, Rect, Rect]], fps: int, tw: int, th: int) -> str | None:
    """The `perspective` filter that plays the camera, or None when it never leaves the whole take."""
    if is_still(ks, tw, th):
        return None
    k = th / tw
    w = _expr(ks, 2, fps)
    left = f"clip({_expr(ks, 0, fps)},0,{tw}-({w}))"
    top = f"clip({_expr(ks, 1, fps)},0,{th}-({w})*{k:.6f})"
    right, bottom = f"{left}+({w})", f"{top}+({w})*{k:.6f}"
    return (f"perspective=x0='{left}':y0='{top}':x1='{right}':y1='{top}':x2='{left}':y2='{bottom}'"
            f":x3='{right}':y3='{bottom}':interpolation=cubic:eval=frame")


def describe(ks: list[tuple[float, Rect, Rect]], tw: int) -> str:
    """Short text for the cut plan: the zoom at each knot where it changes."""
    seen, parts = None, []
    for t, r, _ in ks:
        z = round(tw / r[2], 2)
        if z != seen:
            parts.append(f"{t:.1f}s x{z:g}")
            seen = z
    return "camera " + ", ".join(parts) if len(parts) > 1 or seen != 1 else ""
