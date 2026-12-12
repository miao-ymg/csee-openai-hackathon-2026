"""Comparison experiments, statistics and figures from evaluation data we already have. No model call.

Reads eval/traces.jsonl (labels, page context), desk/data/*.json (the cases' expected rows and
column mapping, needed by the code's own handover replay), out/match_{stub,openai_v1..v5}.json,
out/match_openai_{hide-*,absent}.json and out/scenarios_{stub,openai_v1,openai_v5,openai_v5_absent}.json. Writes out/figures/*.png and out/figures/summary.json.

Run with a Python that has matplotlib and pydantic (the uv environment has no matplotlib):

    python3 scripts/experiments.py
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from encore import matcheval, matcher  # noqa: E402
from encore import sop as sops  # noqa: E402
from encore.policy import Thresholds  # noqa: E402
from encore.schema import Decision  # noqa: E402

OUT = ROOT / "out/figures"
DPI = 150
N_BOOT = 2000
SEED = 20261212

GREY, V1, V5 = "#8c8c8c", "#9ecae1", "#08519c"
OTHER = {"v2": "#d9c7a7", "v3": "#c2a878", "v4": "#a68a5b"}
PROC = "#d95f02"
RED = "#cb181d"
COLOUR = {"stub": GREY, "v1": V1, "v2": OTHER["v2"], "v3": OTHER["v3"], "v4": OTHER["v4"], "v5": V5}
LABEL = {"stub": "keyword baseline", "v1": "OpenAI, wording v1", "v2": "OpenAI, v2", "v3": "OpenAI, v3",
         "v4": "OpenAI, v4", "v5": "OpenAI, wording v5"}
FILES = {"stub": "match_stub.json", **{f"v{i}": f"match_openai_v{i}.json" for i in range(1, 6)}}
SPLITS = ("tune", "heldout")
SPLIT_NAME = {"tune": "tune", "heldout": "held-out", "all": "all 21 cases", "fresh": "fresh (24 new cases)"}

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.titlesize": 12, "legend.frameon": False})


# ------------------------------------------------------------------ loading


def load_all() -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    rows = [r for r in matcheval.load() if r["split"] in SPLITS]  # the fresh split has its own match files
    cases = {c["case_id"]: c for c in matcheval.load_cases()}
    runs = {}
    for name, f in FILES.items():
        data = json.loads((ROOT / "out" / f).read_text())
        keys = [(m["case"], m["k"]) for m in data["moments"]]
        assert keys == [(r["case"], r["k"]) for r in rows], f"{f}: moments not aligned with traces"
        runs[name] = data
    return rows, cases, runs


def gate_label(row: dict) -> int:
    return 1 if row["clear"] else 0


def process_scored(row: dict) -> bool:
    """Same moment set as matcheval.probability_metrics: the process is only knowable once the evidence is clear."""
    return row["sop"] != "none" and row["clear"]


# ------------------------------------------------------------------ 1. reliability


def reliability(p: list[float], y: list[int], bins: int = 10) -> dict[str, Any]:
    edges = [i / bins for i in range(bins + 1)]
    out = []
    ece = 0.0
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        idx = [j for j, v in enumerate(p) if (lo <= v < hi) or (i == bins - 1 and v == 1.0)]
        if not idx:
            continue
        conf = sum(p[j] for j in idx) / len(idx)
        acc = sum(y[j] for j in idx) / len(idx)
        ece += len(idx) / len(p) * abs(acc - conf)
        out.append({"lo": lo, "hi": hi, "n": len(idx), "mean_p": conf, "freq": acc})
    brier = sum((a - b) ** 2 for a, b in zip(p, y)) / len(p)
    return {"n": len(p), "ece": ece, "brier_binary": brier, "bins": out,
            "n_middle": sum(1 for v in p if 0.05 < v < 0.95)}


def calibration_data(rows: list[dict], runs: dict[str, dict]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for name in ("stub", "v1", "v5"):
        ms = runs[name]["moments"]
        for split in (*SPLITS, "all"):
            sel = [i for i, r in enumerate(rows) if split == "all" or r["split"] == split]
            # Gate: P(yes) against "the evidence on screen is clear" (binary calibration).
            gp = [ms[i]["p_working"] for i in sel]
            gy = [gate_label(rows[i]) for i in sel]
            # Process: confidence in the top process against "the top process is the true one".
            psel = [i for i in sel if process_scored(rows[i])]
            pp = [ms[i]["p_top"] for i in psel]
            py = [1 if ms[i]["top"] == rows[i]["sop"] else 0 for i in psel]
            res[f"{name}/{split}/gate"] = reliability(gp, gy)
            res[f"{name}/{split}/process"] = reliability(pp, py)
            res[f"{name}/{split}/gate"]["accuracy"] = sum((a >= 0.5) == bool(b) for a, b in zip(gp, gy)) / len(gp)
            res[f"{name}/{split}/process"]["accuracy"] = sum(py) / len(py)
            # The 12 moments that are not yet clear: the only place a false yes can show up.
            neg = [ms[i]["p_working"] for i in sel if not rows[i]["clear"]]
            res[f"{name}/{split}/gate"]["not_clear"] = {"n": len(neg), "yes_at_0.5": sum(v >= 0.5 for v in neg),
                                                       "max_p_yes": max(neg) if neg else None}
    return res


def fig_reliability(cal: dict[str, Any]) -> None:
    cols = (*SPLITS, "fresh") if "v5/fresh/gate" in cal else (*SPLITS, "all")
    fig, axes = plt.subplots(2, 3, figsize=(12, 7.6))
    for r, q in enumerate(("process", "gate")):
        for c, split in enumerate(cols):
            ax = axes[r, c]
            ax.plot([0, 1], [0, 1], color="#cccccc", lw=1, zorder=0)
            for name, marker in (("stub", "s"), ("v1", "o"), ("v5", "D")):
                d = cal[f"{name}/{split}/{q}"]
                xs = [b["mean_p"] for b in d["bins"]]
                ys = [b["freq"] for b in d["bins"]]
                sz = [12 + 2.2 * b["n"] for b in d["bins"]]
                ax.plot(xs, ys, color=COLOUR[name], lw=0.8, alpha=0.6)
                ax.scatter(xs, ys, s=sz, color=COLOUR[name], marker=marker, edgecolor="white", lw=0.6, zorder=3,
                           label=f"{LABEL[name]}: ECE {d['ece']:.3f}, n={d['n']}")
            ax.set_xlim(-0.03, 1.03)
            ax.set_ylim(-0.03, 1.03)
            ax.set_aspect("equal")
            what = "P(top process)" if q == "process" else "P(gate = yes)"
            ax.set_xlabel(f"predicted {what}, mean per bin")
            ax.set_ylabel("observed: top process is right" if q == "process" else "observed: evidence is clear")
            ax.set_title(f"{'Which process' if q == 'process' else 'Gate: is it clear?'}, {SPLIT_NAME[split]}")
            ax.legend(loc="lower right", fontsize=7)
    fig.suptitle("Reliability: wording v5 keeps the gate close to the diagonal, also on 24 fresh cases (ECE 0.030 tune, 0.015 held-out,\n"
                 "0.032 fresh); v1 and the baseline are under-confident. Process answers sit almost all in the top bin. Marker area = moments",
                 fontsize=10.5)
    fig.tight_layout()
    fig.savefig(OUT / "reliability.png", dpi=DPI)
    plt.close(fig)


# ------------------------------------------------------------------ 2. belief over clicks


def fig_belief(rows: list[dict], runs: dict[str, dict]) -> dict[str, Any]:
    order = sorted({r["case"] for r in rows}, key=lambda c: (next(r["split"] for r in rows if r["case"] == c) != "heldout", c))
    offers = {name: {run["case"]: run for s in SPLITS for run in runs[name]["handover"][s]["runs"]} for name in ("v1", "v5")}
    th = {name: runs[name]["thresholds"]["gate"] for name in ("v1", "v5")}
    ncol = 4
    nrow = math.ceil(len(order) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(13, 2.15 * nrow), sharey=True)
    info = {}
    for ax, case in zip(axes.flat, order):
        idx = [i for i, r in enumerate(rows) if r["case"] == case]
        xs = [rows[i]["k"] + 1 for i in idx]
        for i in idx:
            if not rows[i]["clear"]:
                ax.axvspan(rows[i]["k"] + 0.5, rows[i]["k"] + 1.5, color="#eeeeee", zorder=0)
        sop = rows[idx[0]]["sop"]
        if sop != "none":
            ax.plot(xs, [runs["v5"]["moments"][i]["p_true"] for i in idx], color=PROC, lw=1.6, marker=".", ms=4)
        ax.plot(xs, [runs["v1"]["moments"][i]["p_working"] for i in idx], color=V1, lw=1.4, ls="--", marker=".", ms=3)
        ax.plot(xs, [runs["v5"]["moments"][i]["p_working"] for i in idx], color=V5, lw=1.6, marker=".", ms=4)
        ax.axhline(th["v5"], color=V5, lw=0.8, ls=":")
        ax.axhline(th["v1"], color=V1, lw=0.8, ls=":")
        line = {}
        for name, col, y in (("v1", V1, 1.10), ("v5", V5, 1.10)):
            run = offers[name][case]
            if run["offer_at"] is not None:
                x = run["offer_at"] + 1
                ax.axvline(x, color=col, lw=1.2 if name == "v5" else 2.4, alpha=0.9, zorder=1)
                mark = "right" if run["right"] else "WRONG"
                line[name] = {"offered_after_click": x, "right": run["right"]}
            else:
                line[name] = {"offered_after_click": None, "should": run["should"]}
        r1, r5 = offers["v1"][case], offers["v5"][case]
        status = []
        for name, run in (("v1", r1), ("v5", r5)):
            if run["offer_at"] is not None:
                status.append(f"{name}: offer @{run['offer_at'] + 1}{'' if run['right'] else ' WRONG'}")
            else:
                status.append(f"{name}: {'MISSED' if run['should'] else 'quiet (ok)'}")
        split = "held-out" if rows[idx[0]]["split"] == "heldout" else "tune"
        ax.set_title(f"{case} ({split})\n{sop} | {', '.join(status)}", fontsize=7.2)
        ax.set_ylim(-0.05, 1.12)
        ax.set_xlim(0.5, max(xs) + 0.5)
        ax.tick_params(labelsize=7)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        info[case] = line
    for ax in list(axes.flat)[len(order):]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("probability", fontsize=8)
    for ax in axes[-1, :]:
        ax.set_xlabel("after click no.", fontsize=8)
    handles = [Line2D([], [], color=PROC, lw=1.6, label="P(true process), v5"),
               Line2D([], [], color=V5, lw=1.6, label="P(gate = yes), v5"),
               Line2D([], [], color=V1, lw=1.4, ls="--", label="P(gate = yes), v1"),
               Line2D([], [], color=V5, lw=0.8, ls=":", label=f"gate threshold v5 ({th['v5']})"),
               Line2D([], [], color=V1, lw=0.8, ls=":", label=f"gate threshold v1 ({th['v1']})"),
               Line2D([], [], color=V5, lw=1.2, label="plan offered (v5)"),
               Line2D([], [], color=V1, lw=2.4, label="plan offered (v1)"),
               Patch(color="#eeeeee", label="evidence not yet clear (label)")]
    fig.legend(handles=handles, loc="lower right", ncol=2, fontsize=8, bbox_to_anchor=(0.99, 0.02))
    fig.suptitle("Belief over clicks: P(true process) is near 1 from click 1 or 2; with v5 the gate rises with it and every offer "
                 "comes after click 2 (v1: clicks 2 to 4). Thornbury's gate stays below 0.5 until click 5, when only 4 actions are left", fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT / "belief_over_clicks.png", dpi=DPI)
    plt.close(fig)
    return info


# ------------------------------------------------------------------ 3. threshold sweep (code's own replay)


def rebuild(row: dict, m: dict, case: dict) -> dict[str, Decision]:
    """Decisions for matcheval.simulate from what the match files kept (p_top, top, p_true, p_working).

    The full process distribution was not stored, so the runner-up is set to its largest possible value
    (worst case for the margin rule). Column answers were not stored either; the OpenAI judge got every
    column right with Brier < 1e-20 on both splits, so the true column is used with p = 1. For a wrong
    top process its columns are guessed from past header counts, so a wrong match is still replayed as an offer.
    """
    top, p_top, sop = m["top"], m["p_top"], row["sop"]
    if top == sop:
        runner = 1.0 - p_top
    else:
        p_true = m["p_true"] if sop != "none" else 0.0
        runner = max(p_true, 1.0 - p_top - p_true)
    process = Decision(question_id=matcher.PROCESS, probabilities={top: p_top}, top=top, p_top=p_top,
                       margin=p_top - runner)
    yes = m["p_working"]
    out = {matcher.PROCESS: process,
           matcher.WORKING: Decision(question_id=matcher.WORKING, probabilities={"yes": yes, "no": 1 - yes},
                                     top="yes" if yes >= 0.5 else "no", p_top=max(yes, 1 - yes), margin=abs(2 * yes - 1))}
    attachment = (row["context"].get("mail") or {}).get("attachment")
    if attachment:
        truth = (case["work_item"].get("expected") or {}).get("mapping") or {}
        columns = attachment.get("columns") or []
        for sop_id in {sop, top} - {"none"}:
            s = sops.by_id(sop_id)
            for f in s.row_fields:
                if sop_id == sop and f.id in truth:
                    col = truth[f.id]
                else:
                    seen = {sops.norm(k): v for k, v in f.seen_as.items()}
                    col = max(columns, key=lambda h: seen.get(sops.norm(h), 0)) if columns else ""
                out[f"{matcher.COL}{sop_id}:{f.id}"] = Decision(question_id=f"{matcher.COL}{sop_id}:{f.id}",
                                                                 probabilities={col: 1.0}, top=col, p_top=1.0, margin=1.0)
    return out


def replay(rows: list[dict], judged: list[dict], th: Thresholds, split: str | None) -> dict[str, Any]:
    m = matcheval.handover_metrics(rows, judged, th, split)
    return {k: m[k] for k in ("right", "wrong", "missed", "should_hand_over", "rightly_quiet", "share", "utility",
                              "offer_after_action")} | {"runs": m["runs"]}


def sweep_data(rows: list[dict], cases: dict, runs: dict[str, dict]) -> dict[str, Any]:
    res: dict[str, Any] = {"validation": {}, "gate": {}, "include": {}}
    gates = [round(0.05 * i, 2) for i in range(1, 20)] + [0.97, 0.99, 0.995, 0.999]
    includes = [round(0.05 * i, 2) for i in range(6, 20)] + [0.97, 0.99, 0.995, 0.999]
    for name in ("v1", "v2", "v3", "v4", "v5"):
        data = runs[name]
        judged = [rebuild(r, m, cases[r["case"]]) for r, m in zip(rows, data["moments"])]
        fitted = Thresholds(**data["thresholds"])
        # Validation: the rebuilt decisions must reproduce the stored per-case outcome at the fitted thresholds.
        agree, total, diffs = 0, 0, []
        for split in SPLITS:
            mine = {r["case"]: r for r in replay(rows, judged, fitted, split)["runs"]}
            for stored in data["handover"][split]["runs"]:
                got = mine[stored["case"]]
                same = (got["offer_at"], got["right"], got["wrong"], round(got["share"], 6)) == (
                    stored["offer_at"], stored["right"], stored["wrong"], round(stored["share"], 6))
                agree += same
                total += 1
                if not same:
                    diffs.append({"case": stored["case"], "stored": [stored["offer_at"], stored["right"]],
                                  "replayed": [got["offer_at"], got["right"]]})
        res["validation"][name] = {"agree": agree, "of": total, "diffs": diffs}
        for axis, grid in (("gate", gates), ("include", includes)):
            out = []
            for v in grid:
                th = fitted.model_copy(update={axis: v})
                for split in SPLITS:
                    m = replay(rows, judged, th, split)
                    m.pop("runs")
                    out.append({axis: v, "split": split} | m)
            res[axis][name] = out
        # Full grid for v5: worst-case wrong and missed over gate x include, both splits together.
        if name == "v5":
            grid = []
            for g in gates:
                for inc in includes:
                    for split in SPLITS:
                        m = replay(rows, judged, fitted.model_copy(update={"gate": g, "include": inc}), split)
                        grid.append({"gate": g, "include": inc, "split": split, "right": m["right"], "wrong": m["wrong"],
                                     "missed": m["missed"], "share": m["share"], "utility": m["utility"]})
            res["grid_v5"] = grid
    return res


def fig_sweep(sw: dict[str, Any], runs: dict[str, dict], axis: str) -> None:
    metrics = (("wrong", "wrong offers (cases)"), ("missed", "missed handovers (cases)"), ("share", "work handed over"))
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4), sharex=True)
    for r, split in enumerate(SPLITS):
        for c, (key, label) in enumerate(metrics):
            ax = axes[r, c]
            for name in ("v1", "v5"):
                pts = [p for p in sw[axis][name] if p["split"] == split]
                xs = [p[axis] for p in pts]
                ys = [p[key] for p in pts]
                ax.plot(xs, ys, color=COLOUR[name], lw=2.2 if name == "v5" else 1.6, ls="-" if name == "v5" else "--",
                        marker="o", ms=3, label=LABEL[name])
                fitted = runs[name]["thresholds"][axis]
                ax.axvline(fitted, color=COLOUR[name], lw=1, ls=":")
            if key == "share":
                ax.set_ylim(-0.03, 1.03)
                ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            else:
                n_should = pts[0]["should_hand_over"]
                ax.set_ylim(-0.3, max(n_should, 1) + 0.5)
                ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
            ax.set_title(f"{label}, {SPLIT_NAME[split]}")
            ax.set_xlabel(f"{axis} threshold" + (" (include fixed at fitted)" if axis == "gate" else " (gate fixed at fitted)"))
            if c == 0 and r == 0:
                ax.legend(fontsize=8, loc="upper left")
    title = {"gate": "Gate sweep: zero wrong offers at every gate from 0.05 to 0.999 for both wordings; v5 is flat on held-out,\n"
                     "v1 loses work above 0.75; on tune v5 catches its one miss only below gate 0.5 (Thornbury, gate 0.47). Dotted = fitted",
             "include": "Include sweep: flat. Same handovers and zero wrong offers from 0.3 to 0.999, because P(top process) "
                        "is near 1 whenever the gate opens. Dotted = fitted"}[axis]
    fig.suptitle(title, fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(OUT / f"threshold_sweep_{axis}.png", dpi=DPI)
    plt.close(fig)


def fig_grid(sw: dict[str, Any], runs: dict[str, dict]) -> dict[str, Any]:
    grid = sw["grid_v5"]
    gates = sorted({p["gate"] for p in grid})
    incs = sorted({p["include"] for p in grid})
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    facts = {}
    for ax, split in zip(axes, SPLITS):
        pts = {(p["gate"], p["include"]): p for p in grid if p["split"] == split}
        z = [[pts[(g, i)]["utility"] for g in gates] for i in incs]
        im = ax.imshow(z, origin="lower", cmap="Blues", aspect="auto")
        for v in sorted({round(u, 2) for row in z for u in row}):
            cells = [(xi, yi) for yi, row in enumerate(z) for xi, u in enumerate(row) if round(u, 2) == v]
            xi = sum(c[0] for c in cells) / len(cells)
            yi = sum(c[1] for c in cells) / len(cells)
            ax.text(xi, yi, f"utility {v:.2f}\n({len(cells)} settings)", ha="center", va="center", fontsize=8,
                    color="black", bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none"})
        ax.set_xticks(range(len(gates)), [str(g) for g in gates], rotation=90, fontsize=6.5)
        ax.set_yticks(range(len(incs)), [str(i) for i in incs], fontsize=6.5)
        ax.set_xlabel("gate threshold")
        ax.set_ylabel("include threshold")
        # The fit's own grid: gate and include in 0.5 ... 0.9.
        gx = [gates.index(g) for g in (0.5, 0.9)]
        iy = [incs.index(i) for i in (0.5, 0.9)]
        ax.add_patch(matplotlib.patches.Rectangle((gx[0] - 0.5, iy[0] - 0.5), gx[1] - gx[0] + 1, iy[1] - iy[0] + 1,
                                                  fill=False, edgecolor="black", lw=1.4, ls="--"))
        fg, fi = runs["v5"]["thresholds"]["gate"], runs["v5"]["thresholds"]["include"]
        ax.scatter([gates.index(fg)], [incs.index(fi)], s=150, facecolor="none", edgecolor=RED, lw=1.8)
        in_fit = [pts[(g, i)]["utility"] for g in (0.5, 0.6, 0.7, 0.8, 0.9) for i in (0.5, 0.6, 0.7, 0.8, 0.9)]
        facts[split] = {"fit_grid_utilities": sorted(set(round(u, 6) for u in in_fit)),
                        "wrong_anywhere": sum(p["wrong"] for p in pts.values()),
                        "best_utility": max(p["utility"] for p in pts.values()),
                        "best_at": sorted({(p["gate"], p["include"]) for p in pts.values()
                                           if abs(p["utility"] - max(q["utility"] for q in pts.values())) < 1e-9})[:3]}
        ax.set_title(f"handover utility, {SPLIT_NAME[split]} (dashed box = fit grid, red circle = fitted)", fontsize=9)
        fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("Threshold surface, wording v5: flat. All 25 settings of the fit grid tie on tune utility, no setting anywhere gives a\n"
                 "wrong offer, and the fitted (0.9, 0.9) is the strictest tie, not an optimum. Gates below 0.5 (outside the fit grid) "
                 "catch the one tune miss", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / "threshold_surface_v5.png", dpi=DPI)
    plt.close(fig)
    return facts


# ------------------------------------------------------------------ 4. ablation


def fig_ablation(runs: dict[str, dict]) -> dict[str, Any]:
    variants = ["past runs only (no judge)", "judge only (no past runs)", "judge and past runs, fitted"]
    short = ["past runs only", "judge only", "both (fitted)"]
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.6), sharey="col")
    table = {}
    for r, split in enumerate(SPLITS):
        for c, (key, label) in enumerate((("process_top1", "process top-1"), ("share", "work handed over"))):
            ax = axes[r, c]
            for j, name in enumerate(("stub", "v5")):
                vals, notes = [], []
                for v in variants:
                    e = next(a for a in runs[name]["ablation"] if a["variant"] == v and a["split"] == split)
                    vals.append(e[key] or 0.0)
                    notes.append(f"{e['right']}/{e['wrong']}/{e['missed']}")
                    table[f"{name}/{split}/{v}"] = {k: e[k] for k in ("process_top1", "process_brier", "right", "wrong",
                                                                      "missed", "should", "share")}
                xs = [i + (j - 0.5) * 0.38 for i in range(len(variants))]
                bars = ax.bar(xs, vals, width=0.36, color=COLOUR[name], label=LABEL[name])
                for b, v, n in zip(bars, vals, notes):
                    txt = f"{v:.2f}" if key == "process_top1" else f"{v:.0%}\nR/W/M {n}"
                    ax.text(b.get_x() + b.get_width() / 2, v + 0.02, txt, ha="center", va="bottom", fontsize=7)
            ax.set_xticks(range(len(variants)), short)
            ax.set_ylim(0, 1.22)
            ax.set_ylabel(label)
            ax.set_title(f"{label}, {SPLIT_NAME[split]}")
            if r == 0 and c == 0:
                ax.legend(fontsize=8, loc="upper left")
    fig.suptitle("Ablation: past runs alone are a majority-class guess (always 'reconciliation': 0.28 tune, 0.44 held-out)\nand never "
                 "hand over; the judge carries the result. Baseline 'both' is a=0, b=2 (no past runs, judge squared). R/W/M = right/wrong/missed cases", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "ablation.png", dpi=DPI)
    plt.close(fig)
    return table


# ------------------------------------------------------------------ 5. wording comparison


def gate_brier(rows: list[dict], ms: list[dict], split: str) -> float:
    sel = [i for i, r in enumerate(rows) if r["split"] == split]
    # Two-class Brier as in matcheval.probability_metrics (sum over yes and no).
    return sum(2 * (ms[i]["p_working"] - gate_label(rows[i])) ** 2 for i in sel) / len(sel)


def fig_wording(rows: list[dict], runs: dict[str, dict]) -> dict[str, Any]:
    names = ["v1", "v2", "v3", "v4", "v5"]
    table: dict[str, Any] = {}
    fig, axes = plt.subplots(2, 5, figsize=(17, 6.6))
    wname = {"tune": "tune", "heldout": "dev"}
    for r, split in enumerate(SPLITS):
        proc = [runs[n]["probabilities"][split]["process"]["top1"] for n in names]
        pbri = [runs[n]["probabilities"][split]["process"]["brier"] for n in names]
        table[f"noise_floor/{split}"] = {"process_top1_min": min(proc), "process_top1_max": max(proc),
                                         "process_brier_min": min(pbri), "process_brier_max": max(pbri),
                                         "n_process_moments": runs["v5"]["probabilities"][split]["process"]["n"]}
        ax = axes[r, 4]
        bars = ax.bar(names, proc, color=[COLOUR[n] for n in names])
        for bar, v in zip(bars, proc):
            ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
        ax.axhspan(min(proc), max(proc), color="#fdd0a2", alpha=0.6, zorder=0)
        ax.set_ylim(0.9, 1.01)
        ax.set_title(f"noise floor: process top-1\n(same question in all five runs), {wname[split]}", fontsize=8.5)
        acc, bri, share, after = [], [], [], []
        rwm = []
        for n in names:
            pm = runs[n]["probabilities"][split]["working"]
            hm = runs[n]["handover"][split]
            b = gate_brier(rows, runs[n]["moments"], split)
            assert abs(b - pm["brier"]) < 1e-9, "gate Brier does not match the stored one"
            acc.append(pm["top1"])
            bri.append(pm["brier"])
            share.append(hm["share"])
            after.append(hm["offer_after_action"])
            rwm.append((hm["right"], hm["wrong"], hm["missed"], hm["should_hand_over"]))
            table[f"{n}/{split}"] = {"gate_accuracy": pm["top1"], "gate_brier": pm["brier"], "n_moments": pm["n"],
                                     "right": hm["right"], "wrong": hm["wrong"], "missed": hm["missed"],
                                     "should": hm["should_hand_over"], "share": hm["share"],
                                     "offer_after_click": hm["offer_after_action"],
                                     "gate_threshold": runs[n]["thresholds"]["gate"]}
        cols = [COLOUR[n] for n in names]
        for ax, vals, label, fmt in ((axes[r, 0], acc, "gate accuracy", "{:.2f}"), (axes[r, 1], bri, "gate Brier (lower is better)", "{:.3f}"),
                                     (axes[r, 3], share, "work handed over", "{:.0%}")):
            bars = ax.bar(names, vals, color=cols)
            for bar, v in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width() / 2, v, fmt.format(v), ha="center", va="bottom", fontsize=7.5)
            ax.set_title(f"{label}, {wname[split]}", fontsize=8.5)
            ax.set_ylim(0, max(1.0, max(vals)) * 1.15)
        ax = axes[r, 2]
        right = [x[0] for x in rwm]
        wrong = [x[1] for x in rwm]
        missed = [x[2] for x in rwm]
        ax.bar(names, right, color=cols, label="right")
        ax.bar(names, wrong, bottom=right, color=RED, label="wrong")
        ax.bar(names, missed, bottom=[a + b for a, b in zip(right, wrong)], color="white", edgecolor="#777777",
               hatch="///", label="missed")
        ax.set_title(f"handovers of {rwm[0][3]} that should happen, {wname[split]}", fontsize=8.5)
        ax.set_ylim(0, rwm[0][3] * 1.25)
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        if r == 0:
            ax.legend(fontsize=7, loc="upper right", ncol=3)
    fig.suptitle("Gate wordings v1 to v5 (OpenAI judge, same 192 moments, one run each): v5 cuts gate Brier 12x on tune and 16x on dev; "
                 "handover counts equal v1's.\n'dev' = the held-out split, which was looked at while v5 was written; v5 was not picked by the tune-only rule. "
                 "Orange band = spread of an identical question across runs", fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(OUT / "wording_v1_to_v5.png", dpi=DPI)
    plt.close(fig)
    return table


# ------------------------------------------------------------------ 6. bootstrap


def per_case(rows: list[dict], data: dict) -> dict[str, dict]:
    ms = data["moments"]
    runs = {r["case"]: r for s in SPLITS for r in data["handover"][s]["runs"]}
    out: dict[str, dict] = {}
    for i, r in enumerate(rows):
        c = out.setdefault(r["case"], {"split": r["split"], "proc_n": 0, "proc_ok": 0, "gate_n": 0, "gate_ok": 0})
        c["gate_n"] += 1
        c["gate_ok"] += int((ms[i]["p_working"] >= 0.5) == r["clear"])
        if process_scored(r):
            c["proc_n"] += 1
            c["proc_ok"] += int(ms[i]["top"] == r["sop"])
    for case, c in out.items():
        run = runs[case]
        c |= {"should": run["should"], "right": run["right"], "wrong": run["wrong"], "share": run["share"],
              "quiet_ok": (not run["should"]) and run["offer_at"] is None}
    return out


def stats(cs: list[dict]) -> dict[str, float]:
    should = sum(c["should"] for c in cs)
    pn = sum(c["proc_n"] for c in cs)
    return {
        "handover_correct": sum(c["right"] or c["quiet_ok"] for c in cs) / len(cs),  # right offer, or rightly quiet
        "right_of_should": sum(c["right"] for c in cs) / should if should else float("nan"),
        "work_handed_over": sum(c["share"] for c in cs if c["right"]) / should if should else float("nan"),
        "process_top1": sum(c["proc_ok"] for c in cs) / pn if pn else float("nan"),
        "gate_accuracy": sum(c["gate_ok"] for c in cs) / sum(c["gate_n"] for c in cs),
        "wrong_offers": sum(c["wrong"] for c in cs),
    }


def pct(xs: list[float], q: float) -> float:
    xs = sorted(x for x in xs if not math.isnan(x))
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def bootstrap(rows: list[dict], runs: dict[str, dict], scen: dict[str, list[int]]) -> dict[str, Any]:
    rng = random.Random(SEED)
    res: dict[str, Any] = {}
    pcs = {n: per_case(rows, runs[n]) for n in ("stub", "v1", "v5")}
    for split in ("heldout", "tune", "all"):
        names = sorted(c for c, v in pcs["v5"].items() if split == "all" or v["split"] == split)
        draws = [[rng.choice(names) for _ in names] for _ in range(N_BOOT)]  # same draws for every judge: paired
        for n in ("stub", "v1", "v5"):
            point = stats([pcs[n][c] for c in names])
            boots = [stats([pcs[n][c] for c in d]) for d in draws]
            res[f"{n}/{split}"] = {"cases": len(names),
                                   **{k: {"point": point[k], "lo": pct([b[k] for b in boots], 0.025),
                                          "hi": pct([b[k] for b in boots], 0.975)} for k in point}}
        for k in ("gate_accuracy", "work_handed_over", "process_top1"):
            diffs = [stats([pcs["v5"][c] for c in d])[k] - stats([pcs["v1"][c] for c in d])[k] for d in draws]
            point = stats([pcs["v5"][c] for c in names])[k] - stats([pcs["v1"][c] for c in names])[k]
            res[f"v5_minus_v1/{split}/{k}"] = {"point": point, "lo": pct(diffs, 0.025), "hi": pct(diffs, 0.975)}
    for n in ("stub", "v1", "v5"):
        for split in ("heldout", "tune", "all"):
            names = [c for c, v in pcs[n].items() if split == "all" or v["split"] == split]
            cs = [pcs[n][c] for c in names]
            res[f"wilson/{n}/{split}"] = {
                "handover_correct": wilson(sum(bool(c["right"] or c["quiet_ok"]) for c in cs), len(cs)),
                "right_of_should": wilson(sum(bool(c["right"]) for c in cs), sum(bool(c["should"]) for c in cs))}
    for n, modes in scen.items():
        for mode, outcomes in modes.items():
            res[f"wilson/scenarios/{n}/{mode}"] = wilson(sum(outcomes), len(outcomes))
            boots = [sum(rng.choice(outcomes) for _ in outcomes) / len(outcomes) for _ in range(N_BOOT)]
            res[f"scenarios/{n}/{mode}"] = {"cases": len(outcomes), "right": {
                "point": sum(outcomes) / len(outcomes), "lo": pct(boots, 0.025), "hi": pct(boots, 0.975)}}
    return res


def fig_bootstrap(bs: dict[str, Any]) -> None:
    metrics = [("handover_correct", "handover decision correct\n(right offer or rightly quiet)"),
               ("work_handed_over", "work handed over"), ("process_top1", "process top-1 (moments)"),
               ("gate_accuracy", "gate accuracy (moments)")]
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.8), sharey=False)
    for ax, (key, label) in zip(axes, metrics):
        for j, n in enumerate(("stub", "v1", "v5")):
            d = bs[f"{n}/heldout"][key]
            ax.errorbar([j], [d["point"]], yerr=[[max(0.0, d["point"] - d["lo"])], [max(0.0, d["hi"] - d["point"])]], fmt="o", ms=7,
                        color=COLOUR[n], ecolor=COLOUR[n], elinewidth=2.5, capsize=4)
            ax.text(j + 0.12, d["point"], f"{d['point']:.2f}\n[{d['lo']:.2f}, {d['hi']:.2f}]", fontsize=7, va="center")
            if key == "handover_correct":
                w = bs[f"wilson/{n}/heldout"][key]
                ax.plot([j - 0.18, j - 0.18], [w["lo"], w["hi"]], color="black", lw=1)
                ax.text(j - 0.22, w["lo"], f"{w['k']}/{w['n']}", fontsize=6, ha="right", va="bottom")
        ax.set_xticks([0, 1, 2], ["baseline", "v1", "v5"])
        ax.set_xlim(-0.4, 2.9)
        ax.set_ylim(0, 1.08)
        ax.set_title(label, fontsize=9)
    ax = axes[4]
    marks = {"verdict": ("o", "verdict only"), "live_none": ("s", "live, no steps"), "live_minimal": ("^", "live, minimal steps")}
    for j, n in enumerate(("stub", "v1", "v5")):
        for mi, (mode, (mk, lab)) in enumerate(marks.items()):
            key = f"wilson/scenarios/{n}/{mode}"
            if key not in bs:
                continue
            w = bs[key]
            x = j + (mi - 1) * 0.25
            ax.errorbar([x], [w["p"]], yerr=[[max(0.0, w["p"] - w["lo"])], [max(0.0, w["hi"] - w["p"])]], fmt=mk, ms=6,
                        color=COLOUR[n], elinewidth=1.5, capsize=3, label=lab if j == 2 else None)
            ax.text(x, w["hi"] + 0.01, f"{w['k']}", fontsize=6, ha="center", va="bottom")
    ax.legend(fontsize=6.5, loc="lower right")
    ax.set_xticks([0, 1, 2], ["baseline", "v1", "v5"])
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(0, 1.08)
    n_scen = next(iter(bs[k] for k in bs if k.startswith("wilson/scenarios/")))["n"]
    ax.set_title(f"outside scenarios right, Wilson 95%\n({n_scen} scenarios; number = how many right)", fontsize=9)
    fig.suptitle(f"Held-out (dev) results, 95% bootstrap over the 8 cases ({N_BOOT} resamples; coloured) and Wilson for case "
                 "counts (thin black). A perfect score gives a zero-width bootstrap: read the Wilson bar", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "bootstrap_heldout.png", dpi=DPI)
    plt.close(fig)



# ------------------------------------------------------------------ referee additions


def wilson(k: int, n: int, z: float = 1.959964) -> dict[str, float]:
    if n == 0:
        return {"k": k, "n": n, "p": float("nan"), "lo": float("nan"), "hi": float("nan")}
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"k": k, "n": n, "p": p, "lo": max(0.0, mid - half), "hi": min(1.0, mid + half)}


def label_rule(row: dict) -> int:
    """Structural rule: clear unless the case is 'none', or it is click 0 of a hard case."""
    return 0 if row["sop"] == "none" or (row["hard"] and row["k"] == 0) else 1


def confusion(pred: list[int], y: list[int]) -> dict[str, Any]:
    tp = sum(1 for a, b in zip(pred, y) if a and b)
    tn = sum(1 for a, b in zip(pred, y) if not a and not b)
    pos, neg = sum(y), len(y) - sum(y)
    return {"accuracy": wilson(tp + tn, len(y)), "sensitivity": wilson(tp, pos), "specificity": wilson(tn, neg)}


def gate_operating(rows: list[dict], runs: dict[str, dict]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for split in (*SPLITS, "all"):
        sel = [i for i, r in enumerate(rows) if split == "all" or r["split"] == split]
        y = [gate_label(rows[i]) for i in sel]
        res[f"always yes/{split}"] = confusion([1] * len(sel), y)
        res[f"label rule/{split}"] = confusion([label_rule(rows[i]) for i in sel], y)
        for n in ("stub", "v1", "v5"):
            ms = runs[n]["moments"]
            for tag, t in (("0.5", 0.5), ("fitted", runs[n]["thresholds"]["gate"])):
                res[f"{n}@{tag}/{split}"] = confusion([int(ms[i]["p_working"] >= t) for i in sel], y) | {"threshold": t}
    return res


def fig_gate_operating(go: dict[str, Any], runs: dict[str, dict]) -> None:
    entries = [("always yes", "always yes", "white"), ("label rule", "label rule", "#e5d8bd"),
               ("stub@fitted", f"baseline @ {runs['stub']['thresholds']['gate']}", GREY),
               ("v1@fitted", f"v1 @ {runs['v1']['thresholds']['gate']}", V1),
               ("v5@fitted", f"v5 @ {runs['v5']['thresholds']['gate']}", V5)]
    metrics = ("accuracy", "sensitivity", "specificity")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), sharey=True)
    for ax, split in zip(axes, (*SPLITS, "all")):
        w = 0.16
        for j, (key, label, col) in enumerate(entries):
            for i, m in enumerate(metrics):
                d = go[f"{key}/{split}"][m]
                x = i + (j - 2) * w
                ax.bar(x, d["p"], width=w * 0.92, color=col, edgecolor="#444444", lw=0.6, label=label if i == 0 else None)
                ax.errorbar([x], [d["p"]], yerr=[[max(0.0, d["p"] - d["lo"])], [max(0.0, d["hi"] - d["p"])]], color="black", lw=0.8, capsize=2)
                if m == "specificity":
                    ax.text(x, 0.02, f"{d['k']}/{d['n']}", rotation=90, fontsize=6, ha="center", va="bottom")
        pos = go[f"always yes/{split}"]["sensitivity"]["n"]
        neg = go[f"always yes/{split}"]["specificity"]["n"]
        ax.set_xticks(range(3), [f"accuracy\n(n={pos + neg})", f"sensitivity\n({pos} clear)", f"specificity\n({neg} not clear)"])
        ax.set_ylim(0, 1.12)
        ax.set_title(SPLIT_NAME[split] if split != "heldout" else "held-out (dev for wordings)")
        if split == "tune":
            fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=5, fontsize=8)
    axes[0].set_ylabel("share of moments, 95% Wilson interval")
    fig.suptitle("Gate at its operating threshold: v5 @ 0.9 is level with 'always yes' (tune 0.93 vs 0.94, held-out 0.96 vs 0.93, "
                 "intervals overlap)\nand below the two-line label rule (1.00). Its only edge is specificity, which rests on "
                 "12 not-clear moments (lower bound 0.76)", fontsize=10.5)
    fig.tight_layout(rect=(0, 0.07, 1, 0.9))
    fig.savefig(OUT / "gate_operating_point.png", dpi=DPI)
    plt.close(fig)


def case_counts(rows: list[dict]) -> dict[str, Any]:
    out = {}
    for case in sorted({r["case"] for r in rows}):
        rs = [r for r in rows if r["case"] == case]
        out[case] = {"split": rs[0]["split"], "sop": rs[0]["sop"], "hard": rs[0]["hard"], "moments": len(rs),
                     "process_moments": sum(process_scored(r) for r in rs),
                     "gate_clear": sum(r["clear"] for r in rs), "gate_not_clear": sum(not r["clear"] for r in rs)}
    return out


HIDE = {"hide-actions": "actions hidden", "hide-body": "email body hidden", "hide-attachment": "attachment hidden"}


def evidence_ablation(rows: list[dict], runs: dict[str, dict]) -> dict[str, Any] | None:
    found = {k: json.loads((ROOT / f"out/match_openai_{k}.json").read_text())
             for k in HIDE if (ROOT / f"out/match_openai_{k}.json").exists()}
    if not found:
        return None
    variants = {"full": runs["v5"]} | found
    table: dict[str, Any] = {}
    for name, d in variants.items():
        assert [(m["case"], m["k"]) for m in d["moments"]] == [(r["case"], r["k"]) for r in rows]
        th = d["thresholds"]["gate"]
        for split in SPLITS:
            sel = [i for i, r in enumerate(rows) if r["split"] == split]
            ps = [i for i in sel if process_scored(rows[i])]
            hm = d["handover"][split]
            table[f"{name}/{split}"] = {
                "process_top1": sum(d["moments"][i]["top"] == rows[i]["sop"] for i in ps) / len(ps),
                "gate_accuracy_0.5": sum((d["moments"][i]["p_working"] >= 0.5) == rows[i]["clear"] for i in sel) / len(sel),
                "gate_accuracy_at_threshold": sum((d["moments"][i]["p_working"] >= th) == rows[i]["clear"] for i in sel) / len(sel),
                "gate_threshold": th, "right": hm["right"], "wrong": hm["wrong"], "missed": hm["missed"],
                "should": hm["should_hand_over"], "share": hm["share"], "thresholds": d["thresholds"]}
    names = list(variants)
    cols = {"full": V5, "hide-actions": "#6baed6", "hide-body": "#a1d99b", "hide-attachment": "#fdae6b"}
    labels = {"full": "full screen (v5)"} | HIDE
    fig, axes = plt.subplots(2, 3, figsize=(13, 6.4))
    for r, split in enumerate(SPLITS):
        for c, (keys, label) in enumerate(((("process_top1",), "process top-1"),
                                           (("gate_accuracy_0.5", "gate_accuracy_at_threshold"),
                                            "gate accuracy: p >= 0.5 (solid), at 0.9 (hatched)"))):
            ax = axes[r, c]
            w = 0.8 / len(keys)
            for ki, key in enumerate(keys):
                vals = [table[f"{n}/{split}"][key] for n in names]
                xs = [i + (ki - (len(keys) - 1) / 2) * w for i in range(len(names))]
                bars = ax.bar(xs, vals, width=w * 0.95, color=[cols[n] for n in names], edgecolor="#555555", lw=0.4,
                              hatch="..." if ki == 1 else None, alpha=1.0 if ki == 0 else 0.7)
                for b, v in zip(bars, vals):
                    ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6.5)
            ax.set_xticks(range(len(names)), [labels[n] for n in names], fontsize=7.5, rotation=12)
            ax.set_ylim(0, 1.15)
            ax.set_title(f"{label}, {SPLIT_NAME[split]}")
        ax = axes[r, 2]
        right = [table[f"{n}/{split}"]["right"] for n in names]
        wrong = [table[f"{n}/{split}"]["wrong"] for n in names]
        missed = [table[f"{n}/{split}"]["missed"] for n in names]
        ax.bar(range(len(names)), right, color=[cols[n] for n in names], label="right")
        ax.bar(range(len(names)), wrong, bottom=right, color=RED, label="wrong")
        by_design = [n == "hide-attachment" for n in names]
        ax.bar(range(len(names)), [0 if d else m for m, d in zip(missed, by_design)],
               bottom=[a + b for a, b in zip(right, wrong)], color="white", edgecolor="#777777", hatch="///", label="missed")
        for i, d in enumerate(by_design):
            if d:
                ax.text(i, 0.3, "not possible\nby design\n(no attachment,\nno plan)", ha="center", va="bottom", fontsize=6.5,
                        color="#555555")
        ax.set_xticks(range(len(names)), [labels[n] for n in names], fontsize=7.5, rotation=12)
        ax.set_title(f"handovers of {table['full/' + split]['should']}, {SPLIT_NAME[split]}")
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.set_ylim(0, table["full/" + split]["should"] * 1.3)
        if r == 0:
            ax.legend(fontsize=7, ncol=3, loc="upper right")
    fig.suptitle("Evidence ablation (OpenAI v5, frozen settings, one run each):\nhiding the attachment drops tune process top-1 "
                 "1.00 to 0.84 and the gate 0.97 to 0.72; hiding the clicks or the email body changes nothing beyond noise",
                 fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "evidence_ablation.png", dpi=DPI)
    plt.close(fig)
    return table



# Headers that hold the insured customer, not the sales agent: mapping the Agent field to one of these is a wrong fill.
NOT_AGENT = {"policyholder name", "name", "insured name", "insured", "policyholder", "client name", "customer name"}


def field_fills(row: dict, mode: str = "live_none") -> tuple[int, int]:
    """(fields filled, wrong field fills) of an offered plan in one scenario row."""
    m = (row.get("modes") or {}).get(mode) or {}
    if m.get("outcome") != "offer":
        return 0, 0
    cols = m.get("columns") or {}
    wrong = sum(1 for f, h in cols.items() if f == "agent" and str(h).strip().lower() in NOT_AGENT)
    return len(cols), wrong


def column_absent(runs: dict[str, dict]) -> dict[str, Any] | None:
    files = {"before": "scenarios_openai_v5.json", "after": "scenarios_openai_v5_absent.json"}
    desk = {"before": "match_openai_v5.json", "after": "match_openai_absent.json"}
    if not all((ROOT / "out" / f).exists() for f in (*files.values(), *desk.values())):
        return None
    res: dict[str, Any] = {}
    for tag, f in files.items():
        d = json.loads((ROOT / "out" / f).read_text())
        rows = d["rows"]
        mode = "live_none"
        fills = [field_fills(r, mode) for r in rows]
        res[f"scenarios/{tag}"] = {
            "file": f, "mode": mode, "scenarios": len(rows),
            "right": sum(bool(r["modes"][mode]["right"]) for r in rows),
            "right_offers": sum(1 for r in rows if r["modes"][mode]["outcome"] == "offer" and r["modes"][mode]["right"]),
            "wrong_offers": sum(1 for r in rows if r["modes"][mode]["outcome"] == "offer" and not r["modes"][mode]["right"]),
            "asks": sum(1 for r in rows if r["modes"][mode]["outcome"] == "ask"),
            "fields_filled": sum(a for a, _ in fills), "wrong_field_fills": sum(b for _, b in fills),
            "wrong_fill_ids": [r["id"] for r, (_, b) in zip(rows, fills) if b],
            "ask_ids": [r["id"] for r in rows if r["modes"][mode]["outcome"] == "ask"]}
    for tag, f in desk.items():
        d = json.loads((ROOT / "out" / f).read_text())
        for split in SPLITS:
            pm, hm = d["probabilities"][split], d["handover"][split]
            res[f"desk/{tag}/{split}"] = {"column_top1": pm["column"]["top1"], "column_n": pm["column"]["n"],
                                          "column_unseen_top1": pm["column (unseen header)"]["top1"],
                                          "right": hm["right"], "wrong": hm["wrong"], "missed": hm["missed"],
                                          "asks": hm["questions"], "share": hm["share"]}
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.4), gridspec_kw={"width_ratios": [1.1, 1]})
    ax = axes[0]
    keys = [("right_offers", "right offers"), ("wrong_field_fills", "wrong field fills"), ("asks", "asks"),
            ("right", "strict live score (of 11)")]
    for j, (tag, col, lab) in enumerate((("before", V1, "v5, column must be one of the file's"),
                                         ("after", V5, "v5 + 'none of these columns'"))):
        vals = [res[f"scenarios/{tag}"][k] for k, _ in keys]
        xs = [i + (j - 0.5) * 0.38 for i in range(len(keys))]
        bars = ax.bar(xs, vals, width=0.36, color=col, label=lab)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.1, str(v), ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(keys)), [k[1] for k in keys])
    ax.set_ylim(0, 11.5)
    ax.set_ylabel("count, 11 outside scenarios (live path)")
    ax.legend(fontsize=7.5, loc="upper left")
    ax.set_title("outside scenarios: wrong fills 3 to 0, bought with 3 more asks")
    ax = axes[1]
    labels = ["column top-1\ntune", "column top-1\nheld-out", "asks\ntune", "asks\nheld-out", "handovers right\ntune",
              "handovers right\nheld-out"]
    for j, (tag, col) in enumerate((("before", V1), ("after", V5))):
        vals = [res[f"desk/{tag}/tune"]["column_top1"], res[f"desk/{tag}/heldout"]["column_top1"],
                res[f"desk/{tag}/tune"]["asks"], res[f"desk/{tag}/heldout"]["asks"],
                res[f"desk/{tag}/tune"]["right"], res[f"desk/{tag}/heldout"]["right"]]
        xs = [i + (j - 0.5) * 0.38 for i in range(len(vals))]
        for x, v, i in zip(xs, vals, range(len(vals))):
            ax.bar(x, v / (1 if i < 2 else 10), width=0.36, color=col)
            ax.text(x, v / (1 if i < 2 else 10) + 0.02, f"{v:.3f}" if i < 2 else str(v), ha="center", va="bottom", fontsize=7)
    ax.set_xticks(range(len(labels)), labels, fontsize=7.5)
    ax.set_ylim(0, 1.25)
    ax.set_yticks([])
    ax.set_title("desk (frozen v5 settings): almost no cost\n(column top-1 as share; asks and handovers as counts, bars scaled /10)",
                 fontsize=9)
    fig.suptitle("'None of these columns' as a column answer: a trade of right offers for asks, with no wrong field fill left",
                 fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(OUT / "column_absent_tradeoff.png", dpi=DPI)
    plt.close(fig)
    return res


# ------------------------------------------------------------------ fresh split (24 new cases, frozen settings)

FRESH = {"stub": "match_stub_fresh.json", "v1": "match_openai_fresh_v1.json", "v5": "match_openai_fresh_v5.json"}


def load_fresh() -> dict[str, dict] | None:
    if not all((ROOT / "out" / f).exists() for f in FRESH.values()):
        return None
    return {n: json.loads((ROOT / "out" / f).read_text()) for n, f in FRESH.items()}


def split_cases(name: str, split: str, rows: list[dict], runs: dict[str, dict], fresh: dict[str, dict] | None) -> dict[str, dict]:
    """Per case: moment counts for process and gate (at 0.5 and at the operating threshold) and the handover outcome."""
    if split == "fresh":
        data = fresh[name]
        labels = [{"case": m["case"], "sop": m["sop"], "clear": m["clear"]} for m in data["moments"]]
        moments, hruns, th = data["moments"], data["handover"]["fresh"]["runs"], data["thresholds"]["gate"]
    else:
        data = runs[name]
        idx = [i for i, r in enumerate(rows) if r["split"] == split]
        labels = [rows[i] for i in idx]
        moments = [data["moments"][i] for i in idx]
        hruns, th = data["handover"][split]["runs"], data["thresholds"]["gate"]
    out: dict[str, dict] = {}
    for lab, m in zip(labels, moments):
        c = out.setdefault(lab["case"], {"proc_n": 0, "proc_ok": 0, "gate_n": 0, "gate_ok": 0, "gate_ok_th": 0, "yes_ok": 0})
        c["gate_n"] += 1
        c["gate_ok"] += int((m["p_working"] >= 0.5) == lab["clear"])
        c["gate_ok_th"] += int((m["p_working"] >= th) == lab["clear"])
        c["yes_ok"] += int(bool(lab["clear"]))
        if lab["sop"] != "none" and lab["clear"]:
            c["proc_n"] += 1
            c["proc_ok"] += int(m["top"] == lab["sop"])
    for r in hruns:
        out[r["case"]] |= {"should": r["should"], "right": r["right"], "wrong": r["wrong"], "share": r["share"],
                           "quiet_ok": (not r["should"]) and r["offer_at"] is None}
    return out


def split_stats(cs: list[dict]) -> dict[str, float]:
    base = stats([c | {"gate_ok": c["gate_ok"]} for c in cs])
    gn = sum(c["gate_n"] for c in cs)
    return base | {"gate_accuracy_at_threshold": sum(c["gate_ok_th"] for c in cs) / gn,
                   "always_yes": sum(c["yes_ok"] for c in cs) / gn}


def headline(rows: list[dict], runs: dict[str, dict], fresh: dict[str, dict]) -> dict[str, Any]:
    rng = random.Random(SEED + 1)
    res: dict[str, Any] = {}
    splits = ("tune", "heldout", "fresh")
    for split in splits:
        per = {n: split_cases(n, split, rows, runs, fresh) for n in ("stub", "v1", "v5")}
        names = sorted(per["v5"])
        draws = [[rng.choice(names) for _ in names] for _ in range(N_BOOT)]
        for n in ("stub", "v1", "v5"):
            point = split_stats([per[n][c] for c in names])
            boots = [split_stats([per[n][c] for c in d]) for d in draws]
            cs = [per[n][c] for c in names]
            res[f"{n}/{split}"] = {"cases": len(names), "moments": sum(c["gate_n"] for c in cs),
                                   "process_moments": sum(c["proc_n"] for c in cs),
                                   "right": sum(bool(c["right"]) for c in cs), "wrong": sum(bool(c["wrong"]) for c in cs),
                                   "should": sum(bool(c["should"]) for c in cs),
                                   "right_of_should_wilson": wilson(sum(bool(c["right"]) for c in cs), sum(bool(c["should"]) for c in cs)),
                                   **{k: {"point": point[k], "lo": pct([b[k] for b in boots], 0.025),
                                          "hi": pct([b[k] for b in boots], 0.975)} for k in point}}
        for k in ("gate_accuracy_at_threshold", "work_handed_over", "right_of_should"):
            diffs = [split_stats([per["v5"][c] for c in d])[k] - split_stats([per["v1"][c] for c in d])[k] for d in draws]
            res[f"v5_minus_v1/{split}/{k}"] = {"point": split_stats([per["v5"][c] for c in names])[k]
                                               - split_stats([per["v1"][c] for c in names])[k],
                                               "lo": pct(diffs, 0.025), "hi": pct(diffs, 0.975)}
    metrics = [("process_top1", "process top-1 (moments)"), ("right_of_should", "handovers right, of those that should happen"),
               ("work_handed_over", "work handed over"), ("gate_accuracy_at_threshold", "gate accuracy at operating threshold")]
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.6))
    sname = {"tune": "tune", "heldout": "dev\n(held-out)", "fresh": "fresh\n(never tuned)"}
    for ax, (key, label) in zip(axes, metrics):
        for j, n in enumerate(("stub", "v1", "v5")):
            for i, split in enumerate(splits):
                d = res[f"{n}/{split}"][key]
                x = i + (j - 1) * 0.24
                ax.errorbar([x], [d["point"]], yerr=[[max(0.0, d["point"] - d["lo"])], [max(0.0, d["hi"] - d["point"])]],
                            fmt="o", ms=6, color=COLOUR[n], elinewidth=2, capsize=3,
                            label=LABEL[n] if (i == 0 and key == "process_top1") else None)
                if key == "right_of_should":
                    e = res[f"{n}/{split}"]
                    ax.text(x, 0.02, f"{e['right']}/{e['should']}" + (f"\n{e['wrong']} wrong" if e["wrong"] else ""),
                            fontsize=6, ha="center", va="bottom", rotation=90)
        if key == "gate_accuracy_at_threshold":
            for i, split in enumerate(splits):
                ay = res[f"v5/{split}"]["always_yes"]["point"]
                ax.plot([i - 0.4, i + 0.4], [ay, ay], color="black", lw=1, ls="--",
                        label="'always yes'" if i == 0 else None)
            ax.legend(fontsize=7, loc="lower right")
        ax.set_xticks(range(3), [sname[s] for s in splits])
        ax.set_ylim(0, 1.06)
        ax.set_title(label, fontsize=9)
    axes[0].legend(fontsize=7.5, loc="lower left")
    fig.suptitle("Fresh cases (24, new style, frozen settings): the keyword baseline falls from 0.96 to 0.69 process top-1, the model stays "
                 "at 1.00;\nv1 and v5 cannot be told apart on handovers. 95% bootstrap over cases (2000 resamples)", fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(OUT / "headline_splits.png", dpi=DPI)
    plt.close(fig)
    return res


def fresh_calibration(fresh: dict[str, dict]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for n, d in fresh.items():
        ms = d["moments"]
        res[f"{n}/fresh/gate"] = reliability([m["p_working"] for m in ms], [int(bool(m["clear"])) for m in ms])
        ps = [m for m in ms if m["sop"] != "none" and m["clear"]]
        res[f"{n}/fresh/process"] = reliability([m["p_top"] for m in ps], [int(m["top"] == m["sop"]) for m in ps])
        y = [int(bool(m["clear"])) for m in ms]
        res[f"{n}/fresh/gate_operating"] = confusion([int(m["p_working"] >= d["thresholds"]["gate"]) for m in ms], y) | {
            "threshold": d["thresholds"]["gate"]}
        res[f"{n}/fresh/gate_0.5"] = confusion([int(m["p_working"] >= 0.5) for m in ms], y)
    ms = fresh["v5"]["moments"]
    y = [int(bool(m["clear"])) for m in ms]
    res["always yes/fresh"] = confusion([1] * len(ms), y)
    return res


# ------------------------------------------------------------------ main


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, cases, runs = load_all()
    summary: dict[str, Any] = {"moments": len(rows), "cases": len({r["case"] for r in rows}),
                               "cases_by_split": {s: len({r["case"] for r in rows if r["split"] == s}) for s in SPLITS},
                               "not_clear_moments": sum(not r["clear"] for r in rows),
                               "thresholds": {n: runs[n]["thresholds"] for n in FILES},
                               "pool": {n: {k: runs[n]["pool"][k] for k in ("a", "b")} for n in FILES}}

    cal = calibration_data(rows, runs)
    fresh = load_fresh()
    if fresh:
        fc = fresh_calibration(fresh)
        cal |= {k: v for k, v in fc.items() if k.endswith("/gate") or k.endswith("/process")}
        summary["fresh_gate"] = {k: v for k, v in fc.items() if "gate_" in k or k.startswith("always")}
        summary["headline"] = headline(rows, runs, fresh)
        summary["fresh_wrong_and_missed"] = {
            n: {"wrong": [(r["case"], r["offered"], r["offer_at"]) for r in d["handover"]["fresh"]["runs"] if r["wrong"]],
                "missed": [r["case"] for r in d["handover"]["fresh"]["runs"] if r["should"] and r["offer_at"] is None]}
            for n, d in fresh.items()}
    fig_reliability(cal)
    summary["calibration"] = {k: {kk: vv for kk, vv in v.items() if kk != "bins"} | {"bins": v["bins"]} for k, v in cal.items()}

    summary["belief_offers"] = fig_belief(rows, runs)

    sw = sweep_data(rows, cases, runs)
    fig_sweep(sw, runs, "gate")
    fig_sweep(sw, runs, "include")
    surface = fig_grid(sw, runs)
    summary["sweep"] = {"validation": sw["validation"], "gate": sw["gate"], "include": sw["include"], "grid_v5": sw["grid_v5"], "surface_facts": surface}
    # The code's own fit sweep on tune (eval/fitted_desk_openai_v5.json) as a cross-check of the replay.
    fitted = json.loads((ROOT / "eval/fitted_desk_openai_v5.json").read_text())["sweep"]
    mine = {(p["gate"], 0.9): p for p in sw["gate"]["v5"] if p["split"] == "tune"}
    summary["sweep"]["cross_check_fit_sweep_v5_tune"] = [
        {"gate": f["gate"], "fit": [f["right"], f["wrong"], f["missed"]],
         "replay": [mine[(f["gate"], 0.9)]["right"], mine[(f["gate"], 0.9)]["wrong"], mine[(f["gate"], 0.9)]["missed"]]}
        for f in fitted if f["include"] == 0.9 and (f["gate"], 0.9) in mine]

    go = gate_operating(rows, runs)
    fig_gate_operating(go, runs)
    summary["gate_operating"] = go
    summary["case_counts"] = case_counts(rows)
    ev = evidence_ablation(rows, runs)
    summary["evidence_ablation"] = ev if ev is not None else "no out/match_openai_hide-*.json yet"
    ca = column_absent(runs)
    summary["column_absent"] = ca if ca is not None else "absent-column result files not found"
    summary["ablation"] = fig_ablation(runs)
    summary["wording"] = fig_wording(rows, runs)

    sfiles = {"stub": "scenarios_stub.json", "v1": "scenarios_openai_v1.json", "v5": "scenarios_openai_v5.json"}
    if not (ROOT / "out" / sfiles["v5"]).exists():
        sfiles["v5"] = "scenarios_openai.json"
    sdata = {n: json.loads((ROOT / "out" / f).read_text()) for n, f in sfiles.items() if (ROOT / "out" / f).exists()}
    scen = {}
    for n, d in sdata.items():
        if "modes" in d["rows"][0]:
            scen[n] = {m: [int(bool(r["modes"][m]["right"])) for r in d["rows"]] for m in d["rows"][0]["modes"]}
        else:
            scen[n] = {"live_none": [int(bool(r["right"])) for r in d["rows"]]}
    bs = bootstrap(rows, runs, scen)
    fig_bootstrap(bs)
    summary["bootstrap"] = bs
    summary["scenarios"] = {n: {"file": sfiles[n], "wording": d.get("wording"), "headline_mode": d.get("mode"),
                                "totals": d.get("totals"), "right": d["right"], "total": d["total"],
                                "rows": [{k: r[k] for k in ("id", "expected", "tier", "top", "p_top", "p_working", "reason")}
                                         | {"right_by_mode": {m: v["right"] for m, v in (r.get("modes") or {}).items()}}
                                         for r in d["rows"]]}
                            for n, d in sdata.items()}
    summary["scenarios"]["v1_old_count"] = "6 of 10 on the earlier 10-scenario set (README history), not recomputable"
    summary["not_computable"] = {
        "order_averaging": "only the order-averaged judge output reaches the match files (and only p_top, p_true); "
                           "the two orders were never stored separately",
        "prior_vs_judge_weight_surface": "repool needs the raw judge distribution (Decision.jev) and the prior for "
                                         "every option; the match files keep only the pooled p_true and p_top, so only "
                                         "the three points of the ablation block exist",
        "process_brier_recomputed": "needs the full process distribution; the stored Brier from the match files is reported",
        "threshold_sweep_for_baseline": "the baseline's column answers were not stored and are not all right "
                                        "(unseen headers 0.67 to 0.69 top-1), so its handovers cannot be replayed",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float) + "\n")
    print(f"wrote figures and summary.json to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
