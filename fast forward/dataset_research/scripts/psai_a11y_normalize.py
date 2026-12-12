#!/usr/bin/env python3
"""Build normalized PSAI and A11y-CUA recording rows and audit summaries."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median
import subprocess

from psai_a11y_fetch import A11Y, PSAI, REDUCED, REVISIONS, VIEWER, link, number, positive_duration

A11Y_ACTORS = {"BLVU": "human", "SU": "human", "Claude-Sonnet-4.5": "ai",
               "Qwen3-VL-32B-Instruct": "ai"}
A11Y_MOUSE = {"mouse_click", "click"}
A11Y_KEYS = {"key_press", "key_release", "hotkey", "keydown", "keyup", "keypress"}
CREDENTIAL = re.compile(r'(\b(?:user\s?name|password)\s+(?:is\s+)?)(["“])[^"”]+["”]', re.I)


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_rows(path, rows):
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=file)


def redact(text):
    return CREDENTIAL.sub(r'\1"[study credential redacted]"', text) if text else text


def full_tree(output, repo):
    return {entry["path"]: entry for entry in read(output / f"{repo.split('/')[-1]}-tree-full.json")
            if entry["type"] == "file"}


def compare_a11y_release(root, full):
    command = ["git", "-C", str(root)]
    revision = subprocess.check_output([*command, "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISIONS[REDUCED]:
        raise ValueError(f"Reduced A11y-CUA must be at {REVISIONS[REDUCED]}")
    raw = subprocess.check_output([*command, "ls-tree", "-r", "-z", "HEAD"])
    reduced = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        info, path = entry.split(b"\t", 1)
        name = path.decode()
        if name.endswith((".json", ".html")):
            reduced[name] = info.split()[-1].decode()
    rich = {path: info["oid"] for path, info in full.items() if path.endswith((".json", ".html"))}
    if rich != reduced:
        raise ValueError("Full and Reduced A11y-CUA structured file inventories differ")
    return len(rich)


def parse_events(path):
    try:
        payload = read(path)
    except (OSError, ValueError):
        return None
    if isinstance(payload, dict):
        payload = payload.get("events", payload.get("interactions"))
    if not isinstance(payload, list):
        return None
    return [event for event in payload if isinstance(event, dict)]


def event_type(event):
    detail = event.get("event")
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        return detail.get("type")
    return event.get("type") or event.get("action")


def event_has_timestamp(event):
    return any(number(event.get(key)) for key in ("timestamp", "ts", "time_stamp"))


def apps_and_logs(root, folder, apps):
    app_names = sorted({app.get("app", "") for app in apps} - {""}, key=str.lower)
    desktop = []
    web = []
    for app in apps:
        name = app.get("log_file")
        if name and (root / folder / name).is_file():
            desktop.append(f"{folder}/{name}")
        for tab in app.get("tabs") or []:
            name = Path(tab.get("file") or "").name
            if name and (root / folder / "web_logs" / name).is_file():
                web.append(f"{folder}/web_logs/{name}")
    return app_names, sorted(set(desktop)), sorted(set(web))


def a11y_rows(output, root):
    tree = full_tree(output, A11Y)
    structured_matches = compare_a11y_release(root, tree)
    files_by_session = defaultdict(set)
    for path in tree:
        parts = path.split("/")
        if len(parts) >= 4 and parts[0] in A11Y_ACTORS and parts[2].isdigit():
            files_by_session["/".join(parts[:3])].add(path)
    rows = []
    tasks = {}
    discrepancies = Counter()
    for path in sorted(root.glob("*/*/*/metadata_*.json")):
        folder = path.parent.relative_to(root).as_posix()
        group, participant, task_id = folder.split("/")
        actor = A11Y_ACTORS.get(group)
        if actor is None:
            continue
        metadata = read(path)
        task = metadata["task"]
        session = metadata["session"]
        if str(task["task_id"]) != task_id:
            raise ValueError(f"Task ID conflict in {folder}")
        paths = files_by_session[folder]
        description = redact(task.get("instruction"))
        task_context = redact(task.get("context"))
        if any(source != redacted for source, redacted in (
            (task.get("instruction"), description), (task.get("context"), task_context)
        )):
            discrepancies["credential_redaction_recordings"] += 1
        if task_id not in tasks or group == "SU" and participant == "SU1":
            tasks[task_id] = {
                "task_id": task_id, "description": description, "title": task.get("task_title"),
                "category": task.get("task_group"), "context": task_context,
                "source_url": link(REDUCED, "blob", path.relative_to(root).as_posix()),
            }
        app_names, desktop, web = apps_and_logs(root, folder, session.get("applications") or [])
        events_by_path = {event_path: parse_events(root / event_path)
                          for event_path in desktop + web}
        unparsed = sum(events is None for events in events_by_path.values())
        discrepancies["unparsed_referenced_logs"] += unparsed
        discrepancies["unlisted_disk_files"] += sum(event_path not in paths for event_path in events_by_path)
        desktop_events = [event for log in desktop for event in events_by_path[log] or []]
        web_events = [event for log in web for event in events_by_path[log] or []]
        events = desktop_events + web_events
        event_kinds = Counter(event_type(event) or "unknown" for event in events)
        quality = "Unknown"
        basis = "Session metadata and interaction payloads parsed; screen media not viewed."
        if not events and not unparsed:
            quality = "Poor"
            basis = "Metadata identifies the goal; referenced records contain no interaction events."
        video_path = f"{folder}/screen.mp4"
        video = video_path in paths
        desc = (description or "").lower()
        bare_apps = set(app_names) - {"explorer.exe", "SearchHost.exe", "TextInputHost.exe"}
        label = task.get("success")
        any_mouse = bool(event_kinds.keys() & A11Y_MOUSE)
        any_keys = bool(event_kinds.keys() & A11Y_KEYS)
        timestamped = any(event_has_timestamp(event) for event in events)
        rows.append({
            "dataset": "A11y-CUA", "configuration": "session", "split": None,
            "task_id": task_id, "recording_id": folder, "actor": actor,
            "demonstrator_id": participant if actor == "human" else None,
            "application": "; ".join(app_names) or None, "os": "Windows",
            "description": description, "category": task.get("task_group"),
            "subcategory": task.get("task_title"), "difficulty": task.get("difficulty_after"),
            "cross_application": len(bare_apps) > 1, "video": video, "mouse": any_mouse or (
                None if unparsed else False),
            "keyboard": any_keys or (None if unparsed else False),
            "timestamped": timestamped or (None if unparsed else False),
            "screenshots": any(p.endswith((".png", ".jpg", ".jpeg")) for p in paths),
            "dom": any(p.endswith(".html") and "/web_logs/" in p for p in paths),
            "accessibility": any(p.endswith("_a11y_tree.json") for p in paths),
            "sop": False, "human_explanation": None, "expected_outcome": None,
            "objective_ground_truth": False, "synchronized": None,
            "duration_seconds": positive_duration(session.get("started_at"), session.get("ended_at")),
            "duration_basis": "Session metadata start/end timestamps",
            "steps": len(desktop_events) if not unparsed else None,
            "result": "success" if label is True else "failure" if label is False else "unlabeled",
            "video_bytes": tree[video_path]["size"] if video else None,
            "video_path": video_path if video else None, "event_path": (desktop + web or [None])[0],
            "video_url": link(A11Y, "resolve", video_path) if video else None,
            "event_url": link(REDUCED, "resolve", (desktop + web)[0]) if (desktop + web) else None,
            "source_url": link(A11Y, "tree", folder),
            "metadata_url": link(REDUCED, "resolve", path.relative_to(root).as_posix()),
            "quality": quality, "quality_basis": basis,
            "condition": group if actor == "human" else participant,
            "recording_group": group,
            "audio": any(p.endswith(".wav") for p in paths),
            "desktop_event_count": len(desktop_events),
            "web_event_count": len(web_events),
            "desktop_event_paths": desktop,
            "web_event_paths": web,
            "desktop_trace": bool(desktop_events),
            "web_trace": bool(web_events),
            "event_type_counts": dict(event_kinds),
            "notes": "Human outcomes are self-reported; agent outcomes are study adjudications."
            if actor == "human" else "Agent outcomes are study adjudications; assistive Qwen failures include trace loss.",
            "requires_login": "password" in desc or "log in" in desc or "sign in" in desc or "login" in desc,
            "task_context": task_context,
            "outcome_basis": "human self-report" if actor == "human" else "study manual adjudication",
        })
    if len(rows) != 1320 or len(tasks) != 60:
        raise ValueError(f"Expected 1320 sessions and 60 tasks, read {len(rows)} and {len(tasks)}")
    if len(tree) != 16517:
        raise ValueError(f"Expected 16517 full-repository files, read {len(tree)}")
    discrepancies["structured_files_with_identical_git_oid"] = structured_matches
    return rows, tasks, dict(discrepancies), tree


def psai_rows(output, base):
    source = output / "psai-projected.json"
    if not source.exists():
        source = base / source.name
    raw = read(source)
    if len(raw) != 3267:
        raise ValueError(f"Expected 3267 PSAI source rows, read {len(raw)}")
    if (output / "psai-row-detail.json").exists():
        detail_source = read(output / "psai-row-detail.json")
    else:
        detail_source = [row for page in sorted((output / "psai-pages").glob("*.json"))
                         for row in read(page)]
    detail = {row["row_id"]: row for row in sorted(detail_source, key=lambda row: -row["row_index"])}
    tree = full_tree(output, PSAI)
    video_paths = {path for path in tree if path.startswith("videos/") and path.endswith(".mp4")}
    dom_paths = {path for path in tree if path.startswith("dom_snaps/") and path.endswith(".zip")}
    rows = []
    seen = set()
    for index, row in enumerate(raw):
        recording_id = row["unique_data_id"]
        if recording_id in seen:
            continue
        seen.add(recording_id)
        video_path = row["video_file"]
        dom_path = row["dom_snaps_file"]
        evidence = detail.get(recording_id, {})
        offset = evidence.get("row_index", index)
        viewer_url = (
            f"{VIEWER}?dataset=anaisleila%2Fcomputer-use-data-psai"
            f"&config=default&split=train&offset={offset}&length=1"
        )
        data_studio = (
            f"https://huggingface.co/datasets/{PSAI}/viewer/default/train"
            f"?row={offset}"
        )
        screenshot_count = evidence.get("screenshot_count")
        reasoning_count = evidence.get("reasoning_count")
        rows.append({
            "dataset": "PSAI", "configuration": "default", "split": "train",
            "task_id": row["taskId"], "recording_id": recording_id, "actor": "human",
            "demonstrator_id": None, "application": row["application_website"],
            "os": evidence.get("capture_system") or row["os"],
            "original_os_requirement": row["os"],
            "description": row["task_name"], "category": row["category"],
            "subcategory": "; ".join(row["subCategory"]), "difficulty": row["difficulty"],
            "cross_application": row["appType"] == "MULTI_APP",
            "video": video_path in video_paths, "mouse": evidence.get("mouse"),
            "keyboard": evidence.get("keyboard"), "timestamped": evidence.get("timestamped"),
            "screenshots": screenshot_count > 0 if screenshot_count is not None else None,
            "screenshot_count": screenshot_count, "dom": dom_path in dom_paths,
            "accessibility": evidence.get("event_accessibility"), "sop": False,
            "human_explanation": None, "reasoning_count": reasoning_count, "expected_outcome": None,
            "objective_ground_truth": False, "synchronized": None,
            "duration_seconds": evidence.get("duration_seconds"),
            "duration_basis": evidence.get("duration_basis"),
            "steps": evidence.get("event_count"), "result": "unlabeled",
            "video_bytes": tree.get(video_path, {}).get("size"), "video_path": video_path,
            "event_path": f"default/train row {offset} / events" if evidence.get("event_count", 1) != 0 else None,
            "video_url": link(PSAI, "resolve", video_path) if video_path in video_paths else None,
            "event_url": viewer_url if evidence.get("event_count", 1) != 0 else None,
            "dom_url": link(PSAI, "resolve", dom_path) if dom_path in dom_paths else None,
            "dom_path": dom_path or None, "source_url": data_studio,
            "quality": "Unknown", "quality_basis": "Author-attributed human vendor; media not reviewed.",
            "requires_login": {"yes": True, "no": False}.get(row["requires_login"]),
            "notes": "Completed upload time does not establish task success or person identity.",
            "viewer_row_index": offset,
            "benchmark": row["benchmark"], "actor_basis": "dataset authors",
            "completed_at": evidence.get("completed_at") or row.get("completedAt"),
            "evidence_inspected": bool(evidence),
        })
    if len(seen) != 3167 or len({row["task_id"] for row in rows}) != 2700:
        raise ValueError("Unexpected PSAI capture/template deduplication")
    if len(video_paths) != 3167 or len(dom_paths) != 1766:
        raise ValueError("Unexpected PSAI modality path counts")
    for row in rows:
        if not row["video"]:
            raise ValueError(f"No matching Hub video for {row['recording_id']}")
    return rows, tree


def summarize(rows, tree):
    modalities = ("video", "mouse", "keyboard", "timestamped", "screenshots", "dom",
                  "accessibility", "desktop_trace", "web_trace", "audio")
    durations = [row["duration_seconds"] for row in rows if row["duration_seconds"] is not None]
    bytes_ = [row["video_bytes"] for row in rows if row["video_bytes"] is not None]
    def extent(items):
        return {"count": len(items), "min": min(items), "median": median(items), "max": max(items),
                "sum": sum(items)} if items else {"count": 0}
    task_counts = Counter(row["task_id"] for row in rows)
    return {
        "unique_recordings": len(rows),
        "unique_tasks": len(task_counts),
        "task_ids_with_multiple_recordings": sum(count > 1 for count in task_counts.values()),
        "recordings_for_repeated_task_ids": sum(count for count in task_counts.values() if count > 1),
        "human_demonstrators": len({row["demonstrator_id"] for row in rows if row["demonstrator_id"]})
        or None,
        "actors": dict(Counter(row["actor"] for row in rows)),
        "results": dict(Counter(row["result"] for row in rows)),
        "video_by_actor": dict(Counter(row["actor"] for row in rows if row["video"])),
        "video_timestamped_by_actor": dict(Counter(row["actor"] for row in rows
                                                   if row["video"] and row["timestamped"])),
        "modalities": {modality: dict(Counter(str(row.get(modality)).lower() for row in rows))
                       for modality in modalities if any(modality in row for row in rows)},
        "duration_seconds": extent(durations),
        "duration_basis": dict(Counter(row["duration_basis"] or "unknown" for row in rows
                                      if row["duration_seconds"] is not None)),
        "video_bytes": extent(bytes_),
        "published_snapshot_bytes": sum(item["size"] for item in tree.values()),
        "published_extensions": dict(Counter(Path(path).suffix for path in tree)),
        "screenshots_total": sum(row.get("screenshot_count") or 0 for row in rows),
        "reasoning_rows": sum((row.get("reasoning_count") or 0) > 0 for row in rows),
        "total_steps": sum(row["steps"] or 0 for row in rows),
        "total_web_event_count": sum(row.get("web_event_count") or 0 for row in rows),
        "applications": dict(Counter(row["application"] or "unknown" for row in rows)),
        "os": dict(Counter(row["os"] or "unknown" for row in rows)),
        "source_categories": dict(Counter(row["category"] or "unknown" for row in rows)),
        "source_subcategories": dict(Counter(row["subcategory"] or "unknown" for row in rows)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--previous-cache", type=Path)
    parser.add_argument("--a11y-clone", type=Path)
    parser.add_argument("--mode", choices=["psai", "a11y", "both"], default="both")
    args = parser.parse_args()
    output = args.output
    if args.mode in ("a11y", "both"):
        rows, tasks, discrepancies, tree = a11y_rows(output, args.a11y_clone or output / "a11y-reduced")
        write_rows(output / "a11y.jsonl", rows)
        write(output / "a11y-tasks.json", tasks)
        facts = summarize(rows, tree)
        facts["metadata_and_log_discrepancies"] = discrepancies
        facts["groups"] = {
            group: summarize([row for row in rows if row["recording_group"] == group], {})
            for group in A11Y_ACTORS
        }
        write(output / "a11y-facts.json", facts)
    if args.mode in ("psai", "both"):
        rows, tree = psai_rows(output, args.previous_cache or output)
        write_rows(output / "psai.jsonl", rows)
        write(output / "psai-facts.json", summarize(rows, tree))


if __name__ == "__main__":
    main()
