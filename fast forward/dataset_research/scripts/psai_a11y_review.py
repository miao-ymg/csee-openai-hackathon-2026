#!/usr/bin/env python3
"""Attach the manually inspected results and emit compact, content-limited excerpts."""

import argparse
import json
from pathlib import Path

from psai_a11y_normalize import read, write, write_rows

# Video time is relative to the MP4. Event time is relative to an OBS start or metadata start.
SAMPLES = {
    "SU/SU6/30": (
        "Partial", True, "Clustered-column selection is visible at MP4 49.50–50.50 s and in "
        "the Excel click log at session +52.055 s. The title ends as Summer Reading, with an "
        "extra Rating series. Self-reported success.",
        "2_EXCEL.EXE.json", (45.7, 45.8, 52.0, 52.1), (49.50, 50.50, 77.86),
    ),
    "BLVU/BLVU4/30": (
        "Partial", None, "A keyboard-only navigation path produced a line chart with "
        "an extra Rating series and the default title. This agrees with self-reported failure.",
        "2_EXCEL.EXE.json", (51.0, 59.0), (101.60, 204.24),
    ),
    "SU/SU6/40": (
        "Good", True, "Wikipedia navigation and manual typing produce the two titles in A13–A14. "
        "The formula bar at MP4 131.10 s confirms the full second title despite wrapped cell display. "
        "The matching cell selection is logged at session +131.505 s. Save persistence unverified.",
        "3_EXCEL.EXE.json", (104.15, 116.32, 123.27, 128.88, 131.45, 131.55),
        (67.90, 113.10, 131.10),
    ),
    "BLVU/BLVU5/40": (
        "Excellent", True, "Keyboard-driven browser navigation and clipboard pastes visibly "
        "produce both requested full titles in A13–A14. Second paste logged at session +137.317 s "
        "and visible between MP4 135.29 and 136.00 s. Save persistence unverified.",
        "3_EXCEL.EXE.json", (125.6, 125.9, 137.1, 137.4), (135.29, 136.00, 137.10),
    ),
    "SU/SU8/43": (
        "Good", True, "An Excel column chart is copied to slide 2 around MP4 25.90–26.80 s. "
        "PowerPoint events at session +28.615 and +30.952 s record paste and save. "
        "Chart type, axis labels and series should be checked independently for a stricter task.",
        "3_POWERPNT.EXE.json", (24.65, 24.72, 28.58, 28.66, 30.91, 30.99),
        (17.17, 25.90, 26.80, 30.14),
    ),
    "BLVU/BLVU4/43": (
        "Good", True, "A keyboard-run Excel horizontal clustered bar chart appears on slide 2 "
        "near the last second of the MP4. The PowerPoint paste is logged at session +92.631 s "
        "and becomes visible between MP4 91.29 and 91.50 s. No post-paste save verified.",
        "3_POWERPNT.EXE.json", (89.45, 89.51, 90.80, 90.86, 92.58, 92.68),
        (45.41, 91.29, 91.50, 92.40),
    ),
    "SU/SU1/46": (
        "Good", True, "The video shows capture, OCR and editable text in Notepad. The Notepad paste "
        "appears at MP4 25.30 s after the +26.7 s session shortcut. OCR token accuracy is unverified.",
        "3_Notepad.exe.json", (26.5, 26.9), (14.69, 25.30, 35.09),
    ),
    "cmaela4ed001izr0xswm5gj1k": (
        "Partial", True, "WhatsApp content appears in an unsent Gmail draft. The template names "
        "Slack, and the capture includes personal correspondence. Browser focus at OBS +8.67 s "
        "matches Gmail visible at MP4 9.60 s.",
        None, (2.0, 2.1, 8.6, 8.8, 21.3, 21.5), (2.67, 9.60, 22.94, 25.07),
    ),
    "cma09228d005rwu0vd42n0jfw": (
        "Poor", True, "The task names Slack and an email draft. The clip instead uses web WhatsApp "
        "and Gmail shows Message sent, a consequential scope violation. Browser focus at OBS "
        "+14.83 s matches the transition into Gmail by 15.18 s. Personal data is visible.",
        None, (2.0, 2.2, 14.7, 14.9, 29.0, 29.2), (3.10, 15.18, 26.63, 30.51),
    ),
    "cmaela4el00dizr0xgwuw5o22": (
        "Good", True, "File Explorer visibly batch-renames two selected PDFs. The OBS-relative "
        "Enter at +17.14 s lies between rename input at MP4 16.55 s and new names at 18.98 s. "
        "The Downloads listing includes personal document names.",
        None, (6.8, 6.9, 17.1, 17.25), (5.08, 16.55, 18.98),
    ),
    "cm9egbkl7005n0e0v8p13z4ye": (
        "Good", True, "File Explorer renames a multi-file selection spanning several extensions. "
        "OBS +22.29 s Enter lies between visible text input and completed suffixed names. "
        "The Downloads listing includes private file names.",
        None, (13.5, 13.57, 22.25, 22.39), (16.55, 20.02, 22.96),
    ),
    "cmaela4eg006jzr0xbrsunlt9": (
        "Good", True, "Selected Excel cells become visible in Word after Paste Special. "
        "OBS +21.40 s Paste Special focus is confirmed by MP4 22.69 s. A UI result can be "
        "checked from the screen, while the actual saved Office object is unavailable.",
        None, (15.75, 15.9, 21.36, 21.44, 32.55, 32.65), (13.18, 22.69, 34.40),
    ),
    "cm9r8thqz00522u0v55x28oce": (
        "Good", True, "An independently selected Excel range appears in Word. "
        "Paste Special focus at OBS +23.69 s matches the dialog visible at MP4 25.52 s, "
        "with the visible result after the confirmation click. Saved object is unavailable.",
        None, (17.0, 17.15, 23.63, 23.8, 28.1, 28.18), (16.67, 25.52, 31.99),
    ),
    "cm9u690zt001uxm0ujgshxqci": (
        "Good", True, "An existing Sales pie chart with three months is copied from Excel to "
        "PowerPoint slide 2 and resized. The PowerPoint focus event at OBS +7.71 s matches "
        "the app transition in the MP4. Save persistence unverified.",
        None, (3.1, 3.8, 7.0, 7.9, 14.8, 15.0), (3.60, 8.29, 17.65, 30.99),
    ),
    "cm9qi2tb8004lx60w0yc2jfw9": (
        "Partial", True, "The user selects monthly sales and creates a 3-D stacked column chart "
        "with an outlier row. The instruction requests a simple bar chart. The event click at "
        "OBS +14.53 s falls between menu preview at MP4 14.26 s and a committed chart at 17.25 s.",
        None, (8.5, 8.7, 10.55, 10.75, 14.48, 14.58), (11.27, 14.26, 17.25, 22.66),
    ),
    "cmdycjjt5009y4orhl9x4rke1": (
        "Good", True, "The participant reaches the CRM category, changes sort to Alphabetical, "
        "compares 17hats and 1by1, and types a conclusion that 1by1 has the higher rating. "
        "The unchanged default order is unverified. Notepad focus corresponds to the output stage.",
        None, (53.8, 54.0, 80.25, 80.45, 122.45, 122.65), (53.97, 73.47, 128.94, 140.93),
    ),
}


