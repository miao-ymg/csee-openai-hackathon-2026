#!/usr/bin/env python3
"""Check catalog grains, joins, score arithmetic, evidence and links."""

import argparse
import ast
from collections import Counter
import csv
import json
from pathlib import Path
import re

from assemble import HERE
from candidates import WEIGHTS

EXPECTED_TASKS = {
    "WONDERBREAD": 606, "PSAI": 2700, "A11y-CUA": 60,
    "GUIOpsBench": 942, "SOP-Bench": 2159, "Marble examples": 6,
}
EXPECTED_RECORDS = {
    "WONDERBREAD": 2928, "PSAI": 3167, "A11y-CUA": 1320, "GUIOpsBench": 942, "Marble examples": 6,
}
EXPECTED_ACTORS = {"human": 7055, "ai": 1302, "synthetic": 6}
REQUIRED = (
    "dataset_inventory.csv dataset_overview.md workflow_catalog.csv demonstration_catalog.csv "
    "workflow_clusters.csv workflow_details.md ranked_workflows.csv ranked_workflows.md "
    "top_10_workflow_evidence demonstration_retrieval_plan.md evaluation_opportunities.md "
    "dataset_dashboard.html final_findings.md scripts"
).split()


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows and all(None not in row for row in rows), path
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=HERE)
    args = parser.parse_args()
    base = args.research
    assert all((base / name).exists() for name in REQUIRED)
    tasks = read_csv(base / "workflow_catalog.csv")
    records = read_csv(base / "demonstration_catalog.csv")
    candidates = read_csv(base / "ranked_workflows.csv")
    groups = read_csv(base / "workflow_clusters.csv")
    inventory = {row["dataset"]: row for row in read_csv(base / "dataset_inventory.csv")}
    assert Counter(row["dataset"] for row in tasks) == EXPECTED_TASKS
    assert Counter(row["dataset"] for row in records) == EXPECTED_RECORDS
    assert Counter(row["actor"] for row in records) == EXPECTED_ACTORS
    assert sum(int(row["variants"]) for row in groups) == len(tasks)
    assert sum(int(row["total_demonstrations"]) for row in groups) == len(records)
    assert Counter(row["benchmark_track"] for row in read_csv(base / "guiops_sample_index.csv")) == {
        "grounding": 5033, "understanding": 12212,
    }
    by_key = {row["task_key"]: row for row in tasks}
    assert len(by_key) == len(tasks)
    by_record = {(row["dataset"], row["recording_id"]): row for row in records}
    assert len(by_record) == len(records)
    assert all(row["task_key"] in by_key for row in records)
    for dataset, item in inventory.items():
        subset = [row for row in records if row["dataset"] == dataset]
        assert int(item["catalog_record_count"]) == len(subset)
        assert int(item["human_demonstrations"]) == sum(row["actor"] == "human" for row in subset)
        assert int(item["human_videos"] or 0) == sum(row["actor"] == "human" and row["video"] == "True" for row in subset)
        assert int(item["synchronized_videos"] or 0) == sum(row["synchronized"] == "True" for row in subset)
    assert all(row["video"] == "True" and row["video_with_interaction_logs"] == "True"
               for row in records if row["synchronized"] == "True")
    scores = [sum(int(row[key]) * weight for key, weight in WEIGHTS.items()) / 5 for row in candidates]
    assert len(scores) == 30 and scores == sorted(scores, reverse=True)
    assert [float(row["weighted_score"]) for row in candidates] == scores
    assert [int(row["rank"]) for row in candidates] == list(range(1, 31))
    top = base / "top_10_workflow_evidence"
    assert {path.name for path in top.iterdir() if path.is_dir()} == {
        row["proposal_slug"] for row in candidates[:10]
    }
    for path in top.iterdir():
        assert (path / "README.md").is_file() and (path / "task_examples.csv").is_file()
        excerpts = [json.loads(line) for line in (path / "trace_examples.jsonl").read_text().splitlines()]
        assert excerpts and any(row["events"] for row in excerpts), path
        assert all((row["dataset"], row["recording_id"]) in by_record for row in excerpts), path
    for p in (base / "scripts").glob("*.py"):
        ast.parse(p.read_bytes(), str(p))
    for p in base.rglob("*.md"):
        for link in re.findall(r"\]\(([^ )]+)\)", p.read_text()):
            if link.startswith(("http://", "https://", "#")):
                continue
            assert (p.parent / link.split("#", 1)[0]).exists(), (p, link)
    print(f"Verified {len(tasks):,} tasks, {len(records):,} recordings, {len(candidates)} scores, "
          "10 evidence folders, 17,245 separate GUI evaluation items and Markdown links.")


if __name__ == "__main__":
    main()
