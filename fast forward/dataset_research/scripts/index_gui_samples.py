#!/usr/bin/env python3
"""Save public QA and grounding sample IDs at their own, non-workflow grain."""

import argparse
import csv
import json
from pathlib import Path


def select(track, archive, name):
    parts = name.split("/")
    if len(parts) == 4:
        return parts[-1].removesuffix(".json")
    label = "grounding.json" if track == "grounding" else "ops_understanding.json"
    if archive["name"].startswith("ops_action_grounding") and track == "grounding":
        if parts[-1].endswith(label) and len(parts) >= 5:
            return parts[3]
    if track == "understanding" and parts[-1] == label and len(parts) == 5:
        return parts[3]
    return None


def build(cache):
    for track in ("grounding", "understanding"):
        indexes = json.loads((cache / f"gui-{track}-index.json").read_bytes())
        for archive in indexes:
            for member in archive["members"]:
                name = member["name"]
                if any(part.startswith(("._", "__MACOSX")) for part in name.split("/")):
                    continue
                sample_id = select(track, archive, name)
                if not sample_id:
                    continue
                parts = name.split("/")
                direct = f'https://drive.google.com/file/d/{archive["file_id"]}/view'
                raw = archive["examples"].get(name)
                label = json.loads(raw) if raw else {}
                text = label.get("instruction")
                if not text and label.get("conversations"):
                    first = label["conversations"][0]
                    if isinstance(first, dict):
                        text = first.get("value") or first.get("content")
                yield {
                    "benchmark_track": track, "generation": parts[1], "provider": parts[2], "sample_id": sample_id,
                    "archive_member": name, "label_bytes": member["size"], "source_url": direct,
                    "inspection": "label sampled" if raw else "archive directory only", "sample_instruction_if_read": text,
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    records = list(build(args.cache))
    assert len(records) == 17245 and len({(r["source_url"], r["archive_member"]) for r in records}) == 17245
    with args.out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"Indexed {len(records):,} GUIOpsBench grounding and understanding samples")


if __name__ == "__main__":
    main()
