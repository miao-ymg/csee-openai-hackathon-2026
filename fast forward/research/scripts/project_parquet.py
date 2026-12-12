#!/usr/bin/env python3
"""Read only selected metadata column chunks from Hugging Face parquet files."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from urllib.parse import urlencode

import pyarrow.parquet as pq

VIEWER = "https://datasets-server.huggingface.co/parquet"
DATASETS = {
    "wonderbread": (
        "tkukurin/wonderbread",
        ["workflow_id", "task_id", "intent", "site", "start_url"],
    ),
    "psai": (
        "anaisleila/computer-use-data-psai",
        [
            "unique_data_id", "taskId", "task_name", "category", "subCategory",
            "application_website", "tags", "benchmark", "appType", "difficulty",
            "os", "requires_login", "videoSize", "video_file", "dom_snaps_file",
        ],
    ),
}
MAX_CHUNK = 8_000_000


def curl(url, *args):
    return subprocess.check_output(
        ["curl", "-fsSL", "--retry", "1", "--max-time", "25", *args, url]
    )


def read_range(url, start, end, size):
    length = end - start + 1
    if not 0 < length <= MAX_CHUNK:
        raise ValueError(f"Refusing a {length}-byte range")
    with tempfile.NamedTemporaryFile() as headers:
        # Distinguish ranges in caches that key on URL.
        separator = "&" if "?" in url else "?"
        data = curl(
            f"{url}{separator}metadata_range={start}-{end}",
            "--range", f"{start}-{end}",
            "--max-filesize", str(max(length, 65536)),
            "--dump-header", headers.name,
        )
        ranges = re.findall(
            rb"^content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)",
            Path(headers.name).read_bytes(), re.IGNORECASE | re.MULTILINE,
        )
    expected = (start, end, size)
    if not ranges or tuple(map(int, ranges[-1])) != expected or len(data) != length:
        raise ValueError(f"Server did not return exactly bytes {start}-{end}/{size}")
    return data


def project(shard, columns):
    url, size = shard["url"], shard["size"]
    received = 0

    def write_range(file, first, last):
        nonlocal received
        data = read_range(url, first, last, size)
        received += len(data)
        if received > 16_000_000:
            raise ValueError("Exceeded 16 MB metadata budget for one shard")
        file.seek(first)
        file.write(data)
        return data

    with tempfile.NamedTemporaryFile() as file:
        file.truncate(size)
        file.write(b"PAR1")
        trailer = write_range(file, size - 8, size - 1)
        footer_size, magic = struct.unpack("<I4s", trailer)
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
                if column.path_in_schema.split(".")[0] not in columns:
                    continue
                start = column.dictionary_page_offset or column.data_page_offset
                spans.append((start, start + column.total_compressed_size - 1))
        merged = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1] + 1:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        if sum(end - start + 1 for start, end in merged) + received > 16_000_000:
            raise ValueError("Projected columns exceed the shard metadata budget")
        for start, end in merged:
            write_range(file, start, end)
        file.flush()
        table = pq.ParquetFile(file.name).read(columns=columns)
        if set(table.column_names) != set(columns):
            raise ValueError(f"Unexpected columns: {table.column_names}")
        print(f'{shard["filename"]}: {table.num_rows} rows from {received:,} bytes', flush=True)
        return table.to_pylist()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest", type=Path, help="Reuse a saved Viewer parquet response")
    args = parser.parse_args()
    dataset, columns = DATASETS[args.dataset]
    manifest = (
        json.loads(args.manifest.read_bytes()) if args.manifest else
        json.loads(curl(f"{VIEWER}?{urlencode({'dataset': dataset})}", "--max-filesize", "1000000"))
    )
    shards = [
        shard for shard in manifest["parquet_files"]
        if shard["dataset"] == dataset and shard["config"] == "default" and shard["split"] == "train"
    ]
    if not shards:
        raise ValueError("No matching default/train shards")
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = [row for result in pool.map(lambda shard: project(shard, columns), shards) for row in result]
    args.output.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
