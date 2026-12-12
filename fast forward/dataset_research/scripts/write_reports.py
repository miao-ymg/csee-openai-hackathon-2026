#!/usr/bin/env python3
"""Compose the comparison, shortlist, evaluation and decision findings from audited CSVs."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from assemble import HERE, load_csv
from candidates import CANDIDATES, WEIGHTS

SOURCES = {
    "WONDERBREAD": "https://zenodo.org/records/14094162",
    "GUIOpsBench": "https://arxiv.org/html/2611.38462v1",
    "SOP-Bench": "https://huggingface.co/datasets/amazon/sop-bench",
    "PSAI": "https://huggingface.co/datasets/anaisleila/computer-use-data-psai",
    "A11y-CUA": "https://huggingface.co/datasets/berkeley-hci/A11y-CUA",
    "Marble examples": "https://github.com/marble-company/make-it-hackathon",
}
APPS = {
    "WONDERBREAD": "Magento admin/storefront, GitLab, Reddit.",
    "GUIOpsBench": "AWS, Google Cloud, Alibaba Cloud and Volcengine consoles.",
    "SOP-Bench": "Structured input tables and mocked tools.",
    "PSAI": "Mixed consumer sites, spreadsheets, Office, Outlook and desktop apps.",
    "A11y-CUA": "Windows and Chrome, Word, Excel, PowerPoint and assistive tools.",
    "Marble examples": "Two small organizer-supplied browser desks.",
}

WORKFLOW_OBSERVATIONS = {
    "pending-order-follow-up": (
        "WONDERBREAD 494 and 495 end in a pending-order history entry with the supplied comment and a visible "
        "notification indicator. The recordings show keyword search by button and Enter, and explicit status/customer filters. "
        "The same goal does not require the same row position or input sequence.",
        "Dashboard → Orders → find the matching pending order → Notes → enter supplied text → select notification → submit → visible history.",
        "The recording supplies intent and wording. Duplicate detection, exact approval, and proactive silence are proposed product behaviors.",
    ),
    "period-report": (
        "Task 704 takes the request's March 15 reference date to the Orders report for February 1–28. "
        "The selected 704 recording reaches the report and shows submitted values. Other task IDs vary the report or period.",
        "Sales dashboard → Reports → select report type → enter From/To → show report → read the populated result.",
        "Confirm calendar semantics and provide the date rationale. An empty form alone cannot tell the agent which period to use.",
    ),
    "refund-request": (
        "Trace 528 @ 2023-12-27-08-40-56 uses account order history and a second result page before opening a contact draft. "
        "653 @ 2024-01-02-00-54-09 accesses the same order via another result row and copies a SKU for the draft. "
        "The inspected examples stop at the entered text. No external send was observed.",
        "Account → order history → identify purchase and item → capture order/SKU → Contact Us → compose draft.",
        "Product defect and desired remedy require user input. An evidence-grounded draft can be delegated and checked without delivery.",
    ),
    "product-review-evidence": (
        "The inspected 120 recording opens the review list for the specified product and shows several approved reviews. "
        "One review supports the comfort theme. Positive and negative task templates differ in the evidence the operator is seeking.",
        "Reports → review-by-product page → product lookup → open matching reviews → inspect the relevant evidence.",
        "Ask what dimension to summarize and cite specific review IDs. The source reference is a partial answer.",
    ),
    "bestsellers-report": (
        "Tasks 0 and 1 visit the same Magento Bestsellers report from the dashboard. Task 0 seeks a product in a calendar year, "
        "while task 1 seeks a brand in a quarter; the latter needs a brand aggregation across product rows.",
        "Reports → Bestsellers → choose dates/period → show report → read or aggregate visible quantity rows.",
        "Same route can conceal the report dimension. Clarify brand versus product and verify the lower-level mapping.",
    ),
    "issue-draft-and-assignment": (
        "658 @ 2023-12-25-09-37-13 reaches the issue composer via a global repo search, fills title, assignee and due date, "
        "and creates issue 1534. A separate 659 run typed a date different from the benchmark request. A created issue can still fail field checks.",
        "GitLab project → Issues → New issue → enter title → optional assignee/date → create → read back exact fields.",
        "Human intent and permissions determine project and assignee. Use a test fixture and confirm before creating.",
    ),
    "tracking-entry": (
        "496 @ 2023-12-31-00-26-31 opens order 299, enters the shipment workflow, adds a carrier and number, "
        "and clicks Submit Shipment. Its action trace supports learning the sequence. Final carrier/number agreement needs explicit inspection.",
        "Sales → Orders → matching order → Ship → add tracking → set carrier and number → submit shipment → inspect receipt.",
        "The assistant must distinguish writing a tracking reference from creating a shipment. Scope and approval need fresh labels.",
    ),
    "stock-receipt": (
        "768 @ 2023-12-31-04-23-22 searches the catalog and chooses an exact size/color SKU before editing quantity and saving. "
        "The benchmark expects quantity five and an in-stock state. After the save toast, the clip still shows Out of Stock with quantity five. A second recording, 768 @ 2024-01-04-20-15-19, explicitly uses the stock selector and the final screenshot confirms quantity five and In Stock.",
        "Catalog → Products → match exact SKU → inspect old quantity → edit field → save → verify quantity and availability.",
        "The interpretation of a receipt as increment versus replacement requires confirmation. Retry safety needs a new fixture oracle.",
    ),
    "review-follow-up": (
        "415 @ 2023-12-29-08-25-13 reviews a thread then posts an author mention. 416 @ 2024-02-09-19-47-51 uses the review "
        "requests view and posts a thank-you after reading the author reply. 417 follows the reminder branch on a different review.",
        "Assigned reviews → relevant merge-request thread → inspect latest author response → draft thank-you or reminder → check thread.",
        "Propose evidence and wording for review. Avoid inferring that a thread view alone implies intent to post.",
    ),
    "web-data-to-sheet": (
        "A11y-CUA task 40 records the same instructed web-to-Excel transfer across two human cohorts and several agent conditions. "
        "PSAI supplies neighboring browser CSV extraction/import tasks. BLVU/BLVU5/40 uses a keyboard-based path and fills the second cell just before the recording ends. SU/SU6/40 types the titles. Narrow or clipped cells call for checking their actual values.",
        "Open source → identify table or file → extract selected values → switch to spreadsheet → paste/import → inspect populated cells.",
        "The user decides target sheet and overwrites. Author self-report gives context; compare actual cell matrices in a new evaluator.",
    ),
    "spreadsheet-chart": (
        "A11y-CUA task 30 holds a chart-creation instruction constant across human conditions. PSAI supplies related pie and bar chart tasks. "
        "In sampled task 30 videos, one chart included an extra series and another used a line chart for the requested bar-chart goal. Verify dataset range, chart type and labels independently.",
        "Select the source cells → open Insert Chart → choose a chart type → inspect data range, series and output.",
        "Ask what comparison the chart should communicate and verify exact range and output in a local fixture.",
    ),
    "sheet-to-slide": (
        "A11y-CUA task 43 instructs a user to export a chart as an image and insert it into a presentation. A PSAI task transfers "
        "an Excel chart through copy and paste instead. SU/SU8/43 shows the chart in slide 2. BLVU/BLVU4/43 does so right before the recording ends, after an earlier blank slide.",
        "Select chart → copy or export → switch to slide → choose destination → insert → inspect rendered slide.",
        "Keep image and editable object modes explicit. Approval depends on the destination and whether an existing chart is replaced.",
    ),
    "mail-sender-routing": (
        "PSAI gives three exact task templates for sender-based routing in Outlook or Gmail. "
        "These provide direct evidence for rule creation. The trigger based on repeated manual filing is a design hypothesis.",
        "Open mail options → create rule → specify sender → select target folder → inspect rule before enabling.",
        "Show rule scope and effect. Ask whether it should apply to existing mail or future mail only.",
    ),
    "invoice-follow-up": (
        "Marble's synthetic demo-01 prepares a reminder after a vague payment reply. Demo-02 schedules a follow-up after an explicit promise.",
        "Overdue queue → select invoice → read reply → choose reminder or follow-up → fill form → save and inspect status.",
        "The branch is ideal for clarification and readback. Collect human executions to establish real starting cues.",
    ),
    "purchase-routing": (
        "The four synthetic practice traces represent Purchasing, Vendor review and Budget review. They include simulated reasons and expected receipts.",
        "Open request → check budget and suppliers → choose queue → verify displayed receipt.",
        "Confirm which constraint takes priority when the vendor and budget checks conflict.",
    ),
}


def num(value):
    return f"{int(value):,}" if value != "" and value is not None else "Unknown"


def ratio_label(value, unknown=None):
    if value == "" or value is None:
        return "Unknown"
    return ("≥" if int(unknown or 0) > 0 else "") + num(value)


def compact(text, max_length=210):
    text = " ".join((text or "").split())
    return text if len(text) <= max_length else text[:max_length - 1] + "…"


def tag_source(dataset, url=None):
    return f"[{dataset}]({url or SOURCES.get(dataset)})"


def wrap(text):
    return (text or "").replace("|", "&#124;").replace("\n", " ").replace("<", "&lt;").replace(">", "&gt;")


def recording_order(row):
    quality = ("Excellent", "Good", "Partial", "Poor", "Unknown")
    return (row["actor"] != "human", quality.index(row["quality"]),
            row.get("synchronized") != "True", not row.get("video_url"), row["recording_id"])


def evidence_first(tasks, demos):
    by_key = {row["task_key"]: row for row in tasks}
    order = [row["task_key"] for row in sorted(demos, key=recording_order)] + list(by_key)
    return [by_key[key] for key in dict.fromkeys(order) if key in by_key]


def exact_example(tasks, demos):
    task = evidence_first(tasks, demos)[0]
    return task["task_id"], task["original_description"] or task["description"] or task["task_name"], task["source_url"]


def source_outcome(tasks, demos):
    for task in evidence_first(tasks, demos):
        raw = task["expected_output"] or task["expected_final_state"]
        if not raw:
            continue
        try:
            value = json.loads(raw)
        except ValueError:
            return task["task_id"], compact(raw)
        if isinstance(value, dict) and "program_html" in value:
            criteria = [h.get("required_contents") for h in value["program_html"] if h.get("required_contents")]
            if criteria:
                return task["task_id"], compact(json.dumps(criteria, ensure_ascii=False))
        return task["task_id"], compact(json.dumps(value, ensure_ascii=False))
    return None, "A new fixture outcome is required."


def counts(row):
    return (f"{num(row['variants'])} variants · {num(row['human_demonstrations'])} human demos · "
            f"{ratio_label(row['human_videos'], row['human_video_status_unknown'])} human videos · "
            f"{num(row['human_videos_with_interaction_logs'])} paired video/log files · "
            f"{ratio_label(row['human_synchronized_videos'], row['human_sync_status_unknown'])} synchronized")


def overview(inventory, demos):
    lines = [
        "# Dataset overview", "",
        "These counts describe the public datasets and indexed files examined on December 11, 2026. "
        "The original release grain appears alongside the deduplicated workflow analysis.", "",
        "| Dataset | Unique tasks or cases | Workflow families | Human demos | Human videos | AI demos | Video + event traces, all origins | Objective ground truth tasks | Reproducible environment |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in inventory:
        lines.append("| " + " | ".join([
            tag_source(row["dataset"]), num(row["unique_tasks"]), num(row["workflow_families"]), num(row["human_demonstrations"]),
            num(row["human_videos"]), num(row["ai_demonstrations"]),
            ratio_label(row["video_with_interaction_logs"], row["video_with_interaction_logs_unknown"]),
            num(row["objective_ground_truth_tasks"]), wrap(row["reproducibility"]),
        ]) + " |")
    lines += [
        "", "A family is an intent group produced by explicit benchmark templates, curated cross-source memberships or "
        "semantic rules over the actual task descriptions. Unassigned task buckets remain visible and are excluded from "
        "family counts. Within a family, exact task IDs count once and recordings retain their own grain.", "",
        "A known count accompanied by unknowns is a lower bound. Video + event traces means both assets are present; "
        "confirmed synchronization requires alignment evidence. See [field definitions](#reading-the-counts).",
    ]
    for row in inventory:
        origins = Counter(demo["actor"] for demo in demos if demo["dataset"] == row["dataset"])
        lines += [
            "", f"## {row['dataset']}", "",
            f"- **Coverage.** {row['coverage']} Release records or indexed items: **{num(row['total_records'])}**. "
            f"Separately attributed recording records: **{num(row['catalog_record_count'])}**. {row['record_grain']} "
            f"{tag_source(row['dataset'])}",
            f"- **Modalities (all origins).** Clicks {ratio_label(row['click_demonstrations'], row['click_demonstrations_unknown'])}, "
            f"keyboard {ratio_label(row['keyboard_demonstrations'], row['keyboard_demonstrations_unknown'])}, "
            f"timestamps {ratio_label(row['timestamped_demonstrations'], row['timestamped_demonstrations_unknown'])}, "
            f"screenshots {ratio_label(row['screenshot_demonstrations'], row['screenshot_demonstrations_unknown'])}, "
            f"DOM {ratio_label(row['dom_demonstrations'], row['dom_demonstrations_unknown'])}, "
            f"accessibility {ratio_label(row['accessibility_demonstrations'], row['accessibility_demonstrations_unknown'])}.",
            f"- **Provenance.** {ratio_label(row['unique_human_demonstrators_known_subset'], row['published_actor_unknown_count']) if int(row['unique_human_demonstrators_known_subset'] or 0) else num(row['unique_human_demonstrators'])} distinct demonstrator IDs where attributable, "
            f"{origins['synthetic']} synthetic rollouts and {origins['unknown']} unresolved archive-only runs. "
            f"{num(row['success_recordings'])} labeled successes, {num(row['failure_recordings'])} failures, "
            f"{num(row['incomplete_recordings'])} incomplete and {num(row['outcome_unknown_recordings'])} unlabeled. "
            "Outcome definitions vary by source.",
            f"- **Access and size.** {APPS[row['dataset']]} {row['dataset_size']}. {row['accessibility']}. License is {row['license']}.",
            f"- **Limits.** {row['limitations']}",
        ]
    lines += [
        "", "## Reading the counts", "",
        "- The WONDERBREAD union includes original index pointers outside the canonical 598-task export. An extra pointer can aid retrieval and remains distinct from an attributed human demonstration.",
        "- A11y-CUA Full and Reduced are two representations of the same execution. Human success is a study self-report. AI scores use the study's adjudication.",
        "- GUIOpsBench understanding and grounding samples have IDs, labels and files at a different grain from an execution. The [sample index](guiops_sample_index.csv) lists 17,245 public members. The 942 completion episodes are in both catalogs, with different roles. Reviewer criteria and author flags are not live replay verification.",
        "- SOP-Bench unit rows are structured cases. Zero in a recording field for this source denotes absence of a human GUI capture in the release.",
        "- A conservative objective flag requires a stated exact expected result or a specific URL or application-state check. Open-ended answers, self-report, and a visible success toast alone do not qualify. Structured SOP output cases qualify at case grain.",
        "- Demonstrator IDs refer to source-attributable anonymized identities. A distinct recording or machine is insufficient to identify a person.",
        "- Aligned examples were sampled intentionally for usefulness and accessibility. They are unsuitable for estimating the share of all synchronized recordings.",
        "", "## Inspect the evidence", "",
        "- [Inventory with counts and unknown denominators](dataset_inventory.csv)",
        "- [Task-level catalog](workflow_catalog.csv) and [recording-level catalog](demonstration_catalog.csv)",
        "- [Workflow groups](workflow_clusters.csv) and [decision dashboard](dataset_dashboard.html)",
        "- [Source and measurement notes](methods.md)", "",
    ]
    return "\n".join(lines)


def ranked_md(ranked, by_task, by_demo):
    lines = [
        "# Ranked workflow shortlist", "",
        "Scores are triage estimates for a 30-hour prototype. A higher score prioritizes evidence review. "
        "The shortlist includes workflows with repeat human executions, contrasting read-only and approval-heavy paths, and synthetic fallback options.",
        "", "## Scoring rubric", "",
        "Each criterion is scored 1–5. The weighted score sums criterion weight × score ÷ five. "
        "Three evidence scores are derived from indexed human captures, sampled quality, media availability and confirmed alignment. "
        "The other scores reflect the proposed demo scope and the reviewed task evidence. "
        "An unknown alignment result cannot earn the same score as an aligned sample.", "",
        "| Criterion | Weight |", "|---|---:|",
    ]
    lines += [f"| {key.replace('_', ' ').capitalize()} | {weight}% |" for key, weight in WEIGHTS.items()]
    lines += ["", "[Exact scoring inputs and rationale](ranked_workflows.csv) · [Scoring rules](scripts/assemble.py)", ""]
    for row in ranked:
        name = row["workflow_family"]
        variant, example, url = exact_example(by_task[name], by_demo[name])
        ref_id, reference = source_outcome(by_task[name], by_demo[name])
        lines += [
            f"## {row['rank']}. {name} · {row['weighted_score']}/100", "",
            f"{row['use_case']} {counts(row)}.",
            f"Applications include {row['applications'] or 'the documented case tools'}. "
            f"{', '.join(tag_source(src) for src in row['dataset_sources'].split(' | '))}", "",
            f"**Original example [{variant}]({url})**", "",
            "> " + "\n> ".join(wrap(line) for line in example.splitlines()), "",
            f"- **Prototype and evidence.** {row['build']} {row['learning']}",
            f"- **Timing and handoff.** {row['trigger']} {row['handoff']}",
            f"- **Evaluation.** {row['deterministic']} Source ground truth: {row['ground_truth'] or 'no independent oracle found'}. "
            f"{'Example ' + str(ref_id) + ': ' if ref_id else ''}{reference}",
            f"- **Feasibility.** {row['effort']}. {row['limit']}",
        ]
        if int(row["rank"]) <= 10:
            lines.append(f"- [Recording evidence and retrieval](top_10_workflow_evidence/{row['proposal_slug']}/README.md)")
        lines.append("")
    return "\n".join(lines)


def workflow_details(ranked, by_task, by_demo):
    lines = [
        "# What the recorded workflows actually show", "",
        "The observed sequence below refers to reviewed traces or source study descriptions. "
        "The decision branches and proposed assistant behaviors indicate how to test the workflow on new inputs.", "",
    ]
    for row in ranked[:15]:
        name, slug = row["workflow_family"], row["proposal_slug"]
        demonstrations = by_demo[name]
        confirmed = Counter(d["quality"] for d in demonstrations if d["actor"] == "human")
        variant, example, url = exact_example(by_task[name], demonstrations)
        observed, topology, inference = WORKFLOW_OBSERVATIONS.get(slug, (
            f"Task {variant} is indexed with recording IDs and reviewed at the metadata level.",
            row["learning"], row["limit"],
        ))
        duration = [float(d["duration_seconds"]) for d in demonstrations if d["duration_seconds"]]
        step_counts = [int(float(d["steps"])) for d in demonstrations if d["steps"]]
        timing = f"{min(duration):.1f}–{max(duration):.1f} seconds across {len(duration)} measured recordings" if duration else "duration unknown"
        lengths = f"{min(step_counts)}–{max(step_counts)} events across {len(step_counts)} measured recordings" if step_counts else "step counts unknown"
        lines += [
            f"## {name}", "", counts(row) + ".", "",
            f"- **Observed.** {observed} [Original example {variant}]({url})",
            f"- **Workflow structure.** {topology} Duration and step units are source-specific: {timing}; {lengths}.",
            f"- **Audited learning evidence.** {confirmed['Excellent']} Excellent, {confirmed['Good']} Good, "
            f"{confirmed['Partial']} Partial, {confirmed['Poor']} Poor and {confirmed['Unknown']} Unknown human records. "
            f"{row['learning']}",
            f"- **What changes between runs.** {inference}",
            f"- **Delegation and human judgment.** {row['trigger']} {row['handoff']}",
            f"- **Observable checks.** {row['deterministic']}",
        ]
        if int(row["rank"]) <= 10:
            lines.append(f"- [Recording evidence and retrieval](top_10_workflow_evidence/{slug}/README.md)")
        lines.append("")
    lines += [
        "## Additional workflow leads from the recording audit", "",
        "- **Shortlist software for procurement.** PSAI task cef5a3fed4eeef8beca89c388 and recording "
        "cmdycjjt5009y4orhl9x4rke1 show an operator opening Capterra's CRM category, applying a sort, comparing two "
        "rating pages, then writing the conclusion in Notepad. An isolated fixture could compare selected listing IDs, "
        "review counts and ranking constraints. The single verified recording and ambiguity about default versus applied sort "
        "make this an exploration candidate. [PSAI recording](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cmdycjjt5009y4orhl9x4rke1.mp4)",
        "- **Transfer a chart between apps.** Office media and logs show clipboard, image-export and paste-special variants. "
        "The rendered artifact and its editability are separate outcome checks. [Paired media audit](psai_a11y_appendix.md)",
        "",
    ]
    return "\n".join(lines)


def evaluations(ranked, by_task, by_demo):
    lines = [
        "# Evaluation opportunities", "",
        "Use source task checks for assigned intent and outcome where available. To evaluate proactive behavior, create fresh "
        "cases with visible context prefixes, acceptable interruption windows and user responses. "
        "A recorded human click is a reference action given an assigned goal. It does not disclose whether the operator would have welcomed help.", "",
        "Across each candidate, propose 12 development and 24 held-out scenarios. Split by task family and fixture identity. "
        "Use a subset of six to eight browser runs for state verification and approval boundaries. Version the data before comparing "
        "current-state and context-aware baselines. Log both offered and suppressed decisions. Use reviewers for contested "
        "intent, user effort and natural-language quality. Score mechanical correctness separately.", "",
    ]
    for row in ranked[:20]:
        name = row["workflow_family"]
        by = by_task[name]
        ref_id, ref = source_outcome(by, by_demo[name])
        human_feedback = "Simulated operator explanations in the purchase traces." if row["proposal_slug"] == "purchase-routing" else             "Study self-reports are outcome context; assistance feedback needs collection." if "A11y-CUA" in row["dataset_sources"] else             "Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials."
        lines += [
            f"## {row['rank']}. {name}", "",
            f"- **Existing reference.** {row['ground_truth'] or 'No independent reference outcome was verified'}. "
            f"{'Task ' + str(ref_id) + ' records ' if ref_id else ''}{ref}",
            f"- **Deterministic.** {row['deterministic']} Count verified completions over accepted eligible runs; report failures and unverified outcomes.",
            f"- **Judge.** {row['judge']} Use evidence quotes, a blind rubric and human adjudication for disagreements.",
            f"- **Human labels and feedback.** Label when to offer, wait or ask. {row['trigger']} {human_feedback}",
            f"- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. "
            "Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.",
            f"- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. "
            f"Inspect the failed cases relevant to this workflow: {row['limit']} Compare a targeted correction on unchanged holdout cases.",
            "",
        ]
    return "\n".join(lines)


def findings(inventory, clusters, ranked, demos):
    totals = {row["dataset"]: row for row in inventory}
    human = sorted((row for row in inventory if int(row["human_demonstrations"] or 0)),
                   key=lambda row: -int(row["human_demonstrations"]))
    largest = sorted((row for row in clusters if int(row["human_demonstrations"]) and
                      not row["workflow_family"].startswith("Unassigned")),
                     key=lambda row: -int(row["human_videos"] or 0))[:6]
    synced = [row for row in ranked if int(row["human_synchronized_videos"] or 0)]
    multi_person = sorted((row for row in ranked if int(row["unique_human_demonstrators_known_subset"] or 0) > 1),
                          key=lambda row: -int(row["unique_human_demonstrators_known_subset"]))
    num_good = sum(d["quality"] in ("Excellent", "Good") and d["actor"] == "human" for d in demos)
    lines = [
        "# Decision findings", "",
        "The clearest candidates to compare before choosing are **pending-order follow-up**, **date-range operations reports**, "
        "and **web-to-spreadsheet transfer**. They exercise three different risks: authorization and notification, "
        "timing around a read-only task, and cross-app transfer. Refund drafting and GitLab issue creation are also well-supported "
        "workplace options. The ranking is a review queue for the team.", "",
        "## What is available", "",
        f"- **{sum(int(row['unique_tasks']) for row in inventory):,} task or case IDs** and "
        f"**{sum(int(row['catalog_record_count']) for row in inventory):,} recording or trajectory records** in the main catalogs. "
        "The recording table includes human, agent and synthetic origins with individual source identifiers.",
        f"- **Most human captures.** {', '.join(row['dataset'] + ' (' + num(row['human_demonstrations']) + ')' for row in human)}. "
        f"A purposive media/trace audit assessed {num_good} human records as Good or Excellent. "
        "WONDERBREAD offers the cleanest combination of business task definitions, screen media and exact reference checks. "
        "PSAI has broader app coverage. A11y-CUA has the strongest evidence of repeated tasks across distinct people.",
        "- **Existing reference outcomes.** WONDERBREAD's WebArena fixtures verify many exact URL, answer, and DOM conditions. "
        "SOP-Bench has structured labels with no human GUI traces. A11y-CUA human outcomes are self-reported. "
        "GUIOpsBench provides agent verification criteria and action traces.",
        "- **A saved screen can still fail.** A stock-update recording saved quantity five while the SKU remained Out of Stock. "
        "A GitLab issue was created with the wrong year, and an A11y-CUA chart displayed an extra series. "
        "Field-level checks can expose errors that the source success label or save toast does not evaluate.",
        "- **Easiest environment.** Marble's invoice and purchase examples come with small browser desks. "
        "Their synthetic inputs make them useful fallback demos. Among human-backed workflows, a narrow report fixture has the smallest surface.",
        "", "### Families with the most confirmed human videos", "",
        "| Intent family | Confirmed human videos | Human demonstrations | Task or case variants |",
        "|---|---:|---:|---:|",
    ]
    lines += [
        f"| {wrap(row['workflow_family'])} | {ratio_label(row['human_videos'], row['human_video_status_unknown'])} | "
        f"{num(row['human_demonstrations'])} | {num(row['variants'])} |" for row in largest
    ]
    lines += ["", "### Media alignment and repeat demonstrators", ""]
    if synced:
        lines.append("Confirmed synchronized examples are available for " + ", ".join(
            f"{row['workflow_family']} ({row['human_synchronized_videos']})" for row in synced[:12]) +
            ". These are verified minima from purposive spot checks, not estimates of complete coverage.")
    else:
        lines.append("Video/event coexistence was indexed. Representative synchronization evidence remains limited.")
    if multi_person:
        lines.append("Families with distinct attributed demonstrators include " + ", ".join(
            f"{row['workflow_family']} ({ratio_label(row['unique_human_demonstrators_known_subset'], row['human_demonstrator_id_unknown'])})" for row in multi_person[:8]) + ". "
            "A11y-CUA records the same 60 assigned tasks across 16 known human participants. Multiple PSAI capture IDs do not establish multiple people.")
    lines += [
        "", "## Top ten to review", "",
        "| Rank | Workflow | Score | Evidence |", "|---:|---|---:|---|",
    ]
    lines += [
        f"| {row['rank']} | [{row['workflow_family']}](top_10_workflow_evidence/{row['proposal_slug']}/README.md) | "
        f"{row['weighted_score']} | {num(row['human_demonstrations'])} human recordings over {num(row['variants'])} variants |"
        for row in ranked[:10]
    ]
    lines += [
        "", "## Three short evidence checks before selection", "",
        "1. **Pending-order follow-up.** Compare a settled note-entry visit with a read-only visit to the same order. Check that the open-form and entered-text evidence is sufficient without assuming the goal. The distinct approval and visible receipt make a controlled Langfuse experiment feasible.",
        "2. **Date-range operations reports.** Resolve one explicit and one relative range with a frozen calendar. Check the report type, dates and on-screen result. Then decide whether quiet/draft/clarify timing is compelling enough for the demo.",
        "3. **Web-to-spreadsheet transfer.** Revisit one human keyboard-first and one mouse-oriented run. Check whether a minimal browser workbook can faithfully reproduce the transfer, destination confirmation and exact-cell oracle.",
        "", "## Limits that can change the decision", "",
        "- None of the reviewed releases labels when a person wants proactive help. Any timing comparison needs held-out episode labels and explicit human feedback.",
        "- Complete screen recordings, event-log availability, verified alignment and correct outcomes are separate checks. Sampled quality and synchronization counts are lower bounds.",
        "- GUIOpsBench's paper and public archive counts differ. The public completion set contains agent-generated episodes and needs a local or authorized console environment.",
        "- A11y-CUA and PSAI provide useful alternative paths across actual applications. Shared trace goals do not guarantee compatibility with current desktop software, resettable data, or interaction preferences.",
        "- PSAI task metadata can name one app while a paired recording uses another. Reviewed draft-message captures used a different messenger, and one showed a send. Keep initial demos in an isolated fixture and verify exact visible effects. [PSAI media audit](psai_a11y_appendix.md)",
        "", "[Dashboard](dataset_dashboard.html) · [Full shortlist](ranked_workflows.md) · "
        "[Demo acquisition plan](demonstration_retrieval_plan.md) · [Evaluation opportunities](evaluation_opportunities.md)", "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=HERE)
    args = parser.parse_args()
    base = args.research
    rank = load_csv(base / "ranked_workflows.csv")
    tasks = load_csv(base / "workflow_catalog.csv")
    demos = load_csv(base / "demonstration_catalog.csv")
    clusters = load_csv(base / "workflow_clusters.csv")
    inventory = load_csv(base / "dataset_inventory.csv")
    by_task, by_demo = defaultdict(list), defaultdict(list)
    for row in tasks:
        by_task[row["workflow_family"]].append(row)
    for row in demos:
        by_demo[row["workflow_family"]].append(row)
    documents = {
        "dataset_overview.md": overview(inventory, demos),
        "ranked_workflows.md": ranked_md(rank, by_task, by_demo),
        "workflow_details.md": workflow_details(rank, by_task, by_demo),
        "evaluation_opportunities.md": evaluations(rank, by_task, by_demo),
        "final_findings.md": findings(inventory, clusters, rank, demos),
    }
    for name, content in documents.items():
        (base / name).write_text(content, encoding="utf-8")
    print("Wrote", ", ".join(documents))


if __name__ == "__main__":
    main()
