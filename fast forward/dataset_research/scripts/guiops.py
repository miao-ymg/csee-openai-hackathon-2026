#!/usr/bin/env python3
"""Measure per-episode GUIOpsBench coverage using bounded ZIP metadata ranges."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/scripts"))
from inspect_drive_zips import RemoteZip, read_deflated_member

PAPER = "https://arxiv.org/html/2611.38462v1"
ACTIONS = ("action", "actions", "selected_action")
TIMESTAMPS = ("timestamp", "timestamp_ms", "time", "t_ms", "started_at", "created_at")


def walk_fields(value):
    """Yield parsed object fields without reading referenced assets."""
    if isinstance(value, dict):
        for key, child in value.items():
            yield key, child
            yield from walk_fields(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_fields(child)


def flag_for(value):
    return value if isinstance(value, bool) else None


def inspect(group):
    file_id = group["file_id"]
    query = urlencode({"id": file_id, "export": "download", "confirm": "t"})
    url = f"https://drive.usercontent.google.com/download?{query}"
    count_bytes = 0
    with RemoteZip(url, group["archive_size"]) as remote, zipfile.ZipFile(remote) as archive:
        members = {member.filename for member in archive.infolist()}
        videos = {path for path in members if path.lower().endswith((".mp4", ".webm", ".mov"))}
        entries = [
            archive.getinfo(item["name"]) for item in group["members"]
            if item["name"].endswith("/trajectory.json")
        ]
        rows = []

        def extract(info):
            path = info.filename
            prefix = path.removesuffix("/trajectory.json")
            _, cfg, app, run_id = prefix.split("/")
            sop_path = prefix + "/sop.json"
            sop = json.loads(group["examples"].get(sop_path, "{}"))
            local = RemoteZip(url, group["archive_size"])
            exception = ""
            try:
                trace = json.loads(read_deflated_member(local, info))
            except Exception as exc:
                trace = None
                exception = str(exc)[:220]
            root = trace if isinstance(trace, dict) else {}
            fields = list(walk_fields(root))
            candidates = [(key, root.get(key)) for key in ("trajectory", "steps", "actions", "path")
                          if isinstance(root.get(key), list)]
            trajectory = candidates[0][1] if candidates else trace if isinstance(trace, list) else None
            event_fields = [
                str(value).lower() for key, value in fields
                if key in ("type", "action_type", "operation") and isinstance(value, str)
            ]
            video = next((name for name in sorted(videos) if name.startswith(prefix + "/")), None)
            known = trace is not None
            success = flag_for(root.get("success"))
            refs = [(key, value) for key, value in fields if isinstance(value, str)]
            is_mouse = any("click" in value or "drag" in value or "mouse" in value for value in event_fields)
            is_key = any(value in ("type", "input", "fill", "press", "keypress", "type_text",
                                   "keyboard", "send_keys") for value in event_fields)
            screenshots = any(
                "screenshot" in key.lower() or key in ("image", "image_path") for key, _ in refs
            ) or any(path.startswith(prefix + "/images/") for path in members)
            dom = any("dom" in key.lower() for key, _ in refs) or any(
                path.startswith(prefix + "/doms/") for path in members
            )
            notes = "Agent-derived trajectory. Verification field is a procedure criterion. No replay tested."
            if not known:
                notes += " Range or parse failed: " + exception
            if known and not candidates and trajectory is None:
                notes += " No recognized trajectory-array field."
            annotated_result = "success" if success is True else "failure" if success is False else "unlabeled"
            outcome = sop.get("verification")
            if outcome is not None and not isinstance(outcome, str):
                outcome = json.dumps(outcome, ensure_ascii=False)
            row = {
                "dataset": "GUIOpsBench", "configuration": cfg, "split": "Ops-Task Completion",
                "task_id": run_id, "recording_id": run_id, "actor": "ai", "application": app,
                "description": sop.get("goal_description") or root.get("goal"),
                "category": "Cloud administration" if cfg == "forward" else "Console exploration",
                "video": video is not None, "mouse": is_mouse if known else None,
                "keyboard": is_key if known else None,
                "timestamped": any("timestamp" in key.lower() or key in TIMESTAMPS for key, _ in fields)
                if known else None,
                "screenshots": screenshots, "dom": dom, "accessibility": None,
                "sop": sop_path in members, "expected_outcome": outcome,
                "objective_ground_truth": None, "synchronized": None, "cross_application": False,
                "steps": len(trajectory) if trajectory is not None else None, "result": annotated_result,
                "video_path": video, "event_path": path, "event_url": f"https://drive.google.com/file/d/{file_id}/view",
                "source_url": PAPER, "quality": "Unknown", "quality_basis": "AI trajectory; human quality scale is inapplicable.",
                "notes": notes, "inspection": "trajectory JSON parsed" if known else "archive index",
                "asset_bytes": info.file_size, "trace_keys": sorted(root),
            }
            return row, local.received

        with ThreadPoolExecutor(max_workers=4) as pool:
            for row, transferred in pool.map(extract, entries):
                rows.append(row)
                count_bytes += transferred
        print(group["name"], len(rows), sum(row["inspection"] == "trajectory JSON parsed" for row in rows),
              f"{remote.received + count_bytes:,} bytes", flush=True)
    return rows, remote.received + count_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="Completion ZIP index built with --all-sops")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    groups = json.loads(args.index.read_bytes())
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(inspect, groups))
    records = [row for rows, _ in results for row in rows]
    if len(records) != len({(row["configuration"], row["recording_id"]) for row in records}):
        raise ValueError("Duplicate packaged completion episodes")
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records))
    print("Total:", len(records), "episodes from", sum(size for _, size in results), "bytes")


if __name__ == "__main__":
    main()
