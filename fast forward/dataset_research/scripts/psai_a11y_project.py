#!/usr/bin/env python3
"""Read PSAI metadata, events, and screenshot list paths through bounded Parquet ranges."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import sys
import tempfile
from urllib.parse import urlencode

import pyarrow.parquet as pq

from psai_a11y_fetch import PSAI, summarize_row

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/scripts"))
from project_parquet import MAX_CHUNK, curl, read_range

FIELDS = [
    "unique_data_id", "taskId", "task_name", "category", "subCategory", "application_website",
    "tags", "benchmark", "appType", "difficulty", "os", "requires_login", "videoSize",
    "completedAt", "reasoning_steps", "metadata", "video_file", "dom_snaps_file", "events",
    "screenshots.list.element.path",
]
SHARD_BUDGET = 60_000_000


def project(shard, offset, output):
    url, size = shard["url"], shard["size"]
    received = 0

    def write_range(file, first, last):
        nonlocal received
        length = last - first + 1
        if length + received > SHARD_BUDGET:
            raise ValueError(f"{shard['filename']} exceeds the bounded data budget")
        data = read_range(url, first, last, size)
        received += len(data)
        file.seek(first)
        file.write(data)
        return data

    with tempfile.NamedTemporaryFile() as file:
        file.truncate(size)
        file.write(b"PAR1")
        footer_size, magic = struct.unpack("<I4s", write_range(file, size - 8, size - 1))
        if magic != b"PAR1":
            raise ValueError("Invalid parquet trailer")
        write_range(file, size - 8 - footer_size, size - 9)
        file.flush()
        metadata = pq.read_metadata(file.name)
        spans = []
        for index in range(metadata.num_row_groups):
            group = metadata.row_group(index)
            for column_index in range(group.num_columns):
                column = group.column(column_index)
                name = column.path_in_schema
                if name not in FIELDS and name.split(".")[0] not in FIELDS:
                    continue
                start = column.dictionary_page_offset or column.data_page_offset
                spans.append((start, start + column.total_compressed_size - 1))
        merged = []
        for lo, hi in sorted(spans):
            if merged and lo <= merged[-1][1] + 1:
                merged[-1] = merged[-1][0], max(hi, merged[-1][1])
            else:
                merged.append((lo, hi))
        for lo, hi in merged:
            for start in range(lo, hi + 1, MAX_CHUNK):
                write_range(file, start, min(hi, start + MAX_CHUNK - 1))
        file.flush()
        table = pq.ParquetFile(file.name).read(columns=FIELDS)
        if "screenshots" not in table.column_names:
            raise ValueError("Screenshot path projection did not preserve the list offsets")
        projected = []
        summaries = []
        for index, row in enumerate(table.to_pylist(), offset):
            if row["screenshots"] is not None:
                row["screenshots"] = list(row["screenshots"])
            summaries.append(summarize_row({"row_idx": index, "row": row}, output))
            projected.append({
                key: value for key, value in row.items()
                if key not in {"events", "screenshots", "metadata", "reasoning_steps"}
            })
        print(f"{shard['filename']}: {table.num_rows} rows from {received:,} bytes", flush=True)
        return projected, summaries


def shard_rows(shard):
    url = shard["url"]
    size = shard["size"]
    trailer = read_range(url, size - 8, size - 1, size)
    footer_size, magic = struct.unpack("<I4s", trailer)
    if magic != b"PAR1":
        raise ValueError("Invalid parquet trailer")
    footer = read_range(url, size - 8 - footer_size, size - 9, size)
    with tempfile.NamedTemporaryFile() as temporary:
        temporary.write(b"PAR1" + footer + trailer)
        temporary.flush()
        return pq.read_metadata(temporary.name).num_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    viewer_url = "https://datasets-server.huggingface.co/parquet"
    manifest = json.loads(
        args.manifest.read_bytes() if args.manifest
        else curl(f"{viewer_url}?{urlencode({'dataset': PSAI})}", "--max-filesize", "1000000")
    )
    shards = sorted(
        [item for item in manifest["parquet_files"]
         if item["config"] == "default" and item["split"] == "train"],
        key=lambda item: item["filename"],
    )
    offsets = []
    offset = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for count in pool.map(shard_rows, shards):
            offsets.append(offset)
            offset += count
        if offset != 3267:
            raise ValueError(f"Unexpected projected PSAI row count {offset}")
        results = list(pool.map(lambda item: project(*item, args.output), zip(shards, offsets)))
    (args.output / "psai-projected.json").write_text(json.dumps(
        [row for projected, _ in results for row in projected], ensure_ascii=False))
    (args.output / "psai-row-detail.json").write_text(json.dumps(
        [row for _, summaries in results for row in summaries], ensure_ascii=False))


if __name__ == "__main__":
    main()
