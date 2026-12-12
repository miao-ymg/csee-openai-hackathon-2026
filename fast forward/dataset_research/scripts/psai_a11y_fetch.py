#!/usr/bin/env python3
"""Fetch PSAI row summaries and Hub manifests without downloading recording media."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote, urlencode

PSAI = "anaisleila/computer-use-data-psai"
A11Y = "berkeley-hci/A11y-CUA"
REDUCED = "berkeley-hci/Reduced-A11y-CUA"
REVISIONS = {
    PSAI: "0e1b7c63072833ba58b89dcfcc0cbac45107b0f4",
    A11Y: "e1680f3b1733a90404a56e7c192051406183ad1f",
    REDUCED: "26ee1103f74436cb7051543ba65d0c57902c0eb6",
}
VIEWER = "https://datasets-server.huggingface.co/rows"
SAMPLE_IDS = {
    "cmaela4ed001izr0xswm5gj1k",  # Slack to email
    "cma09228d005rwu0vd42n0jfw",
    "cmaela4el00dizr0xgwuw5o22",  # Batch rename files
    "cm9egbkl7005n0e0v8p13z4ye",
    "cmaela4eg006jzr0xbrsunlt9",  # Excel embedded into Word
    "cm9r8thqz00522u0v55x28oce",
    "cmaela4em00fhzr0xq5jyywrg",  # PDF to Word
    "cm99f5fgx0001ue0uyivvia3a",
    "cmaela4eh0070zr0xbf9a267x",  # Word PDF export
    "cm9r8thqy004o2u0vu3wtb2k7",
}
MOUSE_ACTIONS = {"click", "mouse_click", "mouse_down", "mouse_up"}
KEY_ACTIONS = {"press", "release", "modifier_change", "key_press", "key_release",
               "key", "hotkey", "keypress", "keydown", "keyup"}


def fetch(url, maximum=20_000_000, *, headers=None):
    command = [
        "curl", "-fsSL", "--compressed", "--retry", "1", "--max-time", "50",
        "--max-filesize", str(maximum),
    ]
    if headers is not None:
        command.extend(["--dump-header", str(headers)])
    return subprocess.check_output([*command, url])


def link(repo, kind, path):
    return f"https://huggingface.co/datasets/{repo}/{kind}/{REVISIONS[repo]}/{quote(path, safe='/')}"


def as_json(value, expected_type):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    return value if isinstance(value, expected_type) else None


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def positive_duration(start, stop):
    if number(start) and number(stop) and stop >= start:
        return round(stop - start, 3)
    return None


def psai_timing(metadata, events):
    recorder = metadata.get("obs_record_state_timings") or {}
    begins = recorder.get("OBS_WEBSOCKET_OUTPUT_STARTED") or []
    ends = recorder.get("OBS_WEBSOCKET_OUTPUT_STOPPING") or []
    if begins and ends:
        duration = positive_duration(begins[0], ends[-1])
        if duration is not None:
            return duration, "OBS start to stopping", begins[0]
    try:
        start = datetime.fromisoformat(metadata["start_time"])
        stop = datetime.fromisoformat(metadata["stop_time"])
        duration = positive_duration(start.timestamp(), stop.timestamp())
        if duration is not None:
            return duration, "Recorder wall-clock metadata", None
    except (KeyError, TypeError, ValueError):
        pass
    times = [event["time_stamp"] for event in events or [] if number(event.get("time_stamp"))]
    if len(times) >= 2:
        return positive_duration(min(times), max(times)), "Event span, excludes idle ends", None
    return None, None, None


def summarize_row(item, output):
    row = item["row"]
    truncated = set(item.get("truncated_cells", []))
    row_id = row["unique_data_id"]
    events = None if "events" in truncated else as_json(row["events"], list)
    if row["events"] in ("", None) and "events" not in truncated:
        events = []
    metadata = {} if "metadata" in truncated else (as_json(row["metadata"], dict) or {})
    action_types = sorted({str(event.get("action")) for event in events or []})
    duration, duration_basis, obs_start = psai_timing(metadata, events)
    if row_id in SAMPLE_IDS and events is not None:
        review = output / "psai-samples" / f"{row_id}.json"
        review.parent.mkdir(exist_ok=True)
        review.write_text(json.dumps({
            "viewer_row_index": item["row_idx"],
            "description": row["task_name"],
            "obs_start": obs_start,
            "duration_seconds": duration,
            "events": events,
            "screenshots": row["screenshots"],
        }, ensure_ascii=False))
    return {
        "row_id": row_id,
        "row_index": item["row_idx"],
        "capture_system": metadata.get("system"),
        "completed_at": row["completedAt"],
        "event_count": len(events) if events is not None else None,
        "mouse": bool(set(action_types) & MOUSE_ACTIONS) if events is not None else None,
        "keyboard": bool(set(action_types) & KEY_ACTIONS) if events is not None else None,
        "timestamped": any(number(event.get("time_stamp")) for event in events)
        if events is not None else None,
        "event_accessibility": any(bool(event.get("accessibility_tree")) for event in events)
        if events is not None else None,
        "event_dom": any(bool(event.get("dom_snapshot")) for event in events)
        if events is not None else None,
        "action_types": action_types,
        "screenshot_count": len(row["screenshots"]) if isinstance(row["screenshots"], list)
        and "screenshots" not in truncated else None,
        "reasoning_count": len(row["reasoning_steps"]) if isinstance(row["reasoning_steps"], list)
        and "reasoning_steps" not in truncated else None,
        "duration_seconds": duration,
        "duration_basis": duration_basis,
    }


def psai_page(output, start, length):
    path = output / "psai-pages" / f"{start:04d}-{length}.json"
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        return json.loads(path.read_bytes())
    query = urlencode({
        "dataset": PSAI, "config": "default", "split": "train", "offset": start, "length": length,
    })
    try:
        data = json.loads(fetch(f"{VIEWER}?{query}"))
        items = data["rows"]
        if [item["row_idx"] for item in items] != list(range(start, start + length)):
            raise ValueError(f"Unexpected Viewer offsets in page {start}+{length}")
        results = [summarize_row(item, output) for item in items]
        if length > 1 and any(item["event_count"] is None for item in results):
            raise ValueError("Viewer truncated event cells")
    except (subprocess.CalledProcessError, ValueError, KeyError) as error:
        if length == 1:
            raise RuntimeError(f"Cannot retrieve Viewer row {start}") from error
        left = length // 2
        results = psai_page(output, start, left) + psai_page(output, start + left, length - left)
    path.write_text(json.dumps(results))
    return results


def psai_rows(output, page_size, workers):
    results = []
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(psai_page, output, start, min(page_size, 3267 - start)): start
            for start in range(0, 3267, page_size)
        }
        for complete in as_completed(futures):
            try:
                results.extend(complete.result())
            except RuntimeError as error:
                failed.append(futures[complete])
                print(error, flush=True)
            if len(results) % (page_size * 8) == 0:
                print(f"PSAI Viewer rows parsed: {len(results)}", flush=True)
    results.sort(key=lambda result: result["row_index"])
    (output / "psai-row-detail.json").write_text(json.dumps(results))
    if failed:
        raise RuntimeError(f"Some PSAI pages failed: {sorted(failed)}")
    if len(results) != 3267:
        raise ValueError(f"Expected 3267 Viewer rows, received {len(results)}")


def hub_tree(output, repo, path=""):
    items = []
    slug = repo.split("/")[-1]
    result = output / f"{slug}-tree-full.json"
    if result.exists():
        return
    query = urlencode({"recursive": "true", "limit": 1000})
    url = f"https://huggingface.co/api/datasets/{repo}/tree/{REVISIONS[repo]}/{path}?{query}"
    seen = set()
    while url:
        if not url.startswith("https://huggingface.co/api/datasets/") or url in seen:
            raise ValueError(f"Unexpected Hub pagination URL {url}")
        seen.add(url)
        with tempfile.NamedTemporaryFile() as headers:
            page = json.loads(fetch(url, headers=headers.name))
            page_links = re.findall(r"<(https://[^>]+)>;\s*rel=\"next\"", Path(headers.name).read_text())
        items.extend(page)
        print(f"{slug} tree paths read: {len(items)}", flush=True)
        url = page_links[-1] if page_links else None
    result.write_text(json.dumps(items))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=["psai-rows", "psai-tree", "a11y-tree"])
    parser.add_argument("--page-size", type=int, default=32)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.mode == "psai-rows":
        psai_rows(args.output, args.page_size, args.workers)
    else:
        hub_tree(args.output, PSAI if args.mode == "psai-tree" else A11Y)


if __name__ == "__main__":
    main()
