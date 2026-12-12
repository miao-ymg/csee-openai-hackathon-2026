"""Fill the results block of README.md from out/match_<judge>.json, so no number is typed by hand.

    uv run encore match --judge jev --fit
    uv run python scripts/readme_results.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- results:start -->", "<!-- results:end -->"
LABEL = {"stub": "keyword baseline (no model)", "jev": "Jev", "openai": "OpenAI fallback"}
ORDER = ("stub", "openai", "jev")


def num(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def block() -> str:
    runs = {name: json.loads(path.read_text()) for name in ORDER
            if (path := ROOT / f"out/match_{name}.json").exists()}
    if not runs:
        return "No runs yet: `uv run encore match --judge stub --build --fit`."
    cases = len(list((ROOT / "desk/data").glob("*.json")))
    moments = len(next(iter(runs.values()))["moments"])
    lines = [f"{cases} cases, {moments} judged moments (one per click of the scripted clerk). Held-out split, "
             "settings fitted on the tune split only.", "",
             "| Judge | Process top-1 | Brier | Under way and clear | Column | Column, header never seen |",
             "|---|---|---|---|---|---|"]
    for name, run in runs.items():
        p = run["probabilities"]["heldout"]
        lines.append(f"| {LABEL[name]} | {num(p.get('process', {}).get('top1'))} | {num(p.get('process', {}).get('brier'), 3)} "
                     f"| {num(p.get('working', {}).get('top1'))} | {num(p.get('column', {}).get('top1'))} "
                     f"| {num(p.get('column (unseen header)', {}).get('top1'))} |")
    lines += ["", "| Judge | Split | Should hand over | Right | Wrong | Missed | Rightly quiet | Questions "
                  "| Work handed over | Clicks and fields per handover | Offered after click no. |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, run in runs.items():
        for split in ("tune", "heldout"):
            h = run["handover"][split]
            lines.append(f"| {LABEL[name]} | {split} | {h['should_hand_over']} of {h['traces']} | {h['right']} | {h['wrong']} "
                         f"| {h['missed']} | {h['rightly_quiet']} | {h['questions']} | {h['share']:.0%} "
                         f"| {h['actions_per_handover']:.1f} | {h['offer_after_action']:.1f} |")
    best = runs.get("jev") or runs.get("openai") or runs["stub"]
    lines += ["", f"What each source of evidence is worth ({LABEL[best['judge']]}, held out, no extra judge calls):", "",
              "| Evidence used | Process top-1 | Column | Column, header never seen | Right | Wrong | Missed |",
              "|---|---|---|---|---|---|---|"]
    for row in best["ablation"]:
        if row["split"] == "heldout":
            lines.append(f"| {row['variant']} | {num(row['process_top1'])} | {num(row['column_top1'])} "
                         f"| {num(row['column_unseen_top1'])} | {row['right']} | {row['wrong']} | {row['missed']} |")
    if "jev" not in runs:
        lines += ["", "The Jev run is pending a key. The keyword baseline counts cue words and knows nothing about "
                      "columns, so it is the floor a model has to beat, not a result."]
    return "\n".join(lines)


def main() -> None:
    readme = ROOT / "README.md"
    text = readme.read_text()
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    readme.write_text(f"{head}{START}\n{block()}\n{END}{tail}")
    print(block())


if __name__ == "__main__":
    main()
