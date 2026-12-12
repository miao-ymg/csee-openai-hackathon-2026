"""Put Elsa's 110 scenarios in Langfuse as the dataset `elsa-scenarios`, with one experiment run per method.

No model call: each run replays what out/calibration_elsa110.json saved for that method (named
process, claimed confidence, offer / ask / quiet), so the methods sit side by side in the UI.

    python3 scripts/calibration_elsa.py && uv run python scripts/langfuse_elsa.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from encore.cli import load_env  # noqa: E402

DATASET = "elsa-scenarios"
DATA = ROOT.parent / "data/synthetic_data"


def main() -> None:
    load_env()
    from langfuse import Evaluation, get_client

    client = get_client()
    if not client.auth_check():
        sys.exit("Langfuse keys are not accepted; nothing uploaded.")
    man = json.loads((DATA / "manifest.json").read_text())
    res = json.loads((ROOT / "out/calibration_elsa110.json").read_text())
    try:
        client.get_dataset(DATASET)
    except Exception:
        client.create_dataset(name=DATASET, description="Elsa's 110 labelled scenarios (data/synthetic_data): email, "
                              "attachment, expected process and confidence tier. Never used for tuning.",
                              metadata={"source": "data/synthetic_data/manifest.json"})
    for e in man:
        raw = json.loads((DATA / e["scenario_id"] / "email.json").read_text())
        client.create_dataset_item(
            dataset_name=DATASET, id=e["scenario_id"],
            input={"from": raw.get("from"), "subject": raw.get("subject"), "body": (raw.get("body") or "")[:1500],
                   "has_attachment": (DATA / e["scenario_id"] / "attachment.pdf").exists()},
            expected_output={"expected_sop": e["expected_sop"], "tier": e["expected_confidence_tier"]},
            metadata={"dimension": e["dimension"], "notes": e["notes"]})
    client.flush()
    print(f"dataset {DATASET}: {len(man)} items upserted")

    def ev(*, output, expected_output, **_):
        return [Evaluation(name="named_right", value=float(output["named_right"]), data_type="BOOLEAN"),
                Evaluation(name="claimed_confidence", value=float(output["score"]), data_type="NUMERIC"),
                Evaluation(name="outcome", value=output["outcome"], data_type="CATEGORICAL"),
                Evaluation(name="brier", value=(float(output["score"]) - float(output["named_right"])) ** 2,
                           data_type="NUMERIC")]

    dataset = client.get_dataset(DATASET)
    for name, m in res["methods"].items():
        run_name = f"{name}-elsa110"
        existing = client.api.experiments.list(dataset_id=dataset.id, name=run_name,
                                               from_start_time=dataset.created_at, limit=10)
        if existing.data:
            print(f"run {run_name}: already there, skipped")
            continue
        rows = {p["id"]: p for p in m["per_scenario"]}
        result = dataset.run_experiment(
            name=run_name, run_name=run_name, task=lambda *, item, **_: rows[item.id], evaluators=[ev],
            description=f"{m['label']}: replay of the saved run (no new model call), frozen settings.",
            metadata={"method": name}, max_concurrency=20)
        client.flush()
        print(f"run {run_name}: {len(result.item_results)} items")


if __name__ == "__main__":
    main()
