"""The side panel "What Encore believes", built only from a take's timeline.

record_desk.py writes one "belief" event per judged moment: the probability that a process is
under way and clear, the gate it has to clear, the top three processes, the outcome and its
reason. Between two moments the bars ease from the old values to the new ones. After the hand-over
the panel says how many clicks and fields one approval handed over (from the Tab event) and how the
run ended. Nothing in it is typed by hand: wording is fixed, numbers come from the events.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

TEMPLATE = Path(__file__).with_name("belief_panel.html")

OUTCOMES = {  # outcome -> (word, tone)
    "quiet": ("Quiet", "ink"),
    "offer": ("Plan offered", "accent"),
    "ask": ("Asks one question", "accent"),
}
REASONS = {  # matcher reasons in plain words
    "not_working_yet": "Below the gate: not yet clear that one process has started.",
    "unsure_which_process": "No process is far enough ahead of the others.",
    "attachment_not_open": "This process needs the attachment, which is not open yet.",
    "no_rows_found": "No rows could be read from the attachment.",
    "missing_value": "A value it would type is not on screen.",
    "too_little_left": "Too little left to be worth an interruption.",
    "cannot_read_attachment": "Too many columns are close calls.",
    "close_call_column": "One column is a close call, so it asks.",
    "matched": "One process clearly ahead and every value read from the screen.",
    "single_policy_notice": "One policy and one amount is not a statement, so it asks first.",
}
JUDGES = {
    "rehearsal-script": "scripted answers, no model",
    "stub": "keyword baseline, no model",
    "jev": "Jev (TypeSafe AI)",
    "openai": "OpenAI",
}


def judge_line(judge: str | None) -> str:
    return f"From this take's timeline. Judge: {JUDGES.get(judge or '', judge or 'unknown')}."


def short(text: str, n: int = 44) -> str:
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def compose(belief: dict[str, Any] | None, click: str | None, moment: int, phase: tuple | None,
            judge: str | None) -> dict[str, Any]:
    """The panel as the template draws it."""
    state: dict[str, Any] = {"foot": judge_line(judge), "stat": None, "rows": [], "working": None, "gate": None,
                             "other": None, "lead": False}
    if belief is None and click:
        state |= {"after": f"Judging the click on “{short(click)}”", "word": "Quiet", "tone": "ink",
                  "detail": "Nothing is shown while the first moment is judged."}
    elif belief is None:
        state |= {"after": "No email open yet.", "word": "Quiet", "tone": "ink",
                  "detail": "Nothing to judge until a work item is open."}
    else:
        rows = [{"id": p["id"], "title": p.get("title") or p["id"], "p": float(p["p"])} for p in belief.get("processes", [])]
        other = max(1.0 - sum(r["p"] for r in rows), 0.0) if rows else None
        word, tone = OUTCOMES.get(belief.get("outcome"), (str(belief.get("outcome", "")).capitalize(), "ink"))
        state |= {
            "after": f"Judged moment {moment}, after the click on “{short(click)}”" if click else f"Judged moment {moment}",
            "rows": rows, "other": other, "working": belief.get("working"), "gate": belief.get("gate"),
            "lead": belief.get("outcome") in ("offer", "ask"), "word": word, "tone": tone,
            "detail": REASONS.get(belief.get("reason"), str(belief.get("reason", "")).replace("_", " ")),
        }
        if belief.get("outcome") == "offer" and belief.get("left"):
            state["stat"] = {"n": str(belief["left"]), "l": "clicks and fields in the plan, waiting for one approval"}
    if phase:
        kind = phase[0]
        state["lead"] = True
        if kind == "handed":
            state |= {"word": "Handed over", "tone": "accent", "detail": "The agent works in the page; each step must be confirmed by it.",
                      "stat": {"n": phase[1], "l": "clicks and fields handed over with one approval (Tab)"}}
        elif kind == "done":
            n = phase[2] if len(phase) > 2 else None
            state |= {"word": "Done", "tone": "accent",
                      "detail": f"Every step confirmed by the page, in {phase[1]} s." if phase[1] else "Every step confirmed by the page.",
                      "stat": {"n": n, "l": "clicks and fields handed over with one approval (Tab)"} if n else None}
        elif kind == "stopped":
            left = phase[1]
            state |= {"word": "Stopped", "tone": "ink",
                      "detail": "Esc pressed: the agent stopped where it was." + (
                          f" {left} step{'s' if left != '1' else ''} left for the clerk." if left else ""),
                      "stat": None}
    return state


def changes(events: list[dict[str, Any]], judge: str | None, clock: Callable[[float], float],
            begin: float, end: float) -> tuple[dict[str, Any], list[tuple[float, dict[str, Any]]]]:
    """The panel at the start of the shot, and every change within it at its time in the shot.

    `events` are in video seconds of the take; `clock` turns such a time into seconds of the shot;
    begin and end are the stretch of the take the shot shows.
    """
    belief, click, moment, phase, handed = None, None, 0, None, None
    first = compose(None, None, 0, None, judge)
    out: list[tuple[float, dict[str, Any]]] = []

    def later(prefix: str, after: float) -> dict[str, Any] | None:
        return next((e for e in events if e["t"] >= after and e["text"].startswith(prefix)), None)

    for e in events:
        if e["t"] > end + 0.01:
            break
        text, changed = e["text"], False
        if text.startswith("clerk clicks "):
            click = text.removeprefix("clerk clicks ")
            changed = belief is None  # before the first judged moment the panel says what is being judged
        elif text == "belief" and isinstance(e.get("belief"), dict):
            belief, moment, changed = e["belief"], moment + 1, True
        elif text.startswith("clerk presses Tab") or (text.startswith("mode -> running") and not phase):
            # the hand-over; a scene that does not write the Tab event down still shows the run starting
            found = re.search(r"(\d+) actions", text)
            handed = found.group(1) if found else (str(belief.get("left")) if belief and belief.get("left") else "")
            phase, changed = ("handed", handed), True
        elif text.startswith("clerk presses Esc"):
            stop = later("stopped with", e["t"])
            found = re.search(r"(\d+) steps? left", stop["text"]) if stop else None
            phase, changed = ("stopped", found.group(1) if found else ""), True
        elif text.startswith("mode -> done") and (not phase or phase[0] == "handed"):
            ended = later("run ended", e["t"])
            found = re.search(r"in (\d+) s", ended["text"]) if ended else None
            if ended and "all steps confirmed" in ended["text"]:
                phase, changed = ("done", found.group(1) if found else "", handed), True
        if changed:
            state = compose(belief, click, moment, phase, judge)
            at = clock(e["t"]) if e["t"] > begin else 0.0
            if at <= 0.0:
                first = state
            else:
                out.append((at, state))
    return first, out


def ease(f: float) -> float:
    return 1 - (1 - f) ** 3  # quick start, gentle landing


def mix(a: dict[str, Any], b: dict[str, Any], f: float) -> dict[str, Any]:
    """State b, with its bars part of the way from where they were in a."""
    e = ease(f)
    old = {r["id"]: r["p"] for r in a.get("rows", [])}
    floor = min(old.values()) if old else 0.0
    rows = [r | {"p": old.get(r["id"], floor) + (r["p"] - old.get(r["id"], floor)) * e} for r in b.get("rows", [])]
    out = b | {"rows": rows}
    if b.get("working") is not None:
        w0 = a.get("working") if a.get("working") is not None else 0.0
        out["working"] = w0 + (b["working"] - w0) * e
    if b.get("other") is not None:
        o0 = a.get("other") if a.get("other") is not None else 0.0
        out["other"] = o0 + (b["other"] - o0) * e
    return out


def frames(first: dict[str, Any], steps: list[tuple[float, dict[str, Any]]], total: float, fps: int,
           draw: Callable[[dict[str, Any]], Path], ease_seconds: float = 0.5) -> list[tuple[Path, float]]:
    """(picture, seconds) for the whole shot: a still per state, a few eased frames at every change."""
    out: list[tuple[Path, float]] = []
    here, clock = first, 0.0
    n = max(round(ease_seconds * fps), 1)
    for at, state in steps:
        if json.dumps(state, sort_keys=True) == json.dumps(here, sort_keys=True):
            continue
        at = min(max(at, clock), total)
        if at - clock > 1e-3:
            out.append((draw(here), at - clock))
        for i in range(1, n + 1):
            out.append((draw(mix(here, state, i / n)), 1 / fps))
        here, clock = state, at + n / fps
    if total - clock > 1e-3 or not out:
        out.append((draw(here), max(total - clock, 1 / fps)))
    return out
