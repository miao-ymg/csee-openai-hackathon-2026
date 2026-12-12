"""Build the pitch deck: docs/deck/deck.html -> out/deck/deck.pdf and one PNG per slide.

    cd encore
    uv run python docs/deck/build_deck.py                 # jev if out/match_jev.json exists, else stub
    uv run python docs/deck/build_deck.py --judge stub

Writes out/deck/deck.pdf (1920x1080 pages), out/deck/slide_01.png ... and the filled
out/deck/deck.html. --eval-dir reads match_<judge>.json from another folder, --out writes
elsewhere; together they allow a trial build without touching out/.

Every number on a slide is read at build time: from out/match_<judge>.json, from
eval/fitted_desk_<judge>.json, from the fresh match files (out/match_stub_fresh.json,
out/match_openai_fresh_v5.json), from out/figures/summary.json (scripts/experiments.py), from
out/robustness/summary.json, from the corpus and case folders, or from the constants in
encore/matcher.py and encore/policy.py. The template holds wording and layout only.
When the stub judge is the source, its numbers are tagged "keyword baseline, no model" and
the model's row is "run pending".
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TEMPLATE = HERE / "deck.html"
OUT_DIR = ROOT / "out" / "deck"

PLATFORM_ENV = "PLAYWRIGHT_HOST_PLATFORM_OVERRIDE"
PLATFORM_FALLBACK = "ubuntu24.04-x64"

JUDGES = {"stub": "Keyword baseline, no model", "jev": "Jev model", "openai": "OpenAI model"}
JUDGE_NOUN = {"stub": "Keyword baseline", "jev": "Jev model", "openai": "OpenAI model"}  # as it reads in a table row
STUB_TAG = "keyword baseline, no model"

# The two look-alike emails of slide 4: case id and how the sentence under the chart names it.
CHART_CASES = (("recon-vague-pdf", "the commission statement"), ("invoice-lookalike", "the invoice"))
MAIN_PROCESS = "commission_reconciliation"

# Short names for the steps listed on slide 2, by step id in the corpus.
STEP_LABELS = {
    "enter_rows": "Enter the rows in the Commission tracker",
    "export": "Export the month as CSV",
    "upload": "Import the CSV into the ERP",
    "reply": "Reply to the carrier with the booked total",
    "archive": "Archive the email",
}

WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")

INK, MUTED, GREY, ACCENT, LINE, PAPER = "#14171d", "#5a616e", "#8b919d", "#3346d3", "#dad7cf", "#f7f6f2"


# ------------------------------------------------------------------ reading


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


EVAL_DIR = ROOT / "out"  # where match_<judge>.json is read from; --eval-dir changes it


def match_path(judge: str) -> Path:
    return EVAL_DIR / f"match_{judge}.json"


def source_constant(file: str, name: str) -> float:
    """A module-level number from the source, read without importing the package."""
    text = (ROOT / "encore" / file).read_text(encoding="utf-8")
    found = re.search(rf"^{name}\s*=\s*([0-9.]+)", text, re.M)
    if not found:
        raise SystemExit(f"{name} not found in encore/{file}")
    return float(found.group(1))


def data_url(rel: str) -> str:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"screenshot not found: {rel}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


# --------------------------------------------------------------- formatting


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def word(n: float) -> str:
    n = int(n)
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


def pct(p: float) -> str:
    return f"{round(p * 100):d}%"


def pct_prob(p: float) -> str:
    """A probability as a percentage that never rounds up to 100%."""
    if p > 0.99:
        return "above 99%"
    if p < 0.01:
        return "below 1%"
    return pct(p)


def num(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}"


def prob(x: float) -> str:
    return f"{x:.2f}"


def short_action(action: str) -> str:
    """'Clicked Brightwater Life — October documents' -> 'Open email', and so on."""
    a = action.strip()
    for prefix in ("Clicked ", "Filled in ", "Selected ", "Typed in ", "Typed ", "Pressed "):
        if a.startswith(prefix):
            a = a[len(prefix):]
            break
    if " — " in a:
        return "Open email"
    if re.match(r"Open .+\.\w{2,5}$", a):
        return "Open attachment"
    return a if len(a) <= 16 else a[:15].rstrip() + "…"


def label_runs(labels: list[str]) -> list[tuple[int, str]]:
    """Consecutive repeats become one label at the first of them: 'Add row ×6'."""
    out: list[tuple[int, str]] = []
    i = 0
    while i < len(labels):
        j = i
        while j + 1 < len(labels) and labels[j + 1] == labels[i]:
            j += 1
        out.append((i, labels[i] if j == i else f"{labels[i]} ×{j - i + 1}"))
        i = j + 1
    return out


# -------------------------------------------------------------------- chart


def case_series(match: dict[str, Any], case: str, corpus: dict[str, Any]) -> dict[str, Any]:
    moments = sorted((m for m in match["moments"] if m["case"] == case), key=lambda m: m["k"])
    if not moments:
        raise SystemExit(f"case {case} has no moments in the evaluation output")
    run = next((r for split in match["handover"].values() for r in split["runs"] if r["case"] == case), None)
    first = moments[0]["last_action"]
    sender, _, subject = first.removeprefix("Clicked ").partition(" — ")
    return {
        "case": case,
        "title": corpus[moments[0]["sop"]]["title"],
        "sender": sender,
        "subject": subject,
        "p": [m["p_true"] for m in moments],
        "working": [m["p_working"] for m in moments],
        "labels": [short_action(m["last_action"]) for m in moments],
        "offer_at": run["offer_at"] if run else None,
        "right": bool(run and run["right"]),
        "left": run["left"] if run else 0,
    }


def panel_svg(s: dict[str, Any], n_max: int, gate: float, include: float) -> str:
    w, h = 816, 492
    left, right, top, bottom = 62, 34, 50, 190
    plot_w, plot_h = w - left - right - 24, h - top - bottom
    x0 = left + 12
    step = plot_w / max(n_max - 1, 1)
    n = len(s["p"])

    def x(k: int) -> float:
        return x0 + k * step

    def y(p: float) -> float:
        return top + (1 - p) * plot_h

    x_end = x(n - 1) + 12
    o: list[str] = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']

    # what is handed over once the plan is offered
    if s["offer_at"] is not None:
        xo = x(s["offer_at"])
        o.append(f'<rect x="{xo:.1f}" y="{top}" width="{x(n - 1) + 12 - xo:.1f}" height="{plot_h}" fill="{ACCENT}" opacity="0.09"/>')

    for tick, text in ((0.0, "0"), (0.5, "0.5"), (1.0, "1")):
        o.append(f'<line x1="{left}" x2="{x_end:.1f}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="{LINE}" stroke-width="{2 if tick == 0 else 1.5}"/>')
        o.append(f'<text x="{left - 12}" y="{y(tick) + 8:.1f}" font-size="24" fill="{MUTED}" text-anchor="end">{text}</text>')

    for value in sorted({gate, include}):
        o.append(f'<line x1="{left}" x2="{x_end:.1f}" y1="{y(value):.1f}" y2="{y(value):.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="3 7" stroke-linecap="round"/>')

    def line(values: list[float], colour: str, width: float, r: float) -> None:
        points = " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in enumerate(values))
        o.append(f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')
        for k, v in enumerate(values):
            o.append(f'<circle cx="{x(k):.1f}" cy="{y(v):.1f}" r="{r}" fill="{colour}" stroke="{PAPER}" stroke-width="2"/>')

    line(s["working"], GREY, 3, 5)
    line(s["p"], ACCENT, 4.5, 7)

    if s["offer_at"] is not None:
        k = s["offer_at"]
        xo = x(k)
        o.append(f'<line x1="{xo:.1f}" x2="{xo:.1f}" y1="{top - 14}" y2="{top + plot_h}" stroke="{INK}" stroke-width="2.5"/>')
        o.append(f'<circle cx="{xo:.1f}" cy="{y(s["p"][k]):.1f}" r="13" fill="none" stroke="{INK}" stroke-width="3"/>')
        o.append(f'<text x="{xo + 12:.1f}" y="{top - 22}" font-size="25" font-weight="800" fill="{INK}">Plan offered</text>')
        note = f'{s["left"]} clicks and fields handed over' if s["right"] else "wrong plan offered"
        mid = (xo + x(n - 1) + 12) / 2
        anchor, tx = ("middle", mid) if x(n - 1) + 12 - xo > 420 else ("start", xo + 16)
        o.append(f'<text x="{tx:.1f}" y="{top + plot_h * 0.58:.1f}" font-size="26" font-weight="700" fill="{INK}" text-anchor="{anchor}">{esc(note)}</text>')
    else:
        o.append(f'<text x="{(x(0) + x(n - 1)) / 2:.1f}" y="{top + plot_h * 0.58:.1f}" font-size="26" font-weight="700" fill="{INK}" text-anchor="middle">No plan offered</text>')

    base = top + plot_h
    for k in range(n):
        o.append(f'<line x1="{x(k):.1f}" x2="{x(k):.1f}" y1="{base}" y2="{base + 8}" stroke="{MUTED}" stroke-width="2"/>')
    for k, text in label_runs(s["labels"]):
        tx, ty = x(k) - 4, base + 30
        o.append(f'<text x="{tx:.1f}" y="{ty}" font-size="24" fill="{INK}" transform="rotate(45 {tx:.1f} {ty})">{esc(text)}</text>')

    o.append("</svg>")
    return "".join(o)


def chart_legend(gate: float, include: float) -> str:
    def swatch(colour: str, width: float, r: float) -> str:
        return (f'<svg width="58" height="24"><line x1="3" x2="55" y1="12" y2="12" stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>'
                f'<circle cx="29" cy="12" r="{r}" fill="{colour}"/></svg>')

    dashed = f'<svg width="58" height="24"><line x1="3" x2="55" y1="12" y2="12" stroke="{INK}" stroke-width="2" stroke-dasharray="3 7" stroke-linecap="round"/></svg>'
    shade = f'<svg width="40" height="24"><rect width="40" height="24" fill="{ACCENT}" opacity="0.14"/></svg>'
    threshold = (f"offer threshold {prob(gate)}" if abs(gate - include) < 1e-9
                 else f"thresholds: process {prob(include)}, under way {prob(gate)}")
    items = [
        "<em>Probability of</em>",
        f"<span>{swatch(ACCENT, 4.5, 7)}the true process</span>",
        f"<span>{swatch(GREY, 3, 5)}exactly one process is clear</span>",
        f"<span>{dashed}{threshold}</span>",
        f"<span>{shade}left for the agent</span>",
    ]
    return "".join(items)


def chart_caption(series: list[dict[str, Any]]) -> str:
    """One line under the chart, built from the plotted values."""
    a, b = series
    subject = f"Both say “{a['subject']}”. " if a["subject"] and a["subject"] == b["subject"] else ""
    if all(s["offer_at"] is not None and s["labels"][s["offer_at"]] == "Open attachment" for s in series):
        quiet = all(s["working"][0] < 0.5 for s in series)
        wait = "Nothing is offered on the email alone; the plan" if quiet else "The plan"
        return f"{subject}{wait} comes with the attachment."
    return subject + " ".join(
        f"Plan at “{s['labels'][s['offer_at']]}”, {s['left']} left." if s["offer_at"] is not None else "No plan." for s in series)


def chart_sentence(series: list[dict[str, Any]], names: list[str], gate: float, include: float, n_processes: int) -> str:
    """What the chart shows, in two or three sentences built from the plotted values."""
    parts: list[str] = []
    a, b = series
    if a["subject"] and a["subject"] == b["subject"]:
        parts.append(f"Both emails have the subject “{a['subject']}”.")

    # with only the email open
    p0 = [s["p"][0] for s in series]
    if abs(p0[0] - p0[1]) < 0.005:
        start = f"With only the email open, the true process stands at {pct_prob(p0[0])} for both"
        if abs(p0[0] - 1 / n_processes) < 0.01:
            start += f", the same as a guess among {word(n_processes)}"
    else:
        start = f"With only the email open, the true process stands at {pct_prob(p0[0])} for {names[0]} and {pct_prob(p0[1])} for {names[1]}"

    # the action at which the true process first clears the threshold
    clear = [next((k for k, p in enumerate(s["p"]) if p >= include), None) for s in series]
    cleared = all(k is not None for k in clear)
    if cleared:
        acts = [s["labels"][k] for s, k in zip(series, clear)]
        levels = [pct_prob(s["p"][k]) for s, k in zip(series, clear)]
        if acts[0] == acts[1] == "Open attachment" and levels[0] == levels[1]:
            to = "" if levels[0].startswith("above") else "to "
            parts.append(f"{start}; opening the attachment lifts it {to}{levels[0]}.")
        elif acts[0] == acts[1] == "Open attachment":
            parts.append(f"{start}; opening the attachment lifts it to {levels[0]} and {levels[1]}.")
        else:
            parts.append(f"{start}; it passes {prob(include)} at “{acts[0]}” for {names[0]} and at “{acts[1]}” for {names[1]}.")
    else:
        parts.append(start + ".")
        for s, name, k in zip(series, names, clear):
            if k is None:
                parts.append(f"For {name} it never reaches {prob(include)}.")

    # when the plan is offered and how much is left then
    if cleared and all(s["offer_at"] is not None for s in series):
        gaps = [s["offer_at"] - k for s, k in zip(series, clear)]
        lefts = " and ".join(str(s["left"]) for s in series)
        waited = all(g > 0 and s["working"][s["offer_at"] - 1] < gate <= s["working"][s["offer_at"]] for s, g in zip(series, gaps))
        if gaps[0] == gaps[1] == 0:
            when = "In both, the plan is offered at that action"
        elif gaps[0] == gaps[1] and waited:
            clicks = f"{word(gaps[0])} click{'s' if gaps[0] != 1 else ''} later"
            when = f"The plan is offered {clicks}, when the probability that a process is under way passes {prob(gate)}"
        else:
            when = f"The plan is offered at “{a['labels'][a['offer_at']]}” and at “{b['labels'][b['offer_at']]}”"
        parts.append(f"{when}, with {lefts} clicks and fields still to do.")
    else:
        for s, name in zip(series, names):
            if s["offer_at"] is None:
                parts.append(f"No plan is offered for {name}.")
            else:
                parts.append(f"For {name} the plan is offered at “{s['labels'][s['offer_at']]}”, with {s['left']} clicks and fields still to do.")
    return " ".join(parts)


# ------------------------------------------------------------------- slides


def clicks_before_plan(h: dict[str, Any]) -> str:
    """offer_after_action as the evaluation reports it: how many clicks the clerk had made when the plan
    was offered, mean over the right handovers. The per-run offer_at is the zero-based index of that click."""
    if not h["right"]:
        return "–"
    by_runs = [r["offer_at"] + 1 for r in h.get("runs", []) if r.get("right")]
    if by_runs and abs(sum(by_runs) / len(by_runs) - h["offer_after_action"]) > 1e-6:
        print("warning: offer_after_action is not the mean of offer_at + 1 over the right runs; the file may "
              "predate the change to a click count, rerun the evaluation", file=sys.stderr)
    return num(h["offer_after_action"])


def share_or_dash(value: float | None) -> str:
    return pct(value) if value is not None else "–"


def evidence_row(label: str, cells: list[str], now: bool = False) -> str:
    return f"<tr{' class=\"now\"' if now else ''}><td>{esc(label)}</td>" + "".join(f"<td>{esc(c)}</td>" for c in cells) + "</tr>"


def fitted_cells(match: dict[str, Any]) -> list[str]:
    """Judge and past runs with the fitted settings: the file's own held-out summary, nothing recomputed."""
    probs = (match.get("probabilities") or {}).get("heldout", {})
    held = match["handover"]["heldout"]
    return [share_or_dash(probs.get("process", {}).get("top1")), share_or_dash(probs.get("column", {}).get("top1")),
            share_or_dash(probs.get("column (unseen header)", {}).get("top1")),
            f'{held["right"]} / {held["wrong"]} / {held["missed"]}', pct(held["share"])]


