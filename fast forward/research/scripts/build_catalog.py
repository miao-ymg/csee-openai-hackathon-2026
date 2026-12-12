#!/usr/bin/env python3
"""Build task and workflow CSVs from the bounded metadata exports."""

import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import re
from urllib.parse import quote

MARBLE_REV = "1958e83d4859937b826114b2de3d502962643e03"
WEBARENA_REV = "dce04686a56253aefba7b18a4fa0937cf1dc987b"
PSAI_REV = "0e1b7c63072833ba58b89dcfcc0cbac45107b0f4"
WB_REV = "5a2847972539b3ac42af67b863cbd6e5e349942f"
SOP_REV = "92633eae202fbf66cceb374c6ad55da41ca693b6"
A11Y_REV = "26ee1103f74436cb7051543ba65d0c57902c0eb6"
MARBLE = f"https://github.com/marble-company/make-it-hackathon/blob/{MARBLE_REV}/"
WEBARENA = f"https://github.com/web-arena-x/webarena/blob/{WEBARENA_REV}/config_files/test.raw.json"
WB = "https://huggingface.co/datasets/tkukurin/wonderbread"
ZENODO = "https://zenodo.org/records/14094162"
PSAI = "https://huggingface.co/datasets/anaisleila/computer-use-data-psai"
SOP = "https://huggingface.co/datasets/amazon/sop-bench"
A11Y = "https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA"
GUI = "https://arxiv.org/html/2611.38462v1"
FIELDS = (
    "dataset configuration split task_id task_name description application os "
    "environment category difficulty family template_id observation_count "
    "human_demonstrations agent_trajectories synthetic_rollouts archive_only_index_entries "
    "provenance observation_ids screenshots videos click_traces keyboard_traces dom_accessibility "
    "sop expected_output expected_final_state ground_truth requires_authentication external_apps "
    "reproducible_environment data_size_bytes license source_url supporting_url notes"
).split()
TARGET_NAMES = {
    241: "Update inventory quantities", 248: "Count reviews by period",
    249: "Summarize negative review evidence", 250: "Summarize positive review evidence",
    251: "Draft product copy grounded in reviews", 253: "Filter orders by status",
    268: "Generate relative-date sales, refund or tax reports", 271: "Generate explicit-date reports",
    279: "Read a bestsellers report", 280: "Prepare a pending-order customer update",
    284: "Enter order tracking information", 327: "Create and assign a GitLab issue",
    328: "Open a GitLab issue", 335: "Draft a GitLab merge request and assign review",
    339: "Create a GitLab milestone", 349: "Filter GitLab issues by label",
    360: "Follow up on a GitLab review", 367: "Sum payments for recent orders",
}
SOP_TITLES = {
    "aircraft_inspection": "Assess an aircraft component inspection case",
    "content_flagging": "Decide how to handle flagged content",
    "customer_service": "Resolve or escalate a support case",
    "dangerous_goods": "Classify a goods-handling case",
    "email_intent": "Classify seller email intent and select a response action",
    "know_your_business": "Verify a business entity and decide escalation",
    "order_fulfillment": "Determine handling for an order fulfillment case",
    "patient_intake": "Complete a simulated patient intake case",
    "referral_abuse_detection_v1": "Determine response to a referral case, v1",
    "referral_abuse_detection_v2": "Determine response to a referral case, v2",
    "traffic_spoofing_detection": "Assess a simulated traffic integrity case",
    "video_annotation": "Complete a video annotation case",
    "video_classification": "Classify a video moderation case",
    "warehouse_package_inspection": "Decide the outcome of a package inspection",
}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def strings(values):
    return " | ".join(sorted({str(value) for value in values if value}))


def read(folder, name):
    return json.loads((folder / name).read_bytes())


