"""Fill the results block of README.md from the stored match files, so no number is typed by hand.

    uv run encore match --judge openai --fit
    uv run python scripts/readme_results.py

Three splits: tune (thresholds are fitted here), dev (the old held-out cases, renamed because they were
read while gate wording v5 was written) and fresh (24 cases written afterwards and scored once with
frozen settings). Fresh comes first because it is the only split nobody tuned on or looked at.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- results:start -->", "<!-- results:end -->"
SPLIT_NAME = {"tune": "tune", "heldout": "dev", "fresh": "fresh"}

# (label, match file). Missing files are skipped.
FRESH = (("keyword baseline (no model)", "match_stub_fresh.json"),
         ("OpenAI judge, gate wording v1", "match_openai_fresh_v1.json"),
         ("OpenAI judge, gate wording v5", "match_openai_fresh_v5.json"))
OLD = (("keyword baseline (no model)", "match_stub.json"),
       ("OpenAI judge, gate wording v5", "match_openai.json"),
       ("Jev", "match_jev.json"))


def num(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def load(files: tuple[tuple[str, str], ...]) -> list[tuple[str, dict]]:
    return [(label, json.loads(path.read_text())) for label, name in files if (path := ROOT / "out" / name).exists()]


def prob_row(label: str, split: str, p: dict) -> str:
    return (f"| {label} | {SPLIT_NAME[split]} | {num(p.get('process', {}).get('top1'))} "
            f"| {num(p.get('process', {}).get('brier'), 3)} | {num(p.get('working', {}).get('top1'))} "
            f"| {num(p.get('column', {}).get('top1'))} | {num(p.get('column (unseen header)', {}).get('top1'))} |")


def hand_row(label: str, split: str, h: dict) -> str:
    return (f"| {label} | {SPLIT_NAME[split]} | {h['should_hand_over']} of {h['traces']} | {h['right']} | {h['wrong']} "
            f"| {h['missed']} | {h['rightly_quiet']} | {h['questions']} | {h['share']:.0%} "
            f"| {h['actions_per_handover']:.1f} |")


def block() -> str:
    fresh, old = load(FRESH), load(OLD)
    if not fresh and not old:
        return "No runs yet: `uv run encore match --judge stub --build --fit`."
    runs = [(label, run, split) for label, run in fresh for split in run["handover"]]
    runs += [(label, run, split) for label, run in old for split in ("tune", "heldout") if split in run["handover"]]
    lines = ["Handovers. When thresholds are fitted, a wrong offer costs as much as three right ones save.", "",
             "| Judge | Split | Should hand over | Right | Wrong | Missed | Rightly quiet | Questions "
             "| Work handed over | Clicks and fields per handover |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    lines += [hand_row(label, split, run["handover"][split]) for label, run, split in runs]
    lines += ["", "Probabilities, per judged moment. \"Clear\" is the yes/no gate (does what is on screen point to "
                  "exactly one process?), scored at p ≥ 0.5.", "",
              "| Judge | Split | Process top-1 | Process Brier | Clear | Column | Column, header never seen |",
              "|---|---|---|---|---|---|---|"]
    lines += [prob_row(label, split, run["probabilities"][split]) for label, run, split in runs
              if split in run.get("probabilities", {})]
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