def evidence_rows(judge: str, match: dict[str, Any]) -> str:
    """Held-out ablation of the judge shown (past runs only, judge only), then both judges with past runs."""
    rows = []
    for r in match.get("ablation", []):
        if r["split"] != "heldout":
            continue
        variant = r["variant"].lower()
        if "no judge" in variant:
            label = "Past runs only"
        elif "no past runs" in variant:
            label = f"{JUDGE_NOUN[judge]} only"
        else:
            continue  # judge and past runs: the row built from probabilities and handover below
        rows.append(evidence_row(label, [share_or_dash(r["process_top1"]), share_or_dash(r["column_top1"]),
                                         share_or_dash(r["column_unseen_top1"]),
                                         f'{r["right"]} / {r["wrong"]} / {r["missed"]}', pct(r["share"])]))
    for name in JUDGES:
        label = f"{JUDGE_NOUN[name]} and past runs"
        if name == judge:
            rows.append(evidence_row(label, fitted_cells(match), now=True))
        elif match_path(name).exists():
            rows.append(evidence_row(label, fitted_cells(read_json(match_path(name)))))
    return "".join(rows)


def evidence_caption(match: dict[str, Any]) -> str:
    probs = (match.get("probabilities") or {}).get("heldout", {})
    if not probs:
        return ""
    return (f'Held-out split: {probs["process"]["n"]} process questions, {probs["column"]["n"]} column questions with a known header, '
            f'{probs["column (unseen header)"]["n"]} with a new one, {match["handover"]["heldout"]["should_hand_over"]} handovers due.')