def wonderbread(folder):
    captures = defaultdict(list)
    for row in read(folder, "wonderbread-projected.json"):
        captures[row["task_id"]].append(row)
    zenodo = defaultdict(dict)
    for record in read(folder, "wb-metadata.raw")["results"]:
        if record and (match := re.match(r"^(\d+) @ ", record.get("folder_name", ""))):
            zenodo[int(match.group(1))].setdefault(record["folder_name"], record["url"])
    tasks = {item["task_id"]: item for item in read(folder, "webarena-tasks.raw")}
    for task_id in sorted(captures.keys() | zenodo.keys()):
        task = tasks.get(task_id, {})
        rows = captures.get(task_id, [])
        site = strings(task.get("sites", [])) or strings(row["site"] for row in rows)
        template = task.get("intent_template_id")
        family = TARGET_NAMES.get(template, task.get("intent_template")) or "Unlabeled WebArena task"
        intent = task.get("intent") or (rows[0]["intent"] if rows else None)
        auto = task.get("eval", {})
        run_ids = {row["workflow_id"] for row in rows}
        index_only = zenodo[task_id].keys() - run_ids
        yield dict(
            dataset="WONDERBREAD", configuration="default" if rows else "Zenodo folder index",
            split="train" if rows else None, task_id=task_id, task_name=intent, description=intent,
            application=site, environment="WebArena benchmark website; browser",
            category=site, family=family, template_id=template,
            observation_count=len(run_ids | zenodo[task_id].keys()),
            human_demonstrations=len(run_ids) if rows else None,
            archive_only_index_entries=len(index_only),
            provenance="Human recordings in HF; archive-only entries have unverified asset coverage",
            observation_ids=compact({"hf": sorted(run_ids), "zenodo_index_only": sorted(index_only)}),
            screenshots="Available in original release; individual availability varies",
            videos="Available in original release; individual availability varies",
            click_traces="Packaged in HF records" if rows else None,
            keyboard_traces="Typing in HF traces when applicable" if rows else None,
            dom_accessibility="Web state in HF traces" if rows else None,
            sop="HF SOP column" if rows else None,
            expected_output=compact(auto.get("reference_answers")) if auto.get("reference_answers") else None,
            expected_final_state=compact({key: auto[key] for key in ("reference_url", "program_html")
                                         if auto.get(key)}) if auto.get("reference_url") or auto.get("program_html") else None,
            ground_truth=strings(auto.get("eval_types", [])),
            requires_authentication=task.get("require_login"),
            external_apps=site, reproducible_environment="WebArena setup untested; a scoped local fixture is possible for selected tasks",
            license="CC BY 4.0", source_url=f"{WB}/blob/{WB_REV}/parquet/wonderbread.parquet" if rows else ZENODO,
            supporting_url=WEBARENA,
            notes=f"First upstream folder: {next(iter(zenodo[task_id].values()), 'unavailable')}. Recording counts do not certify success.",
        )


def psai(folder):
    records = {row["unique_data_id"]: row for row in read(folder, "psai-projected.json")}
    groups = defaultdict(list)
    for row in records.values():
        groups[row["taskId"]].append(row)
    repo_files = {file["rfilename"] for file in read(folder, "psai-hub.raw")["siblings"]}
    sizes = {file["path"]: file["size"] for file in read(folder, "psai-tree.raw") if file.get("type") == "file"}
    for task_id, rows in sorted(groups.items()):
        row = rows[0]
        subcategories = row.get("subCategory") or []
        family = subcategories[0] if subcategories else row["category"]
        app = strings(item["application_website"] for item in rows)
        assets = [
            {"id": item["unique_data_id"], "video": item["video_file"], "dom": item["dom_snaps_file"]}
            for item in sorted(rows, key=lambda item: item["unique_data_id"])
        ]
        paths = {asset[key] for key in ("video", "dom") for asset in assets if asset[key] in repo_files}
        primary = next((asset["video"] for asset in assets if asset["video"] in paths), None)
        volume = sum(sizes[path] for path in paths) if paths and all(path in sizes for path in paths) else None
        yield dict(
            dataset="PSAI", configuration="default", split="train", task_id=task_id,
            task_name=row["task_name"], description=row["task_name"], application=app,
            os=strings(item["os"] for item in rows), environment=strings(item["appType"] for item in rows),
            category=strings(subcategories) or row["category"], difficulty=strings(item["difficulty"] for item in rows),
            family=family, template_id=task_id, observation_count=len(rows), human_demonstrations=len(rows),
            provenance="Human captures per publisher",
            observation_ids=compact(assets), screenshots="Embedded at dataset level; presence uninspected per record",
            videos=str(sum(asset["video"] in paths for asset in assets)) + " file(s) in Hub index",
            click_traces="Events column at dataset level", keyboard_traces="Events column at dataset level",
            dom_accessibility=str(sum(asset["dom"] in paths for asset in assets)) + " DOM package(s) in Hub index",
            ground_truth="No independent final-state oracle documented for the release",
            requires_authentication=strings(item["requires_login"] for item in rows),
            external_apps=app, reproducible_environment="No resettable application state verified",
            data_size_bytes=volume, license="MIT", source_url=f"{PSAI}/blob/{PSAI_REV}/{quote(primary)}" if primary else PSAI,
            supporting_url=f"{PSAI}/blob/{PSAI_REV}/README.md",
        )


