#!/usr/bin/env python3
"""Retrieve a bounded, known set of recordings for cross-modal inspection."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from psai_a11y_fetch import fetch

A11Y_SAMPLES = {
    "SU/SU6/30", "BLVU/BLVU4/30",
    "SU/SU6/40", "BLVU/BLVU5/40",
    "SU/SU8/43", "BLVU/BLVU4/43",
    "SU/SU1/46",
}
PSAI_SAMPLES = {
    "cmaela4ed001izr0xswm5gj1k", "cma09228d005rwu0vd42n0jfw",
    "cmaela4el00dizr0xgwuw5o22", "cm9egbkl7005n0e0v8p13z4ye",
    "cmaela4eg006jzr0xbrsunlt9", "cm9r8thqz00522u0v55x28oce",
    "cm9u690zt001uxm0ujgshxqci",  # Excel chart to PowerPoint
    "cm9qi2tb8004lx60w0yc2jfw9",  # Build a simple bar chart
    "cmdycjjt5009y4orhl9x4rke1",  # CRM shortlist comparison
}

def download(row, output):
    label = row["recording_id"].replace("/", "__").replace(" ", "_")
    directory = output / row["dataset"] / label
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / "screen.mp4"
    size = row.get("video_bytes")
    if not size or size > 15_000_000:
        raise ValueError(f"{label} would exceed the 15 MB per-recording sample budget")
    if not file.exists():
        data = fetch(row["video_url"], maximum=size)
        if len(data) != size:
            raise ValueError(f"{label} video byte length mismatch")
        file.write_bytes(data)
    if row["dataset"] == "PSAI":
        response = directory / "viewer-row.json"
        if not response.exists():
            resolved = json.loads(fetch(row["event_url"], maximum=3_000_000))
            item = resolved["rows"][0]
            raw = item["row"]
            if raw["unique_data_id"] != row["recording_id"]:
                raise ValueError(f"{label} Viewer lookup resolved a different ID")
            response.write_text(json.dumps(raw, ensure_ascii=False))
    print(label, size, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--dataset", choices=("a11y", "psai", "both"), default="both")
    args = parser.parse_args()
    output = args.scratch / "psai-a11y-media"
    output.mkdir(exist_ok=True)
    selection = []
    for dataset, targets in (("a11y", A11Y_SAMPLES), ("psai", PSAI_SAMPLES)):
        if args.dataset not in (dataset, "both"):
            continue
        with (args.scratch / f"{dataset}.jsonl").open(encoding="utf-8") as file:
            selection.extend(row for row in map(json.loads, file) if row["recording_id"] in targets)
    failures = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(download, row, output): row["recording_id"] for row in selection}
        for promise, recording_id in futures.items():
            try:
                promise.result()
            except (subprocess.CalledProcessError, ValueError, KeyError) as error:
                failures += 1
                print(f"{recording_id}: {error}", flush=True)
    if failures:
        raise SystemExit(f"{failures} sample requests failed")


if __name__ == "__main__":
    main()