def build_values(judge: str, pages: int) -> dict[str, str]:
    match = read_json(match_path(judge))
    if match.get("judge", judge) != judge:
        print(f"warning: match_{judge}.json says it was made by judge '{match['judge']}'", file=sys.stderr)
    stub = judge == "stub"
    fitted_file = ROOT / "eval" / f"fitted_desk_{judge}.json"
    fitted = read_json(fitted_file) if fitted_file.exists() else match
    thresholds = fitted["thresholds"]
    if thresholds != match["thresholds"]:
        print(f"warning: thresholds in {fitted_file.name} differ from match_{judge}.json; the deck uses the evaluation's",
              file=sys.stderr)
        thresholds = match["thresholds"]
    gate, include = thresholds["gate"], thresholds["include"]

    corpus = {p["id"]: p for p in (read_json(f) for f in sorted((ROOT / "corpus").glob("*.json")))}
    n_cases = len([f for f in (ROOT / "desk" / "data").glob("*.json") if not f.name.startswith("fresh-")])
    cases_judged = len({m["case"] for m in match["moments"]})
    if cases_judged != n_cases:
        print(f"warning: {n_cases} case files but {cases_judged} cases in the evaluation output", file=sys.stderr)
    headers = {h for p in corpus.values() for f in p.get("row_fields", []) for h in f.get("seen_as", {})}

    main = corpus[MAIN_PROCESS]
    ids = [s["id"] for s in main["steps"]]
    after = main["steps"][ids.index("open_attachment") + 1:]
    steps_list = "".join(f"<li>{esc(STEP_LABELS.get(s['id'], re.sub(r'[{}]', '', s['say'])))}</li>" for s in after)

    series = [case_series(match, case, corpus) for case, _ in CHART_CASES]
    names = [name for _, name in CHART_CASES]
    n_max = max(len(s["p"]) for s in series)
    panels = "".join(
        f'<div class="panel"><h3>{esc(s["title"])}</h3><p>From {esc(s["sender"])} · case {esc(s["case"])}</p>'
        f"{panel_svg(s, n_max, gate, include)}</div>" for s in series)

    held, tune = match["handover"]["heldout"], match["handover"]["tune"]
    source_tag = f'<span class="tag">{STUB_TAG}</span>' if stub else ""
    quiet = held["rightly_quiet"]
    margin = source_constant("matcher.py", "MARGIN")
    min_actions = source_constant("matcher.py", "MIN_ACTIONS")
    max_questions = source_constant("policy.py", "MAX_QUESTIONS")

    note = f"Thresholds are fitted on the {tune['traces']} traces of the tune split, then frozen for the fresh cases."
    if stub:
        note += f' <span class="tag">{STUB_TAG}</span><span class="tag pending">{JUDGES["jev"]}: run pending</span>'

    next_line = (f"Run the same evaluation with the model. This deck rebuilds from its output; until then its evaluation numbers are the {STUB_TAG}."
                 if stub else "Ask whenever two columns are near-synonyms, like gross and net earnings. Test timing with clerks "
                              "who leave the script. Run Jev on the same frozen fresh cases.")

    # fresh split, Langfuse loop, robustness: read from the stored evaluation files
    fresh_stub = read_json(EVAL_DIR / "match_stub_fresh.json")
    fresh_model = read_json(EVAL_DIR / "match_openai_fresh_v5.json")
    stub_old = read_json(match_path("stub"))
    summary = read_json(ROOT / "out" / "figures" / "summary.json")
    robust = read_json(ROOT / "out" / "robustness" / "summary.json")
    fs, fm = fresh_stub["handover"]["fresh"], fresh_model["handover"]["fresh"]
    fpm = fresh_model["probabilities"]["fresh"]
    gate_fresh = summary["fresh_gate"]["v5/fresh/gate_operating"]
    always_yes = summary["fresh_gate"]["always yes/fresh"]["accuracy"]["p"]
    wording = summary["wording"]
    v1_acc = wording["v1/tune"]["gate_accuracy"]
    worse = sum(1 for v in ("v2", "v3", "v4") if wording[f"{v}/tune"]["gate_accuracy"] < v1_acc)
    cal = summary["calibration"]
    absent = summary["column_absent"]

    arrow = (f'<svg width="44" height="44" viewBox="0 0 44 44"><path d="M6 22h28M24 11l11 11-11 11" fill="none" stroke="{INK}" '
             f'stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')

    return {
        "pages": str(pages),
        "steps_word": word(len(after)),
        "steps_list": steps_list,
        "recon_runs": str(main["runs"]),
        "chart_legend": chart_legend(gate, include),
        "chart_tags": f'<span class="tag">{STUB_TAG}</span><span class="tag pending">{JUDGES["jev"]}: run pending</span>' if stub else "",
        "chart_panels": panels,
        "chart_sentence": esc(chart_caption(series)),
        "arrow": arrow,
        "n_processes": str(len(corpus)),
        "n_processes_word": word(len(corpus)),
        "total_runs": str(sum(p["runs"] for p in corpus.values())),
        "n_headers": str(len(headers)),
        "gate": prob(gate),
        "include": prob(include),
        "margin": prob(margin),
        "min_actions_word": word(min_actions),
        "max_questions_word": word(max_questions),
        "threshold_note": note,
        "source_tag": source_tag,
        "h_traces": str(held["traces"]),
        "h_share": pct(held["share"]),
        "h_should": str(held["should_hand_over"]),
        "h_actions": num(held["actions_per_handover"]),
        "h_offer": clicks_before_plan(held),
        "h_right": str(held["right"]),
        "h_wrong": str(held["wrong"]),
        "h_missed": str(held["missed"]),
        "h_quiet_line": f"{word(quiet)} more rightly left alone" if quiet else "no trace without a handover due",
        "t_traces": str(tune["traces"]),
        "t_share": pct(tune["share"]),
        "t_actions": num(tune["actions_per_handover"]),
        "t_offer": clicks_before_plan(tune),
        "t_right": str(tune["right"]),
        "t_wrong": str(tune["wrong"]),
        "t_missed": str(tune["missed"]),
        "t_should": str(tune["should_hand_over"]),
        "cmp_rows": evidence_rows(judge, match),
        "cmp_caption": esc(evidence_caption(match)),
        "n_cases": str(n_cases),
        "n_moments": str(len(match["moments"])),
        "n_544_cases": str(len(list((ROOT / "cases").glob("*.json")))),
        "next_line": esc(next_line),
        "n_desk_cases": str(cases_judged),
        "f_cases": str(fs["traces"]),
        "f_moments": str(len(fresh_model["moments"])),
        "f_should": str(fm["should_hand_over"]),
        "f_stub_dev_top1": prob(stub_old["probabilities"]["heldout"]["process"]["top1"]),
        "f_stub_top1": prob(fresh_stub["probabilities"]["fresh"]["process"]["top1"]),
        "f_model_top1": prob(fpm["process"]["top1"]),
        "f_stub_right": str(fs["right"]),
        "f_right": str(fm["right"]),
        "f_wrong": str(fm["wrong"]),
        "f_missed": str(fm["missed"]),
        "f_share": pct(fm["share"]),
        "f_stub_share": pct(fs["share"]),
        "f_gate": prob(gate_fresh["accuracy"]["p"]),
        "f_always_yes": prob(always_yes),
        "f_spec": f'{gate_fresh["specificity"]["k"]} of {gate_fresh["specificity"]["n"]}',
        "lf_worse_word": word(worse).capitalize(),
        "lf_v1_ece": prob(cal["v1/tune/gate"]["ece"]),
        "lf_v5_ece": prob(cal["v5/tune/gate"]["ece"]),
        "lf_v5_fresh_ece": prob(cal["v5/fresh/gate"]["ece"]) if "v5/fresh/gate" in cal else "n/a",
        "lf_always_yes": pct(summary["gate_operating"]["always yes/heldout"]["accuracy"]["p"]),
        "lf_live_right": str(absent["scenarios/after"]["right"]),
        "lf_live_n": str(absent["scenarios/after"]["scenarios"]),
        "rb_model": str(robust["openai_verdict"]["rewrites"]["right"]),
        "rb_rules": str(robust["cedarbridge"]["rewrites"]["right"]),
        "rb_n": str(robust["cedarbridge"]["rewrites"]["n"]),
        "rb_ref_model": str(robust["openai_verdict"]["per_kind"]["negation"]["right"]),
        "rb_ref_rules": str(robust["cedarbridge"]["per_kind"]["negation"]["right"]),
        "rb_ref_n": str(robust["cedarbridge"]["per_kind"]["negation"]["n"]),
        "rb_ref_false": str(robust["cedarbridge"]["per_kind"]["negation"]["false_offers"]),
        "rb_fills_before": str(absent["scenarios/before"]["wrong_field_fills"]),
        "rb_fills_after": str(absent["scenarios/after"]["wrong_field_fills"]),
        "rb_asks_more": str(absent["scenarios/after"]["asks"] - absent["scenarios/before"]["asks"]),
        "rb_desk_asks": str(absent["desk/after/tune"]["asks"] - absent["desk/before/tune"]["asks"]),
    }