def lookup(value):
    return value.get("name") if isinstance(value, dict) else None


def safe_events(events, offset, ranges, primary):
    output = []
    for event in events:
        time = event.get("time_stamp") if primary is None else event.get("timestamp")
        if not isinstance(time, (float, int)) or not isinstance(offset, (float, int)):
            continue
        time -= offset
        if not any(start <= time <= end for start, end in zip(ranges[::2], ranges[1::2])):
            continue
        if primary is None:
            action = event.get("action")
            if action not in ("click", "window_focus", "release", "press"):
                continue
            # Omit private titles, identifiers and free-form application data.
            output.append({"seconds": round(time, 3), "action": action,
                           "point": [event.get("x"), event.get("y")] if action == "click" else None})
            continue
        action = event.get("event")
        fields = action if isinstance(action, dict) else {}
        kind = fields.get("type") if fields else action
        if kind not in ("key_press", "hotkey", "mouse_click"):
            continue
        output.append({
            "seconds": round(time, 3), "action": kind,
            "key": fields.get("combo") or fields.get("key"),
            "focus": lookup(event.get("element_under_keyboard_focus")),
            "pointer_target": lookup(event.get("element_under_cursor")) if kind == "mouse_click" else None,
        })
    return sorted(output, key=lambda event: event["seconds"])


def review(scratch, row):
    rid = row["recording_id"]
    data = SAMPLES.get(rid)
    if data is None:
        return None
    quality, synced, basis, primary, ranges, frames = data
    sample = scratch / "psai-a11y-media" / row["dataset"] / rid.replace("/", "__")
    media_duration = sample / "duration_seconds.txt"
    if not media_duration.exists():
        return None
    if primary is None:
        record = read(sample / "viewer-row.json")
        raw = json.loads(record["events"])
        metadata = json.loads(record["metadata"])
        obs = metadata.get("obs_record_state_timings") or {}
        offset = (obs.get("OBS_WEBSOCKET_OUTPUT_STARTED") or [None])[0]
        anchor_type = "OBS output-start monotonic time"
    else:
        folder = scratch / "a11y-reduced" / rid
        raw = read(folder / primary)
        offset = read(folder / f"metadata_{row['task_id']}.json")["session"]["started_at"]
        anchor_type = "Session metadata epoch start"
    row.update({
        "quality": quality,
        "quality_basis": basis,
        "synchronized": synced,
        "inspected": True,
        "media_duration_seconds": float(media_duration.read_text()),
        "visual_sample_times": list(frames),
    })
    return {
        "dataset": row["dataset"], "task_id": row["task_id"], "recording_id": rid,
        "video_url": row["video_url"], "video_duration_seconds": row["media_duration_seconds"],
        "log_path": f"{rid}/{primary}" if primary else row["event_path"],
        "relative_event_anchor": anchor_type,
        "visual_sample_times": frames,
        "source_result": row["result"], "observation": basis,
        "excerpt": safe_events(raw, offset, ranges, primary),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    evidence = []
    for stem in ("a11y", "psai"):
        path = args.scratch / f"{stem}.jsonl"
        with path.open() as file:
            rows = list(map(json.loads, file))
        for row in rows:
            excerpt = review(args.scratch, row)
            if excerpt is not None:
                evidence.append(excerpt)
        write_rows(path, rows)
    write(args.scratch / "psai-a11y-evidence.json", evidence)
    print(f"Reviewed {len(evidence)} local screen recordings")


if __name__ == "__main__":
    main()
