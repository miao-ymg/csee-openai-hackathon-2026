#!/usr/bin/env bash
# Everything that needs a real model, in order, once TYPESAFE_API_KEY is in .env:
#   bash scripts/with_key.sh            # full run, about 15 minutes
#   bash scripts/with_key.sh --no-video # numbers, README and deck only
# The wording of the yes/no gate is chosen on the tune split only; held-out numbers are reported as they come.
set -euo pipefail
cd "$(dirname "$0")/.."
VIDEO=1; [[ "${1:-}" == "--no-video" ]] && VIDEO=0
JUDGE="${ENCORE_JUDGE_FOR_RUN:-jev}"
step() { printf '\n== %s  %s\n' "$(date +%H:%M:%S)" "$*"; }

[[ -f .env ]] || { echo "No .env here. Copy .env.example to .env and fill in TYPESAFE_API_KEY."; exit 1; }

step "one real call"
uv run python - "$JUDGE" <<'EOF'
import asyncio, sys
from encore.cli import load_env
from encore.judge import make_judge
from encore.schema import Option, Question
load_env()
judge = make_judge(sys.argv[1])
q = Question(id="check", kind="choice", instructions="Which of these is a fruit?",
             options=[Option(id="apple", label="apple"), Option(id="hammer", label="hammer")])
print(asyncio.run(judge.ask({"note": "connection check"}, [q])), getattr(judge, "last_usage", None))
EOF

step "process matching, one run per wording of the yes/no gate"
for w in v1 v2 v3 v4 v5; do
  ENCORE_WORKING_WORDING=$w uv run encore match --judge "$JUDGE" --fit | tee "out/match_${JUDGE}_${w}.txt" | tail -12
  cp "out/match_${JUDGE}.json" "out/match_${JUDGE}_${w}.json"
  cp "eval/fitted_desk_${JUDGE}.json" "eval/fitted_desk_${JUDGE}_${w}.json"
done
BEST=$(uv run python - "$JUDGE" <<'EOF'
import json, sys
judge = sys.argv[1]
def key(w):  # tune split only: handover utility first, then log loss of the process question
    d = json.load(open(f"out/match_{judge}_{w}.json"))
    return (d["handover"]["tune"]["utility"], -d["probabilities"]["tune"].get("process", {}).get("log_loss", 9.0))
print(max(["v1", "v2", "v3", "v4"], key=key))
EOF
)
step "chosen on the tune split: wording $BEST"
cp "out/match_${JUDGE}_${BEST}.json" "out/match_${JUDGE}.json"
cp "eval/fitted_desk_${JUDGE}_${BEST}.json" "eval/fitted_desk_${JUDGE}.json"
echo "$BEST" > "eval/working_wording_${JUDGE}.txt"
export ENCORE_WORKING_WORDING=$BEST

step "task 544: excerpt decisions with ablation"
uv run encore eval --judge "$JUDGE" --fit --ablate | tail -30

step "outside test: the teammate's ten scenarios (never used for fitting)"
uv run encore scenarios --judge "$JUDGE" | tail -16 || echo "scenarios step failed, carrying on"

step "README results and deck"
uv run python scripts/readme_results.py | tail -5
uv run python docs/deck/build_deck.py --judge "$JUDGE" || echo "deck step failed, carrying on"

if [[ $VIDEO == 1 ]]; then
  step "re-record the scenes with the model deciding, then cut the video"
  uv run python scripts/record_desk.py --scene all --judge "$JUDGE"
  uv run python scripts/record_demo.py --scene all --judge "$JUDGE"
  uv run python scripts/make_video.py --frames
fi
step "done. Wording $BEST. Check out/match_${JUDGE}.json, README.md, out/deck/deck.pdf, out/demo/final.mp4"