def a11y(folder):
    by_task = defaultdict(list)
    full_metadata = {
        file["rfilename"] for file in read(folder, "a11y-hub.raw")["siblings"]
    }
    reduced_metadata = {
        file["rfilename"] for file in read(folder, "a11y-reduced-hub.raw")["siblings"]
    }
    for path in sorted(reduced_metadata):
        if match := re.search(r"/metadata_(\d+)\.json$", path):
            by_task[int(match.group(1))].append(path)
    groups = ["Web and browsing", "System operations", "Document editing", "Cross-application workflow", "Media"]
    for task_id, paths in sorted(by_task.items()):
        record = read(folder, f"a11y-task-{task_id}.raw")
        task = record["task"]
        assert task["task_id"] == task_id
        example = f"SU/SU1/{task_id}/metadata_{task_id}.json"
        apps = strings(item["app"] for item in record["session"]["applications"])
        humans = sum(path.startswith(("BLVU/", "SU/")) for path in paths)
        video_count = sum(path.rsplit("/", 1)[0] + "/screen.mp4" in full_metadata for path in paths)
        yield dict(
            dataset="A11y-CUA", configuration="Full and Reduced mirror", task_id=task_id,
            task_name=task["task_title"], description=task["instruction"], application=apps, os="Windows",
            environment="Desktop study environment; Chrome for web tasks", category=task["task_group"],
            family=groups[(task_id - 1) // 12], observation_count=len(paths), human_demonstrations=humans,
            agent_trajectories=len(paths) - humans, provenance="Human and agent study sessions",
            observation_ids=compact(paths), videos=f"{video_count} screen.mp4 files in full Hub index",
            click_traces="Desktop/web event files; coverage varies",
            keyboard_traces="Desktop/web event files; coverage varies",
            dom_accessibility="Windows UIA and Chrome DOM at dataset level",
            expected_final_state=task["instruction"],
            ground_truth="Human self-report and agent manual verification; no resettable oracle verified",
            external_apps=apps, reproducible_environment="Windows study apps and fixtures need reconstruction",
            license="CC BY 4.0", source_url=f"{A11Y}/blob/{A11Y_REV}/{example}",
            supporting_url="https://huggingface.co/datasets/berkeley-hci/A11y-CUA",
            notes="Application list comes from one representative sighted run and includes incidental apps.",
        )


def sop_cases(folder):
    for config, title in SOP_TITLES.items():
        name = f"data/{config}/test_set_with_outputs.csv"
        local = folder / ("sopfile-" + name.replace("/", "-") + ".raw")
        meta_path = folder / f"sop-meta-{config}.raw"
        metadata = json.loads(meta_path.read_bytes()) if meta_path.exists() else {}
        columns = metadata.get("output_columns", ["expected_output"])
        if config == "email_intent":
            # data.csv is byte-structure-equivalent to the main branch of the malformed test file.
            clean_name = f"data/{config}/data.csv"
            clean = folder / ("sopfile-" + clean_name.replace("/", "-") + ".raw")
            source = f"{SOP}/blob/{SOP_REV}/{clean_name}"
            with clean.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            conflicted = local.read_text(encoding="utf-8")
            upper, lower = conflicted.split("\n=======\n")
            lower = lower.split("\n>>>>>>>", 1)[0]
            assert list(csv.DictReader(io.StringIO(lower))) == rows
            upper_rows = list(csv.DictReader(io.StringIO(upper.split("\n", 1)[1])))
            exports = [
                ("test", "row", source, columns, rows),
                ("upstream conflict branch", "conflict-row", f"{SOP}/blob/{SOP_REV}/{name}",
                 ["email_intent", "final_decision"], upper_rows),
            ]
        else:
            with local.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            exports = [("test", "row", f"{SOP}/blob/{SOP_REV}/{name}", columns, rows)]
        for split, prefix, source, output_columns, rows in exports:
            for index, row in enumerate(rows, 1):
                values = {column: row[column] for column in output_columns if row.get(column) not in (None, "")}
                yield dict(
                    dataset="SOP-Bench", configuration=config, split=split, task_id=f"{prefix}-{index:04}",
                    task_name=title, description=metadata.get("description", title), category=config, family=title,
                    template_id=config, human_demonstrations=0, agent_trajectories=0,
                    provenance="Published structured benchmark fixture", screenshots="No GUI screenshots verified",
                    videos="No GUI demonstrations", click_traces="No GUI demonstrations", keyboard_traces="No GUI demonstrations",
                    sop=f"{SOP}/tree/{SOP_REV}/data/{config}",
                    expected_output=compact(values) if values else None,
                    ground_truth="Published expected output columns",
                    reproducible_environment="Mock tool environment; browser UI would need construction",
                    license="CC BY-NC 4.0", source_url=source,
                    supporting_url=f"{SOP}/tree/{SOP_REV}/data/{config}",
                    notes=("Case ID is the 1-based position in this export. The conflict branch has a separate schema."
                           if prefix == "conflict-row" else "Case ID is the 1-based position in this export."),
                )



def marble(folder):
    titles = {"invoice-follow-up": "Follow up on an overdue invoice",
              "purchase-routing": "Route a purchase request"}
    finals = {"demo-01": "Reminder draft saved", "demo-02": "Follow-up date saved"}
    for file in sorted(folder.glob("data-*-rollouts-*.json.raw")):
        row = json.loads(file.read_bytes())
        workflow, task_id = row["workflow_id"], row["rollout_id"]
        path = f"data/{workflow}/rollouts/{task_id}.json"
        description = " → ".join(dict.fromkeys(event["target"] for event in row["events"]))
        asset = row["recording"]
        yield dict(
            dataset="Marble examples", configuration=workflow, task_id=task_id, task_name=titles[workflow],
            description=description, application="Marble practice desk", environment="Local browser page",
            category="Finance and operations", family=titles[workflow], template_id=workflow,
            observation_count=1, human_demonstrations=0, agent_trajectories=0, synthetic_rollouts=1,
            provenance=row["provenance"], observation_ids=task_id,
            videos=f"{MARBLE}data/{workflow}/{asset}" if asset else "No recording",
            click_traces="Click events", keyboard_traces="Type event in demo-01" if task_id == "demo-01" else None,
            sop=f"{MARBLE}data/{workflow}/workflow.json",
            expected_final_state=row.get("expected_receipt") or finals.get(task_id),
            ground_truth="Explicit expected receipt" if "expected_receipt" in row else "Observed branch and fixture receipt",
            requires_authentication=False, reproducible_environment="Organizer supplies local practice page",
            license="No explicit license found in pinned repository", source_url=MARBLE+path,
            supporting_url=f"{MARBLE}data/{workflow}/workflow.json", notes=row.get("operator_feedback"),
        )


def gui_completion(folder):
    full_index = folder / "gui-completion-index-v3.json"
    if not full_index.exists():
        return
    for archive in json.loads(full_index.read_bytes()):
        archive_url = f'https://drive.google.com/file/d/{archive["file_id"]}/view'
        members = {member["name"]: member["size"] for member in archive["members"]}
        for path in sorted(members):
            if not path.endswith("/trajectory.json"):
                continue
            _, route, provider, task_id, _ = path.split("/")
            sop_path = path.removesuffix("trajectory.json") + "sop.json"
            procedure = json.loads(archive["examples"].get(sop_path, "{}"))
            verification = procedure.get("verification")
            label = procedure.get("task_name")
            if route == "forward":
                family = f"{provider}: SOP-driven cloud administration"
            else:
                family = f"{provider}: console exploration and navigation"
            yield dict(
                dataset="GUIOpsBench", configuration=route, split="Ops-Task Completion", task_id=task_id,
                task_name=label, description=procedure.get("goal_description"), application=provider,
                environment="Cloud console; browser", category=route, family=family,
                template_id=procedure.get("doc_id"), observation_count=1,
                human_demonstrations=0, agent_trajectories=1,
                provenance=("SOP-guided agent run" if route == "forward" else "Agent exploration; reconstructed goal"),
                observation_ids=path, screenshots="Release includes screenshots at track level",
                videos="No recording file verified", click_traces="Trajectory JSON",
                keyboard_traces="Action records where applicable", dom_accessibility="Release includes DOM snapshots",
                sop=sop_path if sop_path in members else None,
                expected_final_state=verification if isinstance(verification, str) else compact(verification) if verification else None,
                ground_truth="Procedure verification criteria" if verification else "No procedure criteria extracted",
                requires_authentication="Cloud account and suitable permissions for live replay",
                external_apps=provider, reproducible_environment="No resettable local cloud environment verified",
                data_size_bytes=members[path] + members.get(sop_path, 0), license="Dataset terms unverified",
                source_url=archive_url, supporting_url=GUI,
                notes="Size covers indexed trajectory JSON and SOP only. Clicks and screenshots were not audited per episode.",
            )


def workflow_rows(rows):
    grouped = defaultdict(list)
    for row in rows:
        key = (row["dataset"], row["family"])
        grouped[key].append(row)
    for (dataset, family), group in sorted(grouped.items()):
        first = group[0]
        def total(key):
            values = [row[key] for row in group if isinstance(row.get(key), int)]
            return sum(values) if values else None
        yield dict(
            workflow_family=family, description=f'{len(group)} cataloged task or case IDs. Example: {first["task_name"]}',
            dataset_sources=dataset, unique_tasks_or_cases=len(group),
            human_demonstrations=total("human_demonstrations"), agent_trajectories=total("agent_trajectories"),
            synthetic_rollouts=total("synthetic_rollouts"), archive_only_index_entries=total("archive_only_index_entries"),
            evaluation_samples=total("observation_count") if dataset == "GUIOpsBench" else None,
            applications=strings(row.get("application") for row in group)[:1000],
            available_ground_truth=strings(row.get("ground_truth") for row in group),
            reproducibility=first["reproducible_environment"],
            representative_task_ids=strings(row["task_id"] for row in group[:5]),
            representative_source_links=strings(row["source_url"] for row in group[:3]),
        )


def write_csv(path, rows, fields=None):
    rows = list(rows)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("--out", type=Path, default=Path("research/dataset_analysis"))
    args = parser.parse_args()
    extractors = [wonderbread, psai, a11y, sop_cases, marble, gui_completion]
    rows = [row for extract in extractors for row in extract(args.metadata)]
    keys = [(row["dataset"], row.get("configuration"), row["task_id"]) for row in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate dataset/configuration/task keys")
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "workflow_catalog.csv", rows, FIELDS)
    write_csv(args.out / "workflow_clusters.csv", workflow_rows(rows))
    print("Catalog task/case count by dataset:", dict(Counter(row["dataset"] for row in rows)))


if __name__ == "__main__":
    main()
