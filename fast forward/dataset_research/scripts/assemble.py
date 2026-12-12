#!/usr/bin/env python3
"""Join task and recording metadata, reconcile coverage, and rank workflow families."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
from statistics import median

from candidates import CANDIDATES, WEIGHTS

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
BASE = REPO / "research/dataset_analysis/workflow_catalog.csv"
DATASETS = {
    "WONDERBREAD": {
        "source_url": "https://zenodo.org/records/14094162",
        "total_records": 2928, "author_reported_records": 2928,
        "record_grain": "Human captures in canonical release; archive-only leads retained as separate flags.",
        "license": "CC BY 4.0", "accessibility": "Public Parquet, ZIPs, Drive folders and benchmark definitions",
        "reproducibility": "WebArena application setup available; original seeded instance unverified.",
        "dataset_size": "305,696,311 bytes for HF parquet; 132,654,580,976-byte original demos ZIP",
        "coverage": "Canonical HF projection and original release assets reconciled by recording identity. See appendix.",
        "limitations": "Human capture does not establish synchronized playback, uniqueness of the person or success.",
    },
    "PSAI": {
        "source_url": "https://huggingface.co/datasets/anaisleila/computer-use-data-psai",
        "total_records": 3267, "author_reported_records": 3267,
        "record_grain": "Raw rows; 100 repeated capture IDs removed from demonstration catalog.",
        "license": "MIT (publisher card)", "accessibility": "Public row reader and individual media references",
        "reproducibility": "Live websites and installed apps varied; no resettable fixture verified.",
        "dataset_size": "7,872,082,092 bytes of Viewer Parquet; publisher reports 49.2 GB for full repo",
        "coverage": "All metadata rows projected; capture IDs, per-row attached media and event evidence in appendix.",
        "limitations": "Task templates and unique recordings have different counts. No independent output oracle verified.",
    },
    "A11y-CUA": {
        "source_url": "https://huggingface.co/datasets/berkeley-hci/A11y-CUA",
        "total_records": 1320, "author_reported_records": 1320,
        "record_grain": "Human or AI study sessions; Reduced mirrors Full.",
        "license": "CC BY 4.0", "accessibility": "Public Full and Reduced Hub mirrors",
        "reproducibility": "Windows, browser and Office versions and study fixtures need setup.",
        "dataset_size": "See Full and Reduced storage and asset details in the appendix",
        "coverage": "Session IDs reconciled against Full and Reduced; events and original task metadata audited.",
        "limitations": "Human outcome labels are self-reported. Author-reviewed AI outcomes use a different procedure.",
    },
    "GUIOpsBench": {
        "source_url": "https://arxiv.org/html/2611.38462v1",
        "total_records": 18187, "author_reported_records": 21680,
        "record_grain": "Public packaged completion trajectories plus understanding and grounding items.",
        "license": "Dataset reuse terms unverified", "accessibility": "Public Drive ZIPs with HTTP byte ranges",
        "reproducibility": "No resettable local cloud-console environment was verified.",
        "dataset_size": "Public ZIPs sum to 22,309,166,168 bytes; paper reports 101.86 GB for study dataset",
        "coverage": "All 24 ZIP directories and 942 completion JSON files parsed; 941 SOP descriptions from packaged completion.",
        "limitations": "12,212 QA and 5,033 grounding items are inventoried separately. Study and public counts differ.",
    },
    "SOP-Bench": {
        "source_url": "https://huggingface.co/datasets/amazon/sop-bench",
        "total_records": 2159, "author_reported_records": None,
        "record_grain": "2,154 well-formed main-export rows plus 5 alternate conflict-branch rows.",
        "license": "CC BY-NC 4.0", "accessibility": "Public structured cases and mock-tool specs",
        "reproducibility": "Publisher provides mock tools; browser environment requires separate development.",
        "dataset_size": "584,329 bytes of CSV input reported by the Viewer, including conflicted email source",
        "coverage": "14 configurations, all decoded case rows; the Viewer counts 2,163 input rows.",
        "limitations": "Human-authored SOPs and evaluated outputs, with no GUI execution demonstration.",
    },
    "Marble examples": {
        "source_url": "https://github.com/marble-company/make-it-hackathon",
        "total_records": 6, "author_reported_records": 6,
        "record_grain": "Synthetic practice rollouts across two workflow graphs.",
        "license": "No explicit reuse license found", "accessibility": "Public synthetic trace files and browser source",
        "reproducibility": "Offline invoice desk and small purchase desk supplied. Desktop starter optional.",
        "dataset_size": "170,999 bytes of listed invoice video; optional desktop image 4.7 GB",
        "coverage": "Both workflows and all six click traces inspected; two invoice recordings checked.",
        "limitations": "Synthetic examples and operator feedback. No genuine human-screen corpus.",
    },
}
DATASET_FILES = {
    "WONDERBREAD": "wonderbread.jsonl", "PSAI": "psai.jsonl", "A11y-CUA": "a11y.jsonl",
    "GUIOpsBench": "guiops.jsonl", "Marble examples": "marble.jsonl",
}
BOOL_FIELDS = (
    "cross_application video mouse keyboard timestamped screenshots dom accessibility sop "
    "human_explanation objective_ground_truth synchronized interaction_log"
).split()
RECORD_FIELDS = (
    "task_key dataset configuration split task_id recording_id actor demonstrator_id application os "
    "description category subcategory difficulty cross_application video mouse keyboard timestamped "
    "screenshots dom accessibility sop human_explanation expected_outcome objective_ground_truth "
    "synchronized interaction_log video_with_interaction_logs duration_seconds steps result video_bytes "
    "video_path event_path video_url event_url source_url quality quality_basis inspection workflow_family "
    "notes outcome_basis duration_basis inspection_scope media_checks recording_group upstream_task_id metadata_url raw_event_path raw_event_url sop_path sop_url event_bytes video_crc32 event_crc32 recording_folder_url"
).split()
TASK_FIELDS = (
    "task_key dataset configuration split task_id task_name description original_description application os "
    "environment surface cross_application category subcategory difficulty workflow_family "
    "recording_count human_demonstrations ai_demonstrations synthetic_demonstrations unknown_actor_recordings "
    "human_videos human_videos_with_interaction_logs human_synchronized_videos human_video_status_unknown "
    "human_sync_status_unknown ai_videos video mouse keyboard timestamped screenshots dom accessibility sop "
    "human_explanation expected_output expected_final_state ground_truth objective_ground_truth "
    "result_success result_failure result_incomplete result_unknown duration_seconds_median "
    "interaction_steps_median requires_authentication external_apps reproducibility_status "
    "reproducibility implementation_feasibility recording_ids source_url supporting_url notes"
).split()
MODALITIES = {
    "video": "video_demonstrations", "mouse": "click_demonstrations", "keyboard": "keyboard_demonstrations",
    "timestamped": "timestamped_demonstrations", "screenshots": "screenshot_demonstrations",
    "dom": "dom_demonstrations", "accessibility": "accessibility_demonstrations",
    "sop": "sop_demonstrations", "human_explanation": "human_explanation_demonstrations",
    "objective_ground_truth": "objective_ground_truth_demonstrations",
    "video_with_interaction_logs": "video_with_interaction_logs", "synchronized": "synchronized_videos",
}
QUALITY_ORDER = {"Excellent": 5, "Good": 4, "Partial": 3, "Poor": 2, "Unknown": 1}

# Spot-check labels are preferred to regex classifications. These intent rules
# describe the expected artifact or operation, rather than grouping by app alone.
INTENTS = [
    ("Control audio or video playback", r"playback|mute a video|video speed|picture.in.picture|fast forward"),
    ("Capture or crop screen content", r"screenshot|snipping tool|screen record|snapshot from a video"),
    ("Find and retrieve research papers", r"arxiv|find papers|abstract|literature review|academic paper"),
    ("Move and organize files", r"move a (file|document)|recover .* from (the )?(trash|recycle)|archive a folder"),
    ("Export a document or data file", r"export .* (csv|pdf|html)|save .* as .*(csv|pdf)|convert .* (csv|pdf|zip)"),
    ("Find and compare products", r"product.*price|price.*product|compare.*(items|products|models)|shopping"),
    ("Create and update presentation slides", r"presentation|powerpoint|add .* slide"),
    ("Format document text and structure", r"document style|format .* (text|document)|font|heading|track changes"),
    ("Calculate or summarize spreadsheet cells", r"spreadsheet|excel|google sheets|pivot table|spreadsheet cells"),
    ("Schedule or coordinate a meeting", r"invite .* (event|meeting)|book .* appointment|calendar (event|invite)|schedule .* (meeting|call)"),
    ("Route, search or organize email", r"mailbox|email client|outlook|search .* mail|email attach|gmail"),
    ("Configure the device or browser", r"system settings|bluetooth|default search engine|set .* brightness|change .* wallpaper"),
    ("Save, find or navigate web references", r"bookmark|previous webpage|search results|browser tabs|browser history"),
    ("Fill, review or submit a form", r"fill .* form|complete .* form|browser form|search .* forms"),
    ("Plan travel or locate services", r"find .* hotel|weather|flight|map directions|travel distance|booking"),
    ("Manage accounts and saved preferences", r"(account|profile).*(setting|edit)|update .* profile|sign in"),
    ("Find policies and support information", r"privacy policy|help center|refund policy|contact information"),
    ("Look up educational information", r"dictionary|definition of|look up the meaning|course (page|catalog)"),
    ("Inspect cloud console state", r"\b(list|view|inspect|find|describe|monitor)\b"),
]


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows, fields=None):
    rows = list(rows)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields or list(dict.fromkeys(key for row in rows for key in row)),
                                extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def tri(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        norm = value.strip().casefold()
        if norm in ("true", "yes", "1"):
            return True
        if norm in ("false", "no", "0"):
            return False
    return None


def number(value):
    if value is None or value == "":
        return None
    try:
        x = float(value)
    except (ValueError, TypeError):
        return None
    return x if x >= 0 else None


def aggregate_any(values):
    values = list(values)
    if any(value is True for value in values):
        return True
    if values and all(value is False for value in values):
        return False
    return None


def exact_or_bound(values):
    """Count confirms if any outcomes were measured, leaving all-unknown blank."""
    values = list(values)
    if not values:
        return 0
    return sum(value is True for value in values) if any(value is not None for value in values) else None


def both(a, b):
    if False in (a, b):
        return False
    return True if a is True and b is True else None


def multi(items, maximum=None):
    result = []
    for item in items:
        if not item:
            continue
        for atom in str(item).split(" | "):
            if atom and atom not in result:
                result.append(atom)
    return " | ".join(result if maximum is None else result[:maximum])


def safe_descr(text, dataset, identifier):
    if dataset == "A11y-CUA" and identifier == "5":
        return "Sign in to the study account with the supplied credentials and change the account profile. Published study credentials redacted; see source."
    return text


def task_lookup_key(dataset, config, identity):
    return dataset, config if dataset in ("SOP-Bench", "GUIOpsBench") else "", str(identity)


def task_key(dataset, config, ident):
    return "::".join(part for part in (dataset, config, str(ident)) if part)


def load_records(cache, allow_partial=False):
    a11y_tasks = cache / "a11y-tasks.json"
    a11y_original = json.loads(a11y_tasks.read_bytes()) if a11y_tasks.exists() else {}
    for dataset, filename in DATASET_FILES.items():
        path = cache / filename
        if not path.exists():
            if allow_partial:
                continue
            raise FileNotFoundError(path)
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["dataset"] != dataset:
                raise ValueError(f"{path}: unexpected dataset {row['dataset']}")
            row = dict(row)
            row["task_id"] = str(row["task_id"])
            row["recording_id"] = str(row["recording_id"])
            if dataset == "Marble examples" and row["task_id"] in ("invoice-follow-up", "purchase-routing"):
                row["upstream_task_id"] = row["task_id"]
                row["task_id"] = row["recording_id"]
            for key in BOOL_FIELDS:
                row[key] = tri(row.get(key))
            if row["interaction_log"] is None:
                row["interaction_log"] = aggregate_any(row[key] for key in ("mouse", "keyboard", "timestamped"))
            row["video_with_interaction_logs"] = both(row["video"], row["interaction_log"])
            row["quality"] = row.get("quality") if row.get("quality") in QUALITY_ORDER else "Unknown"
            row["actor"] = row["actor"] if row.get("actor") in ("human", "ai", "synthetic") else "unknown"
            if dataset == "A11y-CUA" and row["task_id"] in a11y_original:
                row["description"] = a11y_original[row["task_id"]]["description"]
            else:
                row["description"] = safe_descr(row.get("description"), dataset, row["task_id"])
            if dataset == "A11y-CUA" and row["task_id"] == "5":
                row["expected_outcome"] = "Profile updated using the study account."
            row["inspection"] = row.get("inspection") or row.get("evidence_inspected")
            if isinstance(row["inspection"], list):
                row["inspection"] = multi(row["inspection"])
            row["requires_authentication"] = row.get("requires_authentication", row.get("requires_login",
                                                       row.get("authentication_required")))
            row["recording_folder_url"] = row.get("drive_folder_url")
            if not row.get("event_url") and row.get("metadata_url"):
                row["event_url"] = row["metadata_url"]
            if row["video"] is False:
                row["synchronized"] = False
            for key in ("duration_seconds", "steps", "video_bytes"):
                row[key] = number(row.get(key))
                if row[key] is not None and row[key].is_integer():
                    row[key] = int(row[key])
            yield row


def candidate_for():
    by_selector = {}
    for candidate in CANDIDATES:
        for selector in candidate.selectors():
            if selector in by_selector:
                raise ValueError(f"Candidate membership overlaps: {selector}")
            by_selector[selector] = candidate
    return by_selector


def unranked_family(dataset, description, fallback, category):
    if dataset in ("WONDERBREAD", "SOP-Bench", "Marble examples"):
        return fallback or f"Unassigned · {category or dataset}"
    text = (description or "").lower()
    if dataset == "GUIOpsBench":
        if re.search(r"updat|edit|modify|renam|configur|scal|upgrade", text):
            return "Modify cloud configuration"
        if re.search(r"creat|launch|deploy|provision|instal|set up", text):
            return "Provision cloud resources"
        if re.search(r"delet|remov|terminat|disabl|cancel", text):
            return "Remove cloud resources"
        return "Inspect cloud console state"
    for label, pattern in INTENTS[:-1]:
        if re.search(pattern, text):
            return label
    return f"Unassigned · {category or 'uncategorized'}"


def repro_status(dataset, candidate):
    if dataset == "Marble examples":
        return "Supplied local"
    if candidate:
        return "Local fixture needed"
    if dataset in ("GUIOpsBench", "A11y-CUA", "PSAI", "WONDERBREAD"):
        return "Original environment setup unverified"
    return "Local fixture needed" if dataset == "SOP-Bench" else "Unknown"


def collect_task_rows(records, base_tasks):
    memberships = candidate_for()
    grouped = defaultdict(list)
    for record in records:
        lookup = task_lookup_key(record["dataset"], record.get("configuration"), record["task_id"])
        grouped[lookup].append(record)
    by_key = {}
    for prior in base_tasks:
        dataset, config, ident = prior["dataset"], prior["configuration"], prior["task_id"]
        lookup = task_lookup_key(dataset, config, ident)
        if lookup in by_key:
            raise ValueError(f"Duplicate task lookup {lookup}")
        by_key[lookup] = dict(prior)
    for lookup, rows in grouped.items():
        if lookup not in by_key:
            row = rows[0]
            by_key[lookup] = {
                "dataset": row["dataset"], "configuration": row.get("configuration"), "split": row.get("split"),
                "task_id": row["task_id"], "task_name": row.get("description"), "description": row.get("description"),
                "application": row.get("application"), "category": row.get("category"), "source_url": row.get("source_url"),
                "notes": "Task identity came from the recording-level index.",
                "reproducible_environment": DATASETS[row["dataset"]]["reproducibility"],
            }
    for lookup, prior in sorted(by_key.items()):
        dataset, config, identifier = prior["dataset"], prior.get("configuration"), prior["task_id"]
        rows = grouped.get(lookup, [])
        human = [r for r in rows if r["actor"] == "human"]
        ai = [r for r in rows if r["actor"] == "ai"]
        variant_selector = config if dataset == "SOP-Bench" else identifier
        candidate = memberships.get((dataset, variant_selector))
        first = rows[0] if rows else {}
        description = first.get("description") if dataset == "A11y-CUA" and first else safe_descr(
            prior.get("description") or first.get("description"), dataset, identifier)
        name = prior.get("task_name") or description or identifier
        key = task_key(dataset, config, identifier)
        expected = prior.get("expected_output")
        final_state = prior.get("expected_final_state") or first.get("expected_outcome")
        if dataset == "A11y-CUA" and identifier == "5":
            final_state = "Profile updated using the study account."
        if dataset == "WONDERBREAD" and identifier == "259":
            expected = "Benchmark token reference omitted. See the upstream evaluator definition."
        category = prior.get("category") or first.get("category")
        family = candidate.name if candidate else unranked_family(dataset, description, prior.get("family"), category)
        ground = prior.get("ground_truth") or first.get("expected_outcome")
        if dataset == "WONDERBREAD":
            objective = bool(ground and ("url_match" in ground or "program_html" in ground))
            if "string_match" in (ground or ""):
                try:
                    objective = objective or "exact_match" in json.loads(prior.get("expected_output") or "{}")
                except (ValueError, TypeError):
                    pass
            measured = aggregate_any(row["objective_ground_truth"] for row in rows)
            if measured is not None:
                objective = measured
        elif dataset == "SOP-Bench":
            objective = bool(expected)
        elif dataset == "Marble examples":
            objective = bool(prior.get("expected_final_state"))
        else:
            objective = aggregate_any(r["objective_ground_truth"] for r in rows)
        surface = "Browser" if dataset in ("WONDERBREAD", "Marble examples", "GUIOpsBench") else             "Desktop study" if dataset == "A11y-CUA" else "Structured case" if dataset == "SOP-Bench" else             first.get("surface") or ("Browser" if first.get("category") in ("BROWSER_TASK", "Browser") else
                                     "Desktop" if first.get("category") in ("COMPUTER_TASK", "Desktop") else "Unknown")
        scope = aggregate_any(r["cross_application"] for r in rows)
        if scope is None and dataset in ("WONDERBREAD", "Marble examples", "GUIOpsBench", "SOP-Bench"):
            scope = False
        results = Counter(r.get("result") or "unlabeled" for r in rows)
        duration = [r["duration_seconds"] for r in rows if r.get("duration_seconds") is not None]
        step_counts = [r["steps"] for r in rows if r.get("steps") is not None]
        fields = {k: aggregate_any(r[k] for r in rows) for k in MODALITIES
                  if k not in ("video_with_interaction_logs", "synchronized", "objective_ground_truth")}
        if dataset == "SOP-Bench":
            fields.update(video=False, mouse=False, keyboard=False, timestamped=False, sop=True)
        for row in rows:
            row["workflow_family"] = family
            row["task_key"] = key
            if row.get("objective_ground_truth") is None and objective is not None:
                row["objective_ground_truth"] = objective
        yield {
            "task_key": key, "dataset": dataset, "configuration": config, "split": prior.get("split"),
            "task_id": identifier, "task_name": name, "description": description,
            "original_description": description if dataset != "SOP-Bench" else "",
            "application": prior.get("application") or multi(r.get("application") for r in rows),
            "os": multi(r.get("os") for r in rows) or prior.get("os"),
            "environment": prior.get("environment"), "surface": surface, "cross_application": scope,
            "category": category, "subcategory": multi(r.get("subcategory") for r in rows),
            "difficulty": prior.get("difficulty") or multi(r.get("difficulty") for r in rows), "workflow_family": family,
            "recording_count": len(rows), "human_demonstrations": len(human), "ai_demonstrations": len(ai),
            "synthetic_demonstrations": sum(r["actor"] == "synthetic" for r in rows),
            "unknown_actor_recordings": sum(r["actor"] == "unknown" for r in rows),
            "human_videos": exact_or_bound(r["video"] for r in human),
            "human_videos_with_interaction_logs": exact_or_bound(r["video_with_interaction_logs"] for r in human),
            "human_synchronized_videos": exact_or_bound(r["synchronized"] for r in human),
            "human_video_status_unknown": sum(r["video"] is None for r in human),
            "human_sync_status_unknown": sum(r["synchronized"] is None and r["video"] is not False for r in human),
            "ai_videos": exact_or_bound(r["video"] for r in ai), **fields,
            "expected_output": expected, "expected_final_state": final_state,
            "ground_truth": ground, "objective_ground_truth": objective,
            "result_success": results["success"], "result_failure": results["failure"],
            "result_incomplete": results["incomplete"], "result_unknown": len(rows) - sum(
                results[key] for key in ("success", "failure", "incomplete")),
            "duration_seconds_median": round(median(duration), 2) if duration else None,
            "interaction_steps_median": median(step_counts) if step_counts else None,
            "requires_authentication": prior.get("requires_authentication") or first.get("requires_authentication"),
            "external_apps": prior.get("external_apps") or first.get("application"),
            "reproducibility_status": repro_status(dataset, candidate),
            "reproducibility": prior.get("reproducible_environment") or DATASETS[dataset]["reproducibility"],
            "implementation_feasibility": candidate.effort.rsplit("; ", 1)[-1].title() if candidate else "Unknown",
            "recording_ids": multi(r["recording_id"] for r in rows),
            "source_url": prior.get("source_url"), "supporting_url": prior.get("supporting_url"),
            "notes": ((prior.get("notes") or "") + (" SOP case labels are structured fixture inputs and outputs."
                      if dataset == "SOP-Bench" else "")).strip(),
        }


def video_count(rows):
    return exact_or_bound(r["video"] for r in rows)


def ordered_evidence(rows):
    return sorted(rows, key=lambda row: (
        {"human": 0, "synthetic": 1, "ai": 2, "unknown": 3}[row["actor"]],
        -QUALITY_ORDER[row["quality"]],
        row["synchronized"] is not True,
        not bool(row.get("video_url")),
        row["recording_id"],
    ))


def summarize_family(family, tasks, records, candidate):
    human = [r for r in records if r["actor"] == "human"]
    demos = ordered_evidence(records)
    return {
        "workflow_family": family, "workflow_description": candidate.use_case if candidate else
        (tasks[0]["description"] or tasks[0]["task_name"]),
        "dataset_sources": multi(sorted({row["dataset"] for row in tasks})),
        "applications": multi((r["application"] for r in tasks), 18),
        "variants": len(tasks), "total_demonstrations": len(records), "human_demonstrations": len(human),
        "human_videos": video_count(human), "human_videos_with_interaction_logs": exact_or_bound(
            r["video_with_interaction_logs"] for r in human),
        "human_synchronized_videos": exact_or_bound(r["synchronized"] for r in human),
        "human_video_status_unknown": sum(r["video"] is None for r in human),
        "human_sync_status_unknown": sum(r["synchronized"] is None and r["video"] is not False for r in human),
        "unique_human_demonstrators_known_subset": len({r.get("demonstrator_id") for r in human if r.get("demonstrator_id")}),
        "human_demonstrator_id_unknown": sum(not r.get("demonstrator_id") for r in human),
        "unique_human_demonstrators": len({r.get("demonstrator_id") for r in human}) if human and
        all(r.get("demonstrator_id") for r in human) else 0 if not human else None,
        "ai_demonstrations": sum(r["actor"] == "ai" for r in records),
        "synthetic_demonstrations": sum(r["actor"] == "synthetic" for r in records),
        "ground_truth": multi((r["ground_truth"] for r in tasks), 4),
        "objective_ground_truth_tasks": sum(r["objective_ground_truth"] is True for r in tasks),
        "representative_task_ids": multi([r["task_id"] for r in demos] + [r["task_id"] for r in tasks], 6),
        "representative_recording_ids": multi((r["recording_id"] for r in demos), 6),
        "reproducibility": multi((r["reproducibility"] for r in tasks), 4),
        "implementation_feasibility": candidate.effort.rsplit("; ", 1)[-1].title() if candidate else "Unknown",
        "source_links": multi((r["source_url"] for r in tasks), 5),
        "has_common_start": "Proposed and workflow-specific" if candidate else "",
        "has_decision_branches": candidate.handoff if candidate else "",
        "potential_exceptions": candidate.limit if candidate else "",
        "predictable_remaining_actions": candidate.learning if candidate else "",
        "proposal_slug": candidate.slug if candidate else "",
    }


def score_family(summary, records, candidate):
    genuine = summary["human_demonstrations"]
    human = [r for r in records if r["actor"] == "human"]
    strong = sum(r["quality"] in ("Excellent", "Good") for r in human)
    human_score = 1 if not genuine else 5 if genuine >= 8 and strong >= 1 else         4 if genuine >= 8 or strong else 3 if genuine >= 3 else 2
    known_video = summary["human_videos"] or 0
    video_score = 5 if known_video >= 10 else 4 if known_video >= 5 else 3 if known_video >= 2 else         2 if known_video else 1
    synced = summary["human_synchronized_videos"] or 0
    sync_score = 5 if synced >= 3 else 4 if synced == 2 else 3 if synced == 1 else         2 if (summary["human_videos_with_interaction_logs"] or 0) else 1
    scores = (human_score, video_score, sync_score, *candidate.assessments)
    if len(scores) != len(WEIGHTS) or not all(1 <= score <= 5 for score in scores):
        raise ValueError(candidate.name)
    point_value = round(sum(points * weight for points, weight in zip(scores, WEIGHTS.values())) / 5, 1)
    return {
        **summary, **dict(zip(WEIGHTS, scores)), "weighted_score": point_value,
        "setup_and_build_estimate": candidate.effort,
        **{key: getattr(candidate, key) for key in
           ("use_case", "build", "learning", "trigger", "handoff", "deterministic", "judge", "effort", "limit")},
        "score_justification": f"{genuine} indexed human runs, {strong} audited Good/Excellent, "
        f"{known_video} confirmed videos and {synced} synchronization checks. "
        f"{candidate.effort}. {candidate.limit}",
    }


def inventory_row(dataset, tasks, records, release):
    human = [r for r in records if r["actor"] == "human"]
    ai = [r for r in records if r["actor"] == "ai"]
    id_count = len({r["demonstrator_id"] for r in human if r.get("demonstrator_id")})
    by_task_people = defaultdict(set)
    for row in human:
        if row.get("demonstrator_id"):
            by_task_people[row["task_key"]].add(row["demonstrator_id"])
    item = {
        "dataset": dataset, **release, "unique_tasks": len(tasks),
        "workflow_families": len({r["workflow_family"] for r in tasks if not r["workflow_family"].startswith("Unassigned")}),
        "unassigned_task_count": sum(r["workflow_family"].startswith("Unassigned") for r in tasks),
        "catalog_record_count": len(records),
        "human_demonstrations": len(human), "human_videos": video_count(human),
        "ai_demonstrations": len(ai), "ai_videos": video_count(ai),
        "synthetic_demonstrations": sum(r["actor"] == "synthetic" for r in records),
        "synthetic_videos": video_count([r for r in records if r["actor"] == "synthetic"]),
        "unknown_actor_recordings": sum(r["actor"] == "unknown" for r in records),
        "unique_human_demonstrators": id_count if all(r.get("demonstrator_id") for r in human) else None,
        "unique_human_demonstrators_known_subset": id_count,
        "published_actor_unknown_count": sum(not r.get("demonstrator_id") for r in human),
        "tasks_with_two_attributed_people": sum(len(ids) >= 2 for ids in by_task_people.values()),
        "human_video_with_interaction_logs": exact_or_bound(r["video_with_interaction_logs"] for r in human),
        "human_synchronized_videos": exact_or_bound(r["synchronized"] for r in human),
        "objective_ground_truth_tasks": sum(r["objective_ground_truth"] is True for r in tasks),
        "task_descriptions_available": sum(bool(r["original_description"]) for r in tasks),
        "task_expected_outputs": sum(bool(r["expected_output"] or r["expected_final_state"]) for r in tasks),
        "recordings_with_description": sum(bool(r.get("description")) for r in records),
        "recordings_with_expected_outcome": sum(bool(r.get("expected_outcome")) for r in records),
        "tasks_with_multiple_human_demonstrations": sum(r["human_demonstrations"] >= 2 for r in tasks),
        "human_demonstrations_on_repeated_tasks": sum(r["human_demonstrations"] for r in tasks if r["human_demonstrations"] >= 2),
        "recordings_with_duration": sum(r["duration_seconds"] is not None for r in records),
        "recordings_with_step_count": sum(r["steps"] is not None for r in records),
        "video_known_size_count": sum(r["video_bytes"] is not None for r in records if r["video"] is True),
        "video_known_total_bytes": sum((r["video_bytes"] or 0) for r in records if r["video"] is True),
        "applications": multi((r["application"] for r in tasks), 35),
        "operating_systems": multi((r["os"] for r in tasks)),
        "provenance": "Verified parsed or indexed rows. Positive counts with unknowns are lower bounds. Reported totals have separate fields.",
    }
    for source, target in MODALITIES.items():
        item[target] = exact_or_bound(r.get(source) for r in records)
        item[target + "_unknown"] = sum(r.get(source) is None for r in records)
    for verdict in ("success", "failure", "incomplete"):
        item[verdict + "_recordings"] = sum(r.get("result") == verdict for r in records)
    item["outcome_unknown_recordings"] = len(records) - sum(item[key + "_recordings"] for key in ("success", "failure", "incomplete"))
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--allow-partial", action="store_true", help="Create a scratch preview with missing recording sources")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    records = list(load_records(args.cache, args.allow_partial))
    identities = [(r["dataset"], r.get("configuration"), r["recording_id"]) for r in records]
    if len(identities) != len(set(identities)):
        raise ValueError("Recording keys are duplicated")
    tasks = list(collect_task_rows(records, load_csv(args.base)))
    if any(not r.get("task_key") for r in records):
        raise ValueError("Recording has no valid task")
    families = {c.name: c for c in CANDIDATES}
    tasks_by_family = defaultdict(list)
    records_by_family = defaultdict(list)
    for row in tasks:
        tasks_by_family[row["workflow_family"]].append(row)
    for row in records:
        records_by_family[row["workflow_family"]].append(row)
    clusters = [
        summarize_family(key, rows, records_by_family.get(key, []), families.get(key))
        for key, rows in sorted(tasks_by_family.items())
    ]
    rank = [score_family(row, records_by_family[row["workflow_family"]], families[row["workflow_family"]])
            for row in clusters if row["workflow_family"] in families]
    rank.sort(key=lambda row: (-row["weighted_score"], -row["human_demonstrations"], row["workflow_family"]))
    for index, row in enumerate(rank, 1):
        row["rank"] = index
    if len(rank) != len(CANDIDATES):
        raise ValueError("Some ranked families have no matching tasks")
    actual_pairs = {(r["dataset"], r["configuration"] if r["dataset"] == "SOP-Bench" else
                     r["task_id"]) for r in tasks}
    assert set(candidate_for()) <= actual_pairs, set(candidate_for()) - actual_pairs
    inventory = [inventory_row(name, [row for row in tasks if row["dataset"] == name],
                               [row for row in records if row["dataset"] == name], metadata)
                 for name, metadata in DATASETS.items()]
    write_csv(args.out / "dataset_inventory.csv", inventory)
    write_csv(args.out / "workflow_catalog.csv", tasks, TASK_FIELDS)
    write_csv(args.out / "demonstration_catalog.csv", sorted(records, key=lambda r: (r["dataset"], r["recording_id"])), RECORD_FIELDS)
    write_csv(args.out / "workflow_clusters.csv", clusters)
    write_csv(args.out / "ranked_workflows.csv", rank, ["rank"] + [key for key in rank[0] if key != "rank"])
    print("Task counts by source:", dict(Counter(r["dataset"] for r in tasks)))
    print("Record counts by source:", dict(Counter(r["dataset"] for r in records)))
    print("Ranks:", *[f"{row['rank']}. {row['workflow_family']} ({row['weighted_score']})" for row in rank[:12]], sep="\n")


if __name__ == "__main__":
    main()
