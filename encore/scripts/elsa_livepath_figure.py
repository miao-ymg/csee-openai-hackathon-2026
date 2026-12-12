"""Before and after bars for the live path on Elsa's dev and test halves, from out/elsa_livepath.json.

    uv run python scripts/elsa_livepath.py && python3 scripts/elsa_livepath_figure.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KINDS = [("offer_right", "right offer", "#1a9850"), ("offer_wrong", "wrong offer", "#d73027"),
         ("ask", "ask", "#fdae61"), ("quiet", "quiet", "#bdbdbd")]

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})


def main() -> None:
    res = json.loads((ROOT / "out/elsa_livepath.json").read_text())
    bars = [(k, label) for k, label in (("dev_before", "dev, before"), ("dev_after", "dev, after"),
                                         ("test_before", "test, before"), ("test_after", "test, after")) if k in res]
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.6), sharey=False)
    for ax, tiers, title in ((axes[0], ("high",), "tier high (an offer is expected)"),
                             (axes[1], ("ambiguous", "none"), "tiers ambiguous and none (no offer expected)")):
        for x, (key, label) in enumerate(bars):
            bottom = 0
            for kind, name, colour in KINDS:
                v = sum(res[key]["by_tier"][t][kind] for t in tiers)
                ax.bar(x, v, bottom=bottom, color=colour, label=name if x == 0 else None, width=0.6)
                if v:
                    ax.text(x, bottom + v / 2, str(v), ha="center", va="center", fontsize=8)
                bottom += v
        ax.set_xticks(range(len(bars)), [label for _, label in bars])
        ax.set_title(title)
        ax.set_ylabel("scenarios")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=8)
    fig.suptitle("Live desk path on Elsa's scenarios, before and after the fixes (test scored once)", fontsize=10)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(ROOT / "out/figures/calibration_livepath_fix.png", dpi=160)


if __name__ == "__main__":
    main()
