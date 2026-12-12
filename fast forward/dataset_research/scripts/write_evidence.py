#!/usr/bin/env python3
"""Build top-workflow evidence folders and minimal retrieval instructions."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from assemble import HERE, load_csv, write_csv
from write_reports import WORKFLOW_OBSERVATIONS, counts, evidence_first, recording_order, source_outcome, wrap


STATE_GRAPHS = {
    "pending-order-follow-up": [
        "Desk --> Locate", "Locate -->|keyword search| Detail",
        "Locate -->|status and customer filters| Detail", "Detail --> Notes",
        "Notes --> HistoricalSubmit", "HistoricalSubmit --> History",
        "Notes -. Requires scoped approval in prototype .-> HistoricalSubmit",
        "Detail -. Missing evidence .-> Clarify",
    ],
    "period-report": [
        "ReportsMenu --> ReportForm", "ReportForm -->|relative period resolved| Dates",
        "ReportForm -->|explicit range| Dates", "Dates --> Results",
        "ReportForm -. Period unknown .-> Clarify", "Results -. Verify date and report kind .-> ReceiptCheck",
    ],
    "refund-request": [
        "Account --> OrderHistory", "OrderHistory -->|next page when necessary| Purchase",
        "Purchase -->|capture order and item evidence| ContactForm", "ContactForm --> DraftEntered",
        "ContactForm -. Text unclear .-> Clarify", "DraftEntered -. User reviews draft .-> Handoff",
    ],
    "stock-receipt": [
        "Catalog --> FindExactSku", "FindExactSku --> StockForm", "StockForm --> EnterQuantity",
        "EnterQuantity --> Save", "Save --> QuantityAndStatus",
        "QuantityAndStatus -. Status inconsistent .-> StopAndExplain",
    ],
    "issue-draft-and-assignment": [
        "FindProject --> Issues", "Issues --> Composer", "Composer --> Title",
        "Title -->|explicit owner and date| Assignment", "Assignment --> SavedIssue",
        "Title -->|basic issue variant| SavedIssue", "SavedIssue -. Compare field values .-> Readback",
    ],
    "web-data-to-sheet": [
        "WebSource --> IdentifyCells", "IdentifyCells -->|read and manually type| Spreadsheet",
        "IdentifyCells -->|copy and paste| Spreadsheet", "IdentifyCells -->|CSV variant| ExportImport",
        "ExportImport --> Spreadsheet", "Spreadsheet --> TargetRange",
        "TargetRange -. Confirm exact fields and overwrite scope .-> InspectCells",
    ],
    "spreadsheet-chart": [
        "DataRange --> InsertMenu", "InsertMenu --> ChartType", "ChartType --> Chart",
        "Chart -. Validate range and series .-> Readback",
        "Readback -. Extra series or wrong type .-> CorrectOrAsk",
    ],
    "tracking-entry": [
        "Orders --> MatchOrder", "MatchOrder --> ShipmentForm",
        "ShipmentForm --> CarrierTrackingNumber", "CarrierTrackingNumber --> SubmitShipment",
        "SubmitShipment --> VisibleShipment", "CarrierTrackingNumber -. Preview and approve scope .-> SubmitShipment",
    ],
    "bestsellers-report": [
        "Reports --> Bestsellers", "Bestsellers --> Period", "Period --> ReportRows",
        "ReportRows -->|product goal| ReadTopProduct", "ReportRows -->|brand goal| AggregateBrand",
        "Bestsellers -. Goal ambiguous .-> Clarify",
    ],
    "product-review-evidence": [
        "Reports --> ProductLookup", "ProductLookup --> Reviews", "Reviews --> ReadVisibleEvidence",
        "ReadVisibleEvidence -. Summarize selected direction .-> Draft",
        "Reviews -. Positive versus negative unclear .-> Clarify",
    ],
    "sheet-to-slide": [
        "Chart --> Clipboard", "Chart --> ImageExport", "Clipboard --> Slide",
        "ImageExport --> Slide", "Slide --> Insert", "Insert --> RenderedSlide",
        "Slide -. Confirm destination and effect .-> Insert",
    ],
    "review-follow-up": [
        "ReviewQueue --> Thread", "Thread --> LatestAuthorResponse",
        "LatestAuthorResponse -->|substantive reply| ThankYou",
        "LatestAuthorResponse -->|no reply| Reminder",
        "ThankYou --> Posted", "Reminder --> Posted", "Thread -. Conflicting context .-> Clarify",
    ],
}


def read_json(path):
    if path and path.is_file():
        try:
            return json.loads(path.read_bytes())
        except (ValueError, OSError):
            pass
    return None


def source_traces(cache, seed, legacy):
    files = {}
    local = HERE.parent.parent / "wonderbread-sample"
    local_manifest = read_json(local / "source-manifest.json") or {}
    for item in local_manifest.get("demos", []):
        asset = next((asset for asset in item["assets"] if asset["path"].endswith("trace.json")), None)
        if asset:
            files[item["demo"]] = local / asset["path"]
    for search in (cache / "wonderbread-evidence", seed / "wb-chosen"):
        for path in search.rglob("*.json"):
            if re.fullmatch(r"\d+ @ \d{4}(?:-\d{2}){5}(?: \(1\))?", path.stem):
                files[path.stem] = path
    for folder in legacy:
        for index in folder.glob("*-index.json"):
            data = read_json(index) or {}
            key = next((data.get(field) for field in ("workflow_id", "name", "folder_name", "demo_id", "recording_id")
                        if data.get(field)), None)
            raw = index.with_name(index.name.removesuffix("-index.json") + ".json")
            if key and re.fullmatch(r"\d+ @ .*", key) and raw.is_file():
                files[key] = raw
    return files


def action_target(element):
    allowed = {
        "sales", "orders", "reports", "view", "search", "search by keyword", "filters", "apply filters",
        "notify customer by email", "submit comment", "my account", "my orders", "contact us", "issues",
        "new issue", "create issue", "ship", "add tracking number", "submit shipment", "products", "catalog",
        "save", "show report", "bestsellers", "comment", "reviews", "pending", "status", "review requests for you",
        "new merge request", "edit", "save changes", "previous", "next", "date", "quantity", "in stock",
    }
    for key in ("label", "text", "placeholder"):
        value = " ".join(str(element.get(key) or "").split()).lower()
        if value in allowed:
            return value
    return element.get("tag") if element.get("tag") in (
        "a", "button", "input", "select", "textarea", "span"
    ) else None


def wonderbread_events(path):
    data = read_json(path)
    if not data:
        return None
    trace = data.get("trace", []) if isinstance(data, dict) else data
    if isinstance(trace, str):
        try:
            trace = json.loads(trace)
        except ValueError:
            return None
    if not isinstance(trace, list):
        return None
    events, last_page = [], None
    for index, event in enumerate(trace):
        if not isinstance(event, dict):
            continue
        datum = event.get("data") or {}
        seconds = datum.get("secs_from_start")
        if event.get("type") == "state" and datum.get("url"):
            route = urlparse(datum["url"]).path
            if route != last_page:
                # The path keeps operational structure while omitting internal IDs and auth paths.
                route = re.sub(r"/(key|token)/[^/]+", r"/\1/<omitted>", route)
                route = re.sub(r"/\d+(?=/|$)", "/<id>", route)
                events.append({"index": index, "t_seconds": round(seconds, 3) if seconds is not None else None,
                               "kind": "visible route sample", "route": route})
                last_page = urlparse(datum["url"]).path
        if event.get("type") != "action":
            continue
        field = (datum.get("element_attributes") or {}).get("element")
        if isinstance(field, str):
            try:
                field = json.loads(field)
            except ValueError:
                field = None
        target = action_target(field) if isinstance(field, dict) else None
        events.append({"index": index, "t_seconds": round(seconds, 3) if seconds is not None else None,
                       "kind": datum.get("type"), "target_label_or_tag": target})
    return events[:60]


def a11y_events(reduced, row):
    paths = sorted((reduced / row["recording_id"]).glob("[0-9]_*.json"))
    samples = []
    for path in paths:
        if path.name.endswith("_a11y_tree.json"):
            continue
        data = read_json(path)
        if not isinstance(data, list):
            continue
        grouped = []
        start = next((item.get("timestamp") for item in data if isinstance(item.get("timestamp"), (float, int))), None)
        for event in data:
            payload = event.get("event") or {}
            kind = payload.get("type") if isinstance(payload, dict) else payload
            if not isinstance(kind, str) or not any(token in kind for token in ("click", "key", "drag", "scroll")):
                continue
            t = event.get("timestamp")
            grouped.append({"kind": kind, "t_seconds_from_first_event_in_file":
                            round(t - start, 3) if start is not None and isinstance(t, (int, float)) else None})
        if grouped:
            samples.append({"event_member": str(path.relative_to(reduced)), "events": grouped[:16]})
    return samples or None


def marble_events(seed, row):
    path = seed / f"data-{row['configuration']}-rollouts-{row['recording_id']}.json.raw"
    data = read_json(path)
    if data:
        return [{"t_ms": event.get("t_ms"), "kind": event.get("type"), "target": event.get("target")}
                for event in data.get("events", [])]
    return None


def psai_events(cache, row):
    path = cache / "psai-samples" / f"{row['recording_id']}.json"
    data = read_json(path)
    if not isinstance(data, dict):
        return None
    events = data.get("events")
    if isinstance(events, str):
        try:
            events = json.loads(events)
        except ValueError:
            return None
    if isinstance(events, dict):
        events = events.get("events")
    if not isinstance(events, list):
        return None
    return [{"kind": event.get("type") or event.get("event") or event.get("action"),
             "timestamp": event.get("timestamp") or event.get("time")}
            for event in events[:30] if isinstance(event, dict)]


def short_rows(demos, limit):
    candidate_pool = [r for r in demos if r["actor"] in ("human", "synthetic")]
    ordered = sorted(candidate_pool or demos, key=recording_order)
    chosen = []
    selected_tasks = set()
    for demo in ordered:
        if demo["task_key"] not in selected_tasks:
            chosen.append(demo)
            selected_tasks.add(demo["task_key"])
        if len(chosen) == limit:
            return chosen
    return (chosen + [r for r in ordered if r not in chosen])[:limit]


def retrieve_note(dataset, relative_root):
    descriptions = {
        "WONDERBREAD": f"Use the exact archive member paths with the [selective media helper]({relative_root}scripts/wonderbread_archives.py). "
        "From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. "
        "For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.",
        "A11y-CUA": "Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.",
         "PSAI": f"Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix]({relative_root}psai_a11y_appendix.md).",
        "Marble examples": "Download the named JSON and recording directly from the pinned organizer repository.",
    }
    return descriptions.get(dataset, "Retrieve the named source archive member via its public archive metadata.")


def asset_path(field, url):
    return f"`{field}` · [source]({url})" if field and url else f"`{field}`" if field else "Unverified"


def generate_folders(base, cache, seed, traces, ranked, by_task, by_demo):
    media = read_json(HERE / "scripts/psai_a11y_verified_samples.json")
    if not isinstance(media, list):
        media = read_json(cache / "psai-a11y-evidence.json")
    media_by_id = {row["recording_id"]: row for row in media} if isinstance(media, list) else {}
    for rank in ranked[:10]:
        name, slug = rank["workflow_family"], rank["proposal_slug"]
        tasks, demos = by_task[name], by_demo[name]
        output = base / "top_10_workflow_evidence" / slug
        output.mkdir(parents=True, exist_ok=True)
        picked = short_rows(demos, 4)
        raw_demos = []
        for demo in sorted(demos, key=recording_order):
            rec_id = demo["recording_id"]
            dataset = demo["dataset"]
            if dataset == "WONDERBREAD":
                events = wonderbread_events(traces.get(rec_id))
            elif dataset == "A11y-CUA":
                # BLVU and standard interaction styles can be reviewed as separate local event files.
                events = a11y_events(cache / "a11y-reduced", demo)
            elif dataset == "Marble examples":
                events = marble_events(seed, demo)
            elif dataset == "PSAI":
                events = psai_events(cache, demo)
            else:
                events = None
            media_check = media_by_id.get(rec_id)
            if not events and media_check:
                events = [{"relative_anchor": media_check["relative_event_anchor"], "events": media_check["excerpt"]}]
            if not events or demo["actor"] == "ai":
                continue
            raw_demos.append({
                "dataset": dataset, "task_id": demo["task_id"], "recording_id": rec_id,
                "demonstrator_id": demo["demonstrator_id"], "result": demo["result"], "quality": demo["quality"],
                "source": demo["event_url"] or demo["source_url"], "video_source": demo["video_url"],
                "event_member": demo["event_path"], "quality_basis": demo["quality_basis"],
                "events": events,
                "media_observation": media_check["observation"] if media_check else None,
                "sample_video_seconds": media_check["visual_sample_times"] if media_check else None,
            })
            if len(raw_demos) == 4:
                break
        if not raw_demos:
            # Keep source pointers for every selected recording while retaining the distinction.
            raw_demos = [{
                "dataset": demo["dataset"], "task_id": demo["task_id"], "recording_id": demo["recording_id"],
                "event_member": demo["event_path"], "source": demo["event_url"] or demo["source_url"],
                "video_source": demo["video_url"], "events": None,
                "quality_basis": "Only indexed source pointers in the generated excerpt.",
            } for demo in picked]
        verified_ids = {row["recording_id"] for row in raw_demos if row.get("events")}
        if verified_ids:
            fresh = [demo for demo in sorted(demos, key=recording_order) if demo["recording_id"] in verified_ids]
            picked = short_rows(fresh, 3) + [demo for demo in picked if demo["recording_id"] not in verified_ids][:1]
        (output / "trace_examples.jsonl").write_text("".join(
            json.dumps(row, ensure_ascii=False) + "\n" for row in raw_demos), encoding="utf-8")
        task_fields = ("dataset configuration task_id original_description description expected_output expected_final_state "
                       "ground_truth source_url supporting_url").split()
        write_csv(output / "task_examples.csv", evidence_first(tasks, demos), task_fields)
        ref_id, ref = source_outcome(tasks, demos)
        observed, topology, inference = WORKFLOW_OBSERVATIONS.get(slug, (rank["learning"], rank["build"], rank["limit"]))
        lines = [
            f"# {name}", "", counts(rank) + ".", "",
            f"**Use case.** {rank['use_case']}", "", f"**Observed.** {observed}",
            "", f"**Workflow structure.** {topology}", "", f"**Interpretation and boundaries.** {inference}",
            "", f"**Evaluation.** {rank['deterministic']} "
            + (f"The source reference in task {ref_id} is {ref}." if ref_id else ref),
            "", "## Representative recordings", "",
            "| Task | Recording ID | Media | Events | Quality and outcome |",
            "|---|---|---|---|---|",
        ]
        for demo in picked:
            lines.append("| " + " | ".join([
                str(demo["task_id"]), wrap(demo["recording_id"]),
                asset_path(demo["video_path"], demo["video_url"]),
                asset_path(demo["event_path"], demo["event_url"]),
                wrap(f'{demo["quality"]}; {demo["result"] or "unlabeled"}. {demo["quality_basis"]}'),
            ]) + " |")
        lines += [
            "", f"Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). "
            f"{len(verified_ids)} sampled traces include compact observed events. The excerpts omit typed values, "
            "screenshots, and incidental account data.", "",
            "## Retrieval", "",
        ]
        for dataset in dict.fromkeys(demo["dataset"] for demo in picked):
            lines.append("- " + retrieve_note(dataset, "../../"))
        lines += [
            "", f"**Marble.** {rank['trigger']} {rank['handoff']}",
            "", f"**Langfuse.** {rank['deterministic']} {rank['judge']} Use separate human timing labels.",
            "", f"**Implementation estimate.** {rank['effort']}. {rank['limit']}",
        ]
        for record in raw_demos:
            if record.get("media_observation"):
                lines += ["", f"**Frame check for {record['recording_id']}.** {record['media_observation']}"]
        if slug in STATE_GRAPHS:
            lines += [
                "", "## Generalized state graph", "",
                "Solid paths summarize observed sequences or published variants. Dotted transitions are proposed "
                "prototype behavior to test with new inputs.", "",
                "```mermaid", "flowchart LR", *("    " + edge for edge in STATE_GRAPHS[slug]), "```",
            ]
        lines += ["", "[Back to the ranked shortlist](../../ranked_workflows.md)", ""]
        (output / "README.md").write_text("\n".join(lines), encoding="utf-8")


def plan(base, ranked, by_task, by_demo):
    lines = [
        "# Minimum demonstration retrieval plan", "",
        "Start with a small subset of the top five scored workflow families. Media bytes are published uncompressed file sizes. "
        "ZIP ranges transfer the requested compressed member plus a shared directory and header overhead. "
        "Fetch event logs first and play the selected videos only as needed. An extraction holdout tests recipe reconstruction. "
        "Product and timing holdouts need distinct fixtures and new permission or timing labels.", "",
    ]
    for rank in ranked[:5]:
        name, slug = rank["workflow_family"], rank["proposal_slug"]
        tasks, demos = by_task[name], by_demo[name]
        lines += [f"## {rank['rank']}. {name}", "", rank["learning"], ""]
        if slug == "pending-order-follow-up":
            # Preserve the splits in the team's previously produced retrieval seed.
            planned = [
                ("Learning", "494 @ 2023-12-30-23-48-17"),
                ("Learning", "495 @ 2023-12-30-23-49-26"),
                ("Development", "494 @ 2024-01-07-17-31-39"),
                ("Held-back extraction", "495 @ 2024-01-06-21-17-23"),
            ]
            demo_ids = {demo["recording_id"]: demo for demo in demos}
            roles = [(role, demo_ids[recording_id]) for role, recording_id in planned]
        elif slug == "web-data-to-sheet":
            audited_ids = {"BLVU/BLVU5/40", "SU/SU6/40"}
            audited = sorted((demo for demo in demos if demo["recording_id"] in audited_ids), key=recording_order)
            others = [demo for demo in sorted(demos, key=recording_order) if demo["dataset"] == "PSAI"]
            roles = [("Learning", demo) for demo in audited] + [("Held-back extraction", demo) for demo in others[:1]]
        elif slug == "stock-receipt":
            matching = {demo["recording_id"]: demo for demo in demos}
            contrast = [
                ("Learning", "768 @ 2024-01-04-20-15-19"),
                ("Negative development case", "768 @ 2023-12-31-04-23-22"),
            ]
            held = next(demo for demo in sorted(demos, key=recording_order) if demo["task_id"] != "768")
            roles = [(role, matching[recording_id]) for role, recording_id in contrast] + [("Held-back extraction", held)]
        else:
            picked = short_rows(demos, 3)
            roles = [(role if demo["result"] != "failure" else "Negative development case", demo)
                     for role, demo in zip(("Learning", "Development", "Held-back extraction"), picked)]
        picked = [demo for _, demo in roles]
        if len(picked) < 3:
            lines += ["The indexed source provides fewer than three representative recordings for this candidate.", ""]
        for dataset in dict.fromkeys(demo["dataset"] for demo in picked):
            lines.append("- " + retrieve_note(dataset, ""))
        lines += [
            "", "| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |",
            "|---|---|---|---|---|---|",
        ]
        by_key = {task["task_key"]: task for task in tasks}
        for role, demo in roles:
            task = by_key[demo["task_key"]]
            _, expected = source_outcome([task], [demo])
            if demo["dataset"] == "A11y-CUA" and demo["task_id"] == "40":
                expected = "The two matching titles appear in workbook cells A13–A14. Verify cell values and persistence separately."
            if demo["result"] == "failure":
                expected += " This capture failed the referenced outcome check."
            lines.append("| " + " | ".join([
                role, f'{demo["dataset"]} / {demo["task_id"]}', wrap(demo["recording_id"]),
                asset_path(demo["video_path"], demo["video_url"]) + " · " +
                (f'{int(float(demo["video_bytes"])):,}' if demo["video_bytes"] else "Unknown"),
                asset_path(demo["event_path"], demo["event_url"]) + " · " +
                (f'{int(float(demo["event_bytes"])):,}' if demo["event_bytes"] else "Unknown"),
                wrap(expected),
            ]) + " |")
        lines += ["", f"[Full evidence folder](top_10_workflow_evidence/{slug}/README.md)", ""]
    lines += [
        "## Retrieval sanity checks", "",
        "- Match the complete recording ID and file member path. When an original WONDERBREAD ZIP member includes an alias suffix, use it verbatim.",
        "- Read the exact WebArena or study instruction before deciding whether the run completed. Apparent UI success can coexist with a wrong field.",
        "- Check final GUI state and benchmark result separately. Use at least two unambiguous media/action anchors before marking alignment verified.",
        "- Keep training traces out of held-out prototype cases. Rebuild the smallest needed screen surface with fictional data.", "",
    ]
    (base / "demonstration_retrieval_plan.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("seed", type=Path)
    parser.add_argument("--research", type=Path, default=HERE)
    parser.add_argument("--legacy-traces", type=Path, action="append", default=[])
    args = parser.parse_args()
    base = args.research
    rank = load_csv(base / "ranked_workflows.csv")
    by_task, by_demo = defaultdict(list), defaultdict(list)
    for task in load_csv(base / "workflow_catalog.csv"):
        by_task[task["workflow_family"]].append(task)
    for record in load_csv(base / "demonstration_catalog.csv"):
        by_demo[record["workflow_family"]].append(record)
    paths = source_traces(args.cache, args.seed, args.legacy_traces)
    generate_folders(base, args.cache, args.seed, paths, rank, by_task, by_demo)
    plan(base, rank, by_task, by_demo)
    print("Wrote ten evidence folders and five acquisition plans.")


if __name__ == "__main__":
    main()
