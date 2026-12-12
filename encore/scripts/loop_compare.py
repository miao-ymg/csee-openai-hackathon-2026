"""Compare runs of the improvement loop on every split, from their stored match files. No model call.

    uv run python scripts/loop_compare.py L0 L1 L2        # reads out/match_openai_<tag>.json
    uv run python scripts/loop_compare.py L0 L1 --json    # also writes out/loop_compare.json

For each run and split: handovers right / wrong / missed of those that should happen, questions
asked, work handed over, process top-1, moments with the wrong process on top, gate accuracy at 0.5
and at the operating gate, and column top-1. The decisions are rebuilt from the stored probabilities
and replayed through the code's own policy (`matcheval.handover_metrics`), so the numbers are the
same as in the run's own report.

It also refits the two thresholds on the tune split only (the same grid and tie rule as
`matcheval.fit`, pooling weights unchanged), to show whether a change moves the fitted setting.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from encore import matcheval, matcher  # noqa: E402
from encore.judge import top_and_margin  # noqa: E402
from encore.policy import Thresholds  # noqa: E402
from encore.schema import Decision  # noqa: E402


def rebuild(tag: str, judge: str = "openai") -> tuple[dict, list[dict], list[dict]]:
    data = json.loads((ROOT / f"out/match_{judge}_{tag}.json").read_text())
    rows_by_key = {(r["case"], r["k"]): r for r in matcheval.load()}
    rows, judged = [], []
    for m in data["moments"]:
        decisions = {}
        for key, dist in m["probabilities"].items():
            top, p_top, margin = top_and_margin(dist)
            decisions[key] = Decision(question_id=key, probabilities=dist, top=top, p_top=p_top, margin=margin)
        rows.append(rows_by_key[(m["case"], m["k"])])
        judged.append(decisions)
    return data, rows, judged


def refit(rows: list[dict], judged: list[dict]) -> tuple[float, float, float]:
    best, best_key = None, None
    for gate in (0.5, 0.6, 0.7, 0.8, 0.9):
        for include in (0.5, 0.6, 0.7, 0.8, 0.9):
            th = Thresholds(gate=gate, include=include, exclude=0.3)
            m = matcheval.handover_metrics(rows, judged, th, "tune")
            key = (m["utility"], gate + include)
            if best_key is None or key > best_key:
                best, best_key = (gate, include, m["utility"]), key
    return best


def summarise(tag: str) -> dict:
    data, rows, judged = rebuild(tag)
    th = Thresholds(**data["thresholds"])
    out = {"tag": tag, "wording": data.get("wording"), "gate_prompt": data.get("gate_prompt"),
           "second_look": data.get("second_look"), "thresholds": data["thresholds"], "splits": {}}
    for split in matcheval.splits_in(rows):
        hm = matcheval.handover_metrics(rows, judged, th, split)
        pm = matcheval.probability_metrics(rows, judged, split)
        gm = matcheval.gate_metrics(rows, judged, th, split)
        wrong_process = sum(1 for r, d in zip(rows, judged) if r["split"] == split and r["sop"] != "none"
                            and r["clear"] and d[matcher.PROCESS].top != r["sop"])
        cols = [pm[k] for k in ("column", "column (unseen header)") if k in pm]
        col_n = sum(c["n"] for c in cols)
        out["splits"][split] = {
            "cases": hm["traces"], "moments": gm["n"], "should": hm["should_hand_over"], "right": hm["right"],
            "wrong": hm["wrong"], "missed": hm["missed"], "asks": hm["questions"], "share": round(hm["share"], 3),
            "utility": round(hm["utility"], 3),
            "wrong_cases": [r["case"] for r in hm["runs"] if r["wrong"]],
            "missed_cases": [r["case"] for r in hm["runs"] if r["should"] and r["offer_at"] is None],
            "process_top1": round(pm.get("process", {}).get("top1", float("nan")), 3),
            "process_n": pm.get("process", {}).get("n", 0), "wrong_process_moments": wrong_process,
            "gate_at_half": round(gm["at_half"], 3), "gate_at_gate": round(gm["at_gate"], 3),
            "column_top1": round(sum(c["top1"] * c["n"] for c in cols) / col_n, 3) if col_n else None, "column_n": col_n}
    gate, include, utility = refit(rows, judged)
    out["refit_on_tune"] = {"gate": gate, "include": include, "utility": round(utility, 3)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tags", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    results = [summarise(t) for t in args.tags]
    head = (f"{'run':<6}{'split':<9}{'cases':>6}{'right/wrong/missed of should':>30}{'asks':>6}{'work':>7}"
            f"{'proc top1':>11}{'wrong proc':>11}{'gate@.5':>9}{'gate@th':>9}{'col top1':>10}")
    print(head)
    for r in results:
        for split, s in r["splits"].items():
            rwm = f"{s['right']}/{s['wrong']}/{s['missed']} of {s['should']}"
            print(f"{r['tag']:<6}{split:<9}{s['cases']:>6}{rwm:>30}{s['asks']:>6}{s['share']:>7.0%}"
                  f"{s['process_top1']:>11.3f}{s['wrong_process_moments']:>11}{s['gate_at_half']:>9.3f}"
                  f"{s['gate_at_gate']:>9.3f}{(s['column_top1'] or 0):>10.3f}")
        print(f"{r['tag']:<6}thresholds refit on tune: gate {r['refit_on_tune']['gate']}, include "
              f"{r['refit_on_tune']['include']} (utility {r['refit_on_tune']['utility']}); used "
              f"{r['thresholds']['gate']}/{r['thresholds']['include']}")
        for split, s in r["splits"].items():
            if s["wrong_cases"] or s["missed_cases"]:
                print(f"      {split}: wrong {s['wrong_cases']} missed {s['missed_cases']}")
    if args.json:
        (ROOT / "out/loop_compare.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
