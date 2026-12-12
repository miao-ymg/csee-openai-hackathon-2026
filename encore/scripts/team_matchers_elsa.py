"""Run the team's two other matchers on Elsa's 110 scenarios, unchanged, and save what they claim.

  rules   data/sop-matcher/agent/offline.py (Cedarbridge rules): confidence 85 on any match, else 0
  verbal  data/sop-matcher/agent/matcher.py: the model writes its own confidence (0 to 100)

Both use their own corpus (her three processes) and their own PDF reader (pypdf), and their own
offer / ask / quiet rule (`matcher.decide`). Nothing is tuned here; each scenario is asked once.

    uv run --with pypdf python scripts/team_matchers_elsa.py --model gpt-4.1
    uv run --with pypdf python scripts/team_matchers_elsa.py --model gpt-6-luna --default-temperature
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
AGENT = REPO / "data/sop-matcher/agent"
DATA = REPO / "data/synthetic_data"
sys.path.insert(0, str(AGENT))
sys.path.insert(0, str(ROOT))

import data_loader  # noqa: E402
import matcher as team  # noqa: E402
import offline  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-4.1")  # matcher.MODEL, as the team runs it
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--tag", default="elsa110")
    parser.add_argument("--default-temperature", action="store_true",
                        help="same request as matcher.assess without temperature=0 (for models that refuse it)")
    parser.add_argument("--skip-llm", action="store_true")
    args = parser.parse_args()

    manifest = json.loads((DATA / "manifest.json").read_text())
    items = {e["scenario_id"]: data_loader.load_scenario(str(DATA / e["scenario_id"])) for e in manifest}
    corpus = team.load_corpus()

    rules = {}
    for sid, item in items.items():
        rules[sid] = team.decide(offline.assess(item, corpus), corpus)
    (ROOT / "out" / f"team_rules_{args.tag}.json").write_text(json.dumps(rules, indent=2) + "\n")
    print(f"rules done: {sum(r['decision'] == 'offer' for r in rules.values())} offers")
    if args.skip_llm:
        return

    from encore.cli import load_env
    from openai import OpenAI

    load_env()
    client = OpenAI(timeout=60)

    def one(sid: str) -> tuple[str, dict]:
        for attempt in range(3):
            try:
                if args.default_temperature:  # gpt-6-luna takes only its default temperature
                    response = client.chat.completions.create(
                        model=args.model, response_format={"type": "json_object"},
                        messages=[{"role": "system", "content": team.SYSTEM_PROMPT},
                                  {"role": "user", "content": json.dumps({"sop_corpus": corpus, "live_item": items[sid]})}])
                    raw = json.loads(response.choices[0].message.content)
                else:
                    raw = team.assess(items[sid], corpus, client, args.model, team.SYSTEM_PROMPT)
                return sid, {"raw": raw, **team.decide(raw, corpus)}
            except Exception as error:  # a failed call is recorded, not retried forever
                last = f"{type(error).__name__}: {error}"
                time.sleep(2 * (attempt + 1))
        return sid, {"error": last}

    with ThreadPoolExecutor(args.workers) as pool:
        verbal = dict(pool.map(one, items))
    path = ROOT / "out" / f"team_verbal_{args.model}_{args.tag}.json"
    path.write_text(json.dumps({"model": args.model, "rows": verbal}, indent=2) + "\n")
    print(f"verbal done: {sum('error' in v for v in verbal.values())} errors; wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
