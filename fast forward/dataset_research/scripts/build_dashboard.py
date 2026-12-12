#!/usr/bin/env python3
"""Build the standalone Con-Fusion dataset dashboard from the research CSVs."""

import argparse
import csv
import json
import re
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "dashboard"
CSV_FILES = {
    "inventory": "dataset_inventory.csv",
    "tasks": "workflow_catalog.csv",
    "recordings": "demonstration_catalog.csv",
    "families": "workflow_clusters.csv",
    "ranked": "ranked_workflows.csv",
}


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        columns = next(reader)
        rows = list(reader)
    if len(set(columns)) != len(columns):
        raise ValueError(f"{path.name} has duplicate column names")
    for row_number, row in enumerate(rows, start=2):
        if len(row) != len(columns):
            raise ValueError(f"{path.name} record {row_number} has {len(row)} fields, expected {len(columns)}")
    return {"columns": columns, "rows": rows}


def build(data_dir, output):
    csv.field_size_limit(16 * 1024 * 1024)
    tables = {name: read_table(data_dir / filename) for name, filename in CSV_FILES.items()}
    embedded = json.dumps(tables, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    replacements = {
        "STYLESHEET": (ASSETS / "dashboard.css").read_text(encoding="utf-8"),
        "DATA": embedded,
        "JAVASCRIPT": (ASSETS / "dashboard.js").read_text(encoding="utf-8"),
    }
    template = (ASSETS / "template.html").read_text(encoding="utf-8")
    html = re.sub(r"<!-- (STYLESHEET|DATA|JAVASCRIPT) -->", lambda match: replacements[match[1]], template)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".html", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(html, encoding="utf-8")
        temporary.chmod(0o644)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return {name: len(table["rows"]) for name, table in tables.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "dataset_dashboard.html")
    args = parser.parse_args()
    sizes = build(args.data_dir, args.output)
    print(f"{args.output} · " + ", ".join(f"{size:,} {name}" for name, size in sizes.items()))


if __name__ == "__main__":
    main()
