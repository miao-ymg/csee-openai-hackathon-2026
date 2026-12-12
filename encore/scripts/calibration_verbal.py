"""Log-probabilities against a written confidence on the fresh and sealed moments, from saved runs.

Reads out/verbal_vs_logprob_{fresh,sealed}.json (scripts/verbal_vs_logprob.py) and writes
out/calibration_verbal.{json,txt} and out/figures/calibration_verbal_vs_logprob.png.
Bootstrap intervals resample cases, not moments, since the moments of one case hang together.

    python3 scripts/calibration_verbal.py
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calibration_elsa import auroc, bins_of, brier, ece  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
B, SEED = 2000, 7
METHODS = {"logprob": ("log-probabilities", "#08519c"), "verbal": ("written number", "#d95f02")}
LEVELS = {"raw": "before pooling (the bare confidence)", "final": "after pooling (what the desk uses)"}
SAT = 0.999

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False})


def metrics(ms: list[dict], method: str, level: str) -> dict:
    key_top, key_p = ("raw_top", "raw_p_top") if level == "raw" else ("top", "p_top")
    p = [m[method][key_p] for m in ms]
    y = [int(m[method][key_top] == m["sop"]) for m in ms]
    return {"n": len(p), "right": sum(y), "top1": sum(y) / len(y), "ece": ece(p, y), "brier": brier(p, y),
            "auroc": auroc(p, y), "saturated": sum(v >= SAT for v in p) / len(p), "mean_p": sum(p) / len(p),
            "bins": bins_of(p, y)}


def analyse(split: str) -> dict:
    data = json.loads((ROOT / f"out/verbal_vs_logprob_{split}.json").read_text())
    every = [m for m in data["moments"] if "error" not in m["verbal"]]
    failed = len(data["moments"]) - len(every)
    scored = [m for m in every if m["scored"]]
    cases = sorted({m["case"] for m in scored})
    by_case = {c: [m for m in scored if m["case"] == c] for c in cases}
    rng = random.Random(SEED)
    samples = [[m for c in (rng.choice(cases) for _ in cases) for m in by_case[c]] for _ in range(B)]
    res = {"split": split, "moments": len(data["moments"]), "failed": failed, "scored": len(scored),
           "cases": len(cases), "levels": {}}
    for level in LEVELS:
        res["levels"][level] = {}
        for method in METHODS:
            point = metrics(scored, method, level)
            boots = [metrics(s, method, level) for s in samples]
            for k in ("top1", "ece", "brier", "auroc", "saturated"):
                vals = sorted(b[k] for b in boots if b[k] == b[k])
                point[k + "_ci"] = [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]] if vals else None
            res["levels"][level][method] = point
    # Offers at the frozen gate and include threshold, with the same (log-probability) gate for both.
    res["offers"] = {}
    for method in METHODS:
        off = [m for m in every if m[method]["verdict"] == "offer"]
        res["offers"][method] = {"offers": len(off), "right": sum(m[method]["top"] == m["sop"] for m in off),
                                 "wrong_process": sum(m[method]["top"] != m["sop"] and m["sop"] != "none" for m in off),
                                 "on_none": sum(m["sop"] == "none" for m in off),
                                 "cases_offered_right": len({m["case"] for m in off if m[method]["top"] == m["sop"]})}
    written = [w for m in every for w in m["verbal"]["written"]]
    res["written_values"] = sorted({w["confidence"] for w in written if w["confidence"] is not None})
    res["written_unreadable"] = sum(w["confidence"] is None for w in written)
    def disagree(m: dict) -> bool:  # forward letter i and reversed letter j name one process when i + j == 5 (6 options)
        w = {x["question"]: x["letter"] for x in m["verbal"]["written"]}
        f, b = w.get("process"), w.get("process::rev")
        return bool(f and b) and (ord(f) - 65) + (ord(b) - 65) != 5
    res["order_disagreement"] = sum(disagree(m) for m in scored)
    return res


def fmt(x: float, ci: list | None) -> str:
    return f"{x:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else f"{x:.2f}"


def main() -> None:
    results = [analyse(s) for s in ("fresh", "sealed")]
    lines = []
    for r in results:
        lines.append(f"{r['split']}: {r['moments']} moments ({r['failed']} verbal calls failed), "
                     f"{r['scored']} scored moments in {r['cases']} cases; case bootstrap {B}")
        for level, text in LEVELS.items():
            lines.append(f"  {text}")
            for method, (label, _) in METHODS.items():
                m = r["levels"][level][method]
                lines.append(f"    {label}: top-1 {m['right']}/{m['n']} {fmt(m['top1'], m['top1_ci'])}, "
                             f"ECE {fmt(m['ece'], m['ece_ci'])}, Brier {fmt(m['brier'], m['brier_ci'])}, "
                             f"AUROC right vs wrong {fmt(m['auroc'], m['auroc_ci'])}, "
                             f"at >= {SAT} {fmt(m['saturated'], m['saturated_ci'])}, mean p {m['mean_p']:.3f}")
        for method, (label, _) in METHODS.items():
            o = r["offers"][method]
            lines.append(f"  offers at the frozen gate, {label}: {o['offers']} offers, {o['right']} right process, "
                         f"{o['wrong_process']} wrong process, {o['on_none']} where no process applies; "
                         f"cases with a right offer {o['cases_offered_right']}")
        lines.append(f"  written values seen: {r['written_values']}; unreadable answers {r['written_unreadable']}; "
                     f"scored moments where the two orders name different processes {r['order_disagreement']}/{r['scored']}")
        lines.append("")
    text = "\n".join(lines)
    print(text)
    (ROOT / "out/calibration_verbal.txt").write_text(text + "\n")
    (ROOT / "out/calibration_verbal.json").write_text(json.dumps(results, indent=1) + "\n")

    fig, axes = plt.subplots(2, 2, figsize=(9, 8))
    for row, r in zip(axes, results):
        for ax, level in zip(row, LEVELS):
            ax.plot([0, 1], [0, 1], color="#bbbbbb", ls="--", lw=0.8)
            for method, (label, colour) in METHODS.items():
                m = r["levels"][level][method]
                xs = [b["mean_p"] for b in m["bins"]]
                ys = [b["freq"] for b in m["bins"]]
                ax.plot(xs, ys, "-o", color=colour, ms=4,
                        label=f"{label}: ECE {m['ece']:.2f}, AUROC "
                        + (f"{m['auroc']:.2f}" if m["auroc"] == m["auroc"] else "n/a (no errors)")
                        + f", {m['saturated']:.0%} at >=0.999")
                for b in m["bins"]:
                    ax.annotate(str(b["n"]), (b["mean_p"], b["freq"]), textcoords="offset points",
                                xytext=(0, 6 if method == "logprob" else -11), ha="center", fontsize=6.5, color=colour)
            ax.set_title(f"{r['split']} ({r['scored']} moments, {r['cases']} cases), {LEVELS[level]}", fontsize=8.5)
            ax.set_xlim(0, 1.02)
            ax.set_ylim(-0.05, 1.08)
            ax.set_xlabel("claimed P(top process)")
            ax.set_ylabel("fraction where the top process is right")
            ax.legend(fontsize=6.5, loc="lower right")
    fig.suptitle("Same model, state, corpus and moments: log-probabilities vs a written confidence\n"
                 "(points: bins of 0.1, numbers: moments per bin)", fontsize=10)
    fig.tight_layout()
    fig.savefig(ROOT / "out/figures/calibration_verbal_vs_logprob.png", dpi=160)
    print("wrote out/calibration_verbal.{json,txt} and out/figures/calibration_verbal_vs_logprob.png")


if __name__ == "__main__":
    main()