def fill(template: str, values: dict[str, str]) -> str:
    def one(found: re.Match[str]) -> str:
        key = found.group(1)
        if key.startswith("img:"):
            return data_url(key[4:])
        if key not in values:
            raise SystemExit(f"deck.html asks for {{{{{key}}}}} but build_deck.py has no value for it")
        return values[key]

    return re.sub(r"\{\{([A-Za-z0-9_:./-]+)\}\}", one, template)


# ------------------------------------------------------------------- render


def render(page_html: str, out_dir: Path) -> list[Path]:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    filled = out_dir / "deck.html"
    filled.write_text(page_html, encoding="utf-8")
    written = [filled]
    for attempt in (1, 2):
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except PlaywrightError:
                # Same fallback as docs/poster/make_poster.py: the driver picks the browser build
                # from the host platform when it starts, so the override needs a fresh driver.
                if attempt == 2 or os.environ.get(PLATFORM_ENV):
                    raise
                os.environ[PLATFORM_ENV] = PLATFORM_FALLBACK
                continue
            try:
                page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
                page.goto(filled.as_uri())
                page.evaluate("() => document.fonts.ready")
                slides = page.locator("section.slide")
                for i in range(slides.count()):
                    png = out_dir / f"slide_{i + 1:02d}.png"
                    slides.nth(i).screenshot(path=str(png))
                    written.append(png)
                for stale in out_dir.glob("slide_*.png"):
                    if stale not in written:
                        stale.unlink()
                pdf = out_dir / "deck.pdf"
                page.pdf(path=str(pdf), width="1920px", height="1080px", print_background=True,
                         prefer_css_page_size=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
                written.append(pdf)
            finally:
                browser.close()
            return written
    raise RuntimeError("unreachable")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the pitch deck from the evaluation output.")
    parser.add_argument("--judge", choices=sorted(JUDGES), default=None,
                        help="whose numbers to show; default: jev if out/match_jev.json exists, else stub")
    parser.add_argument("--out", default=str(OUT_DIR), help="output folder, default out/deck")
    parser.add_argument("--eval-dir", default=None, help="folder with match_<judge>.json, default out")
    args = parser.parse_args(argv)
    if args.eval_dir:
        global EVAL_DIR
        EVAL_DIR = Path(args.eval_dir).resolve()

    judge = args.judge or next((j for j in ("jev", "openai") if match_path(j).exists()), "stub")
    if not match_path(judge).exists():
        raise SystemExit(f"{match_path(judge)} does not exist; run `uv run encore match --judge {judge} --build --fit` first")

    template = TEMPLATE.read_text(encoding="utf-8")
    page_html = fill(template, build_values(judge, template.count('<section class="slide')))
    written = render(page_html, Path(args.out))
    print(f"judge: {judge} ({JUDGES[judge]})")
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
