"""Charts for the showcase README. Numbers are copied from encore/README.md and
encore/docs/improvement_log.md (scored runs); chart 4 reads encore/out/calibration_elsa110.json. Nothing is recomputed.

    python3 docs/showcase/make_charts.py
"""
from pathlib import Path

import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b3b3b3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK})


def bars(ax, labels, series, xmax, fmt, title):
    """Grouped horizontal bars; series = [(name, colour, values)]. Labels sit at the bar ends."""
    n = len(series)
    h = 0.78 / n
    for i, (name, colour, values) in enumerate(series):
        ys = [k + (i - (n - 1) / 2) * h for k in range(len(labels))]
        ax.barh(ys, values, height=h - 0.06, color=colour, label=name, zorder=2)
        for y, v in zip(ys, values):
            ax.text(v + xmax * 0.012, y, fmt(v), va="center", ha="left", fontsize=12, color=INK)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, xmax * 1.12)
    ax.grid(axis="x", color=GRID, zorder=0)
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.set_title(title, loc="left", fontsize=14, color=INK, pad=12, fontweight="bold")


# 1. Right process at the first guess, per judged moment, on three sets of growing difficulty.
fig, ax = plt.subplots(figsize=(11, 4.6), dpi=160)
labels = ["8 dev cases\n(seen while tuning)", "24 fresh cases\n(new carriers, look-alike subjects)",
          "20 sealed hard cases\n(scored once, at the end)"]
bars(ax, labels, [("Keyword baseline", GRAY, [0.96, 0.69, 0.57]), ("Encore (OpenAI judge)", BLUE, [0.99, 1.00, 0.97])],
     1.0, lambda v: f"{v:.0%}", "Which process is the clerk in? Share of moments named right")
ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"])
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=12)
ax.set_title("Which process is the clerk in? Share of moments named right", loc="left", fontsize=14,
             color=INK, pad=34, fontweight="bold")
fig.tight_layout()
fig.savefig(OUT / "chart-process.png", facecolor="white")

# 2. The sealed set before and after the Langfuse improvement loop.
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9), dpi=160, sharey=True)
names = ["Keyword baseline", "Encore before the loop", "Encore after the loop"]
for ax, vals, title, xmax in ((a1, [3, 8, 10], "Right handovers (of 13 due)\nmore is better", 13),
                              (a2, [8, 7, 5], "Wrong handovers\nfewer is better", 13)):
    ax.barh(range(3), vals, color=[GRAY, ORANGE, BLUE], height=0.62, zorder=2)
    for y, v in enumerate(vals):
        ax.text(v + 0.2, y, str(v), va="center", fontsize=13, color=INK, fontweight="bold" if y == 2 else "normal")
    ax.set_xlim(0, xmax * 1.1)
    ax.set_yticks(range(3), names)
    ax.set_xticks(range(0, 14, 2))
    ax.grid(axis="x", color=GRID, zorder=0)
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.set_title(title, loc="left", fontsize=13, color=INK, pad=10, fontweight="bold")
a1.invert_yaxis()  # once: the axes share y
fig.suptitle("20 sealed hard cases, written before the improvement loop and never looked at until the end",
             x=0.01, ha="left", fontsize=12, color=INK2, y=0.995)
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(OUT / "chart-sealed.png", facecolor="white")
print("ok")

# 3. Calibration error of the yes/no gate ("is it clear which process?"), lower is better.
#    Numbers from encore/README.md, "Are the probabilities honest?".
fig, ax = plt.subplots(figsize=(11, 4.3), dpi=160)
labels = ["13 tuning cases", "8 dev cases", "24 fresh cases"]
bars(ax, labels, [("Keyword baseline", GRAY, [0.391, 0.279, 0.407]),
                  ("OpenAI judge, first wording", ORANGE, [0.240, 0.149, 0.312]),
                  ("OpenAI judge, wording written from the traces", BLUE, [0.030, 0.015, 0.032])],
     0.45, lambda v: f"{v:.3f}", "Gate calibration error: the gap between stated confidence and how often it is right")
ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4])
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=11)
ax.set_title("Gate calibration error, lower is better", loc="left", fontsize=14, color=INK, pad=34, fontweight="bold")
fig.tight_layout()
fig.savefig(OUT / "chart-calibration.png", facecolor="white")
print("ok calibration")


# 4. Encore's confidence on Elsa's 110 scenarios, grouped by the tier she expected.
#    Per-scenario values from encore/out/calibration_elsa110.json (written by encore/scripts/calibration_elsa.py).
import json, random
ROOT = Path(__file__).resolve().parents[2]
rows = json.loads((ROOT / "encore/out/calibration_elsa110.json").read_text())["methods"]["encore"]["per_scenario"]
fig, ax = plt.subplots(figsize=(11, 4.8), dpi=160)
rng = random.Random(7)
tiers = [("high", "clear, should be handed over", BLUE), ("ambiguous", "two processes could fit", ORANGE),
         ("none", "nothing to do", GRAY)]
for k, (t, desc, colour) in enumerate(tiers):
    vals = [r["score"] for r in rows if r["tier"] == t]
    xs = [k + rng.uniform(-0.3, 0.3) for _ in vals]
    ax.scatter(xs, vals, s=34, color=colour, edgecolor="white", linewidth=0.8, zorder=3)
    above = sum(v >= 0.9 for v in vals)
    ax.text(k, 1.13, f"{above} of {len(vals)} above the line", ha="center", fontsize=12, color=INK, fontweight="bold")
ax.axhline(0.9, color=INK, lw=1.2, ls=(0, (4, 3)), zorder=2)
ax.text(2.48, 0.92, "offers only above 0.9", ha="right", va="bottom", fontsize=11, color=INK)
ax.set_xticks(range(3), [f"{t} ({sum(r['tier'] == t for r in rows)})\n{desc}" for t, desc, _ in tiers])
ax.set_xlim(-0.55, 2.55)
ax.set_ylim(-0.04, 1.22)
ax.set_yticks([0, 0.25, 0.5, 0.75, 0.9, 1.0])
ax.set_ylabel("confidence Encore claimed", fontsize=12, color=INK)
ax.grid(axis="y", color=GRID, zorder=0)
ax.tick_params(length=0, labelsize=11)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.set_title("Confidence on 110 cases a teammate wrote, grouped by what she expected", loc="left",
             fontsize=14, color=INK, pad=14, fontweight="bold")
fig.tight_layout()
fig.savefig(OUT / "chart-tiers.png", facecolor="white")
print("ok tiers")
