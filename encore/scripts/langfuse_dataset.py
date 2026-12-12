"""Upload the recorded desk moments to Langfuse as the dataset `desk-moments`, and (optionally)
replay each wording's judged moments as one experiment run on it, so the Langfuse UI can put the
wordings of the yes/no gate side by side.

    uv run python scripts/langfuse_dataset.py                      # dataset only (idempotent)
    uv run python scripts/langfuse_dataset.py --runs v1 v2 v3 v4   # plus one experiment run per wording
    uv run python scripts/langfuse_dataset.py --run-tag L1 --name L1-second-look   # one tagged run of the loop

Dataset item: one moment of eval/traces.jsonl, id `<case>--<k>` (so a re-run updates, never
duplicates). Input = the state the judge sees. Expected output = {process, clear, expected}, where
expected is the process if the evidence is clear and the process is not "none", else "quiet".

Experiment runs make no model call. The task of each item looks up the `eval.moment` trace that
`encore match` sent for that moment and wording (pulled from the Langfuse API, the latest one per
moment) and returns what the judge said there. The evaluators score it against the item. The run
is named `<judge>-<wording>`, e.g. `openai-v1`. The original trace id is kept in the output, so
each experiment row leads back to the real model call. A run name that already exists is skipped
unless --force is given.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from encore.cli import load_env  # noqa: E402

DATASET = "desk-moments"


def item_id(case: str, k: int) -> str:
    return f"{case}--{k}"


def expected_of(row: dict) -> dict:
    expected = row["sop"] if row["clear"] and row["sop"] != "none" else "quiet"
    return {"process": row["sop"], "clear": row["clear"], "expected": expected}


def upload(client, rows: list[dict]) -> None:
    try:
        client.get_dataset(DATASET)
    except Exception:
        client.create_dataset(
            name=DATASET,
            description=("Every moment (after each click) of the scripted finance-desk cases: 21 tune and held-out "
                         "cases and 24 fresh ones. Input: what the judge sees. Expected: the true process, whether the "
                         "evidence on screen is enough, and the expected belief (the process, or quiet)."),
            metadata={"source": "eval/traces.jsonl"})
    for row in rows:
        client.create_dataset_item(
            dataset_name=DATASET, id=item_id(row["case"], row["k"]), input=row["state"],
            expected_output=expected_of(row),
            metadata={"case": row["case"], "k": row["k"], "split": row["split"], "hard": row["hard"],
                      "unseen_header": row["unseen_header"]})
    client.flush()
    print(f"dataset {DATASET}: {len(rows)} items upserted")


# ------------------------------------------------------------------ evaluators (same rule as matcheval)


def ev_correct(*, output, expected_output, **_):
    from langfuse import Evaluation
    return Evaluation(name="correct", value=float(output["believed"] == expected_output["expected"]), data_type="BOOLEAN")


def ev_gate(*, output, expected_output, **_):
    from langfuse import Evaluation
    return Evaluation(name="working_correct", value=float((output["p_working"] >= 0.5) == expected_output["clear"]),
                      data_type="BOOLEAN")


def ev_live(*, output, expected_output, **_):
    """Would the live desk do something wrong here: offer the wrong process or columns, or ask about the wrong process?"""
    from langfuse import Evaluation
    live = output.get("live")
    if not live:
        return []
    wrong = live["outcome"] in ("offer", "ask") and not live["right"]
    return [Evaluation(name="live_ok", value=float(not wrong), data_type="BOOLEAN"),
            Evaluation(name="live_outcome", value=live["outcome"], data_type="CATEGORICAL")]


def ev_process(*, output, expected_output, **_):
    from langfuse import Evaluation
    if not expected_output["clear"] or expected_output["process"] == "none":
        return []
    return Evaluation(name="process_correct", value=float(output["top"] == expected_output["process"]), data_type="BOOLEAN")


def run(client, judge: str, wording: str, force: bool, tag: str | None = None, name: str | None = None,
        settings: str = "eval/fitted_desk_openai_v5.json", note: str = "", since=None, until=None) -> None:
    from langfuse_findings import fetch_moments, live_replay

    run_name = name or f"{judge}-{wording}"
    dataset = client.get_dataset(DATASET)
    existing = client.api.experiments.list(dataset_id=dataset.id, name=run_name,
                                           from_start_time=dataset.created_at, limit=10) if not force else None
    if existing is not None and existing.data:
        print(f"run {run_name}: already in Langfuse, skipped (use --force to add it again)")
        return
    fetched = fetch_moments(client, judge, wording, run=tag, since=since, until=until)
    live_replay(fetched, settings)
    moments = {item_id(m["case"], m["action"]): m for m in fetched}
    items = [it for it in dataset.items if it.id in moments]
    if not items:
        print(f"run {run_name}: no eval.moment traces with tag wording:{wording} found, skipped")
        return

    def task(*, item, **_):
        m = moments[item.id]
        return {"believed": m["believed"], "top": m["top"], "p_top": m["p_top"], "p_working": m["p_working"],
                "live": m.get("live"), "gate_prompt": m.get("prompt"), "source_trace_id": m["trace_id"]}

    result = dataset.run_experiment(
        name=run_name, run_name=run_name, task=task, evaluators=[ev_correct, ev_gate, ev_process, ev_live],
        description=(f"Replay of the {judge} judge's recorded moments with gate wording {wording}"
                     + (f", run {tag}" if tag else "") + (f": {note}" if note else "")
                     + " (no new model call; source_trace_id points at the real call)."),
        metadata={"judge": judge, "wording": wording, "run_tag": tag or "", "settings": settings}, max_concurrency=20)
    client.flush()
    print(f"run {run_name}: {len(result.item_results)} items, {getattr(result, 'experiment_url', '') or ''}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", nargs="*", default=[], help="wordings to replay as experiment runs, e.g. v1 v2")
    ap.add_argument("--judge", default="openai")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--run-tag", default=None, help="replay the traces of this ENCORE_RUN_TAG run")
    ap.add_argument("--name", default=None, help="experiment run name for --run-tag")
    ap.add_argument("--wording", default="v5", help="gate wording of the --run-tag run")
    ap.add_argument("--note", default="", help="what changed in this run, for the run description")
    ap.add_argument("--settings", default="eval/fitted_desk_openai_v5.json")
    ap.add_argument("--since", default=None, help="only traces started after this time (faster), e.g. 2026-12-12T19:30:00Z")
    ap.add_argument("--skip-upload", action="store_true", help="do not upsert the dataset items first")
    ap.add_argument("--until", default=None, help="only traces started before this time (faster)")
    args = ap.parse_args()
    load_env()
    from langfuse import get_client

    client = get_client()
    if not client.auth_check():
        sys.exit("Langfuse keys are not accepted; nothing uploaded.")
    rows = [json.loads(line) for line in (ROOT / "eval/traces.jsonl").read_text().splitlines() if line.strip()]
    if not args.skip_upload:
        upload(client, rows)
    for wording in args.runs:
        run(client, args.judge, wording, args.force)
    if args.run_tag:
        import datetime as dt
        since = dt.datetime.fromisoformat(args.since.replace("Z", "+00:00")) if args.since else None
        until = dt.datetime.fromisoformat(args.until.replace("Z", "+00:00")) if args.until else None
        run(client, args.judge, args.wording, args.force, tag=args.run_tag, name=args.name or args.run_tag,
            settings=args.settings, note=args.note, since=since, until=until)


if __name__ == "__main__":
    main()
