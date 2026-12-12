#!/usr/bin/env python3
"""Score the shortlist and attach evidence from the generated task catalog."""

import argparse
import csv
from pathlib import Path

WEIGHTS = {
    "feasibility": 20, "proactive_fit": 20, "evaluation_ground_truth": 15,
    "human_demo_availability": 10, "handoff_quality": 10, "demo_clarity": 10,
    "computer_use_depth": 5, "generalization": 5, "commercial_relevance": 5,
}

# Score order follows the rubric above. Setup and judgments are team estimates.
CANDIDATES = [
    ("Pending-order follow-up", "WONDERBREAD", "494 495", (4,5,5,5,5,5,5,4,4), "Medium",
     "Local practice order desk", "Visible approval, durable receipt, two order variants and timing negatives",
     "Requires a scoped fixture and a browser adapter", "Infer intent only when contact evidence exists",
     "Order and exact note via WebArena; fixture adds authorization and notification status"),
    ("Relative-date sales-order reports", "WONDERBREAD", "704 705 707", (5,4,5,5,3,4,4,5,3), "Low to medium",
     "Local report screen with resettable dates", "Three in-scope variants plus tax/refund neighbors; readable oracle",
     "Shallower operator control than order updates", "Calendar semantics and incorrect report type",
     "Route and date checks"),
    ("Overdue invoice follow-up", "Marble examples", "demo-01 demo-02", (5,5,4,1,5,4,4,3,3), "Low",
     "Supplied offline invoice desk", "Two intuitive branches; in-context authorization",
     "Two synthetic recordings; organizer example", "Small seed set and unverified redistribution terms",
     "Branch/source reply and local visible saved result"),
    ("Summarize product reviews", "WONDERBREAD", "120 121 122 213", (4,4,3,5,3,4,4,5,4), "Medium",
     "Local multi-product review fixture", "Many product variants, read-only browser action",
     "Open-ended claim quality", "Cherry-picked or unsupported summary",
     "Reference aspect; fixture review IDs and source spans; human judgment for wording"),
    ("Bestselling products and brands", "WONDERBREAD", "0 1 2 3 4", (4,4,4,5,3,3,4,4,3), "Medium",
     "Local report and product-brand lookup", "Same URL with different outputs gives real ambiguity",
     "Brand totals need structured evidence", "Conflating a top product and a top brand",
     "Annotated answers; date, aggregation and result oracle in mock"),
    ("Purchase routing", "Marble examples", "P-101 P-102 P-103 P-104", (4,4,5,1,5,3,4,4,3), "Low to medium",
     "Supplied practice desk; browser mode or 4.7 GB stock desktop", "Four route receipts and explicit feedback",
     "Synthetic action traces and organizer example", "Conflicting constraints; avoid downloading desktop if browser suffices",
     "Exact expected receipt"),
    ("Draft and assign GitLab issues", "WONDERBREAD", "658 659 660 808 809", (3,4,4,5,4,3,4,4,3), "Medium",
     "Isolated GitLab-like issue composer", "Owner and due date easy to verify; useful approval",
     "Ticket intent cannot be inferred merely from opening the repo", "Correct repo and assignee",
     "WebArena final-state checks and fixture fields"),
    ("Enter order tracking information", "WONDERBREAD", "496 497 499 500", (3,4,4,4,4,4,4,4,4), "Medium",
     "Seeded order and carrier form", "Ordered data entry and a meaningful pre-save check",
     "Extra carrier and shipment states", "Wrong carrier, order or invalid tracking number",
     "WebArena checked outcome and fixture readback"),
    ("Filter orders by status", "WONDERBREAD", "676 677 678 679 680", (5,3,4,5,2,3,3,4,3), "Low",
     "Seeded order list", "Reliable browser filters and empty-result scenarios", "Small benefit per offer",
     "Intent ambiguity on a generic list", "Status filter state and expected result IDs"),
    ("Draft GitLab review follow-up", "WONDERBREAD", "415 416 417", (3,4,4,4,5,3,3,3,4), "Medium to high",
     "Sandboxed issue/review thread", "Response-dependent branch and clear approval boundary",
     "Requires thread context and draft UI", "Picking stale response or wrong destination", "Recorded reply and target"),
    ("Create mail sender routing rule", "PSAI", "cm9u690s80015xm0ukcm0pchy cm9u690s80014xm0uitfya6mr cm9kmd2ch00102g0vrpj5h4yc", (3,4,3,4,4,3,4,4,4), "Medium",
     "Local mock of mail rule settings", "Multiple related human tasks; clear preview",
     "No source outcome oracle or resettable mailbox", "Rule scope and unintended future rerouting",
     "Fixture can verify sender, folder and rule scope"),
    ("Update inventory quantities", "WONDERBREAD", "768 769 770", (3,4,4,4,4,3,3,3,4), "Medium",
     "One isolated stock-entry form", "Quick verification; duplicate update makes a sharp negative case",
     "Ambiguous add versus replace behavior", "Double increment on retry", "Product and count in fixture and linked checks"),
    ("Extract product review evidence for new listing copy", "WONDERBREAD", "543 544 545 546", (3,3,3,4,4,4,4,4,4), "Medium",
     "Review list and product preview fixture", "Readable provenance and preview handoff", "Subjective copy quality and more navigation",
     "Quote accuracy and rights", "Quote-to-source match and expected product/field"),
    ("Create sales pivot or chart", "PSAI", "cm9qi2sx5000fx60wwouwsmbb cm9qi2sx7002dx60wba7rb232 cm9qi2sx6001rx60w9adtwikn", (3,4,4,3,3,3,4,4,4), "Medium",
     "One browser spreadsheet fixture", "Input range and aggregates are objectively checkable",
     "Office-like implementation effort", "Hidden range/header assumptions", "Fixture cell and aggregate oracle"),
    ("Sum recent orders by status", "WONDERBREAD", "193 194 195 196 197", (4,3,4,4,2,3,3,4,3), "Low to medium",
     "Local orders list and stable sort", "Objective totals with clear numerators",
     "Limited trust story", "Confusing partial results with full order count", "Reference amounts and fixture membership"),
    ("Filter issue triage by label", "WONDERBREAD", "102 103 104 105 106", (4,3,4,4,2,3,3,4,3), "Low to medium",
     "Local GitLab issues list", "Read-only filter and observable results",
     "Small workflow with limited operator handoff", "Same labels across repositories", "Reference location/results and mock filter"),
    ("Import web data into a spreadsheet", "A11y-CUA", "39 40 43", (3,3,4,4,3,3,3,4,4), "Medium",
     "One practice browser and sheet surface", "Paired human approaches and objectively checkable rows",
     "Source includes related cross-app variants with different goals", "Field or range mismatch", "Synthetic CSV, cells and checksums"),
    ("Schedule or draft a calendar invite", "PSAI", "cm99e73zv009m1l0wpuuypj2o cm9u690s80013xm0ua4g55w4l cma092hpn00duwu0vwocygsoz", (3,3,3,4,4,3,3,4,4), "Medium to high",
     "Sandbox calendar and seeded contacts", "Natural time/participant clarification",
     "Timezone and multi-app complexity", "Incorrect invite, time or attendees", "Mock event receipt and calendar state"),
    ("Create a GitLab milestone", "WONDERBREAD", "590 591 592 593 594", (3,3,4,4,3,3,3,4,3), "Medium",
     "Local project and milestone page", "Simple title, dates and project oracle", "Weak spontaneous trigger",
     "Date order and project choice", "Reference end state and explicit fixture fields"),
    ("Triage seller email intent", "SOP-Bench", "email_intent/row-0001 email_intent/row-0002 email_intent/row-0003", (3,3,5,1,4,3,2,4,3), "Medium",
     "Build a mailbox fixture from fictional examples", "Published response-action oracle",
     "Structured cases with no human GUI traces", "Need to independently collect historical demonstrations",
     "Published seller intent and action labels"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=Path("research"))
    args = parser.parse_args()
    with (args.research / "dataset_analysis" / "workflow_catalog.csv").open(newline="", encoding="utf-8") as file:
        catalog = {}
        for row in csv.DictReader(file):
            task_id = row["task_id"]
            if row["dataset"] == "SOP-Bench":
                task_id = f'{row["configuration"]}/{task_id}'
            catalog[row["dataset"], task_id] = row
    scored = []
    for name, dataset, ids, scores, complexity, environment, upside, downside, risk, oracle in CANDIDATES:
        assert len(scores) == len(WEIGHTS) and all(1 <= score <= 5 for score in scores)
        evidence = [catalog[dataset, task_id] for task_id in ids.split()]
        score = sum(weight * score for weight, score in zip(WEIGHTS.values(), scores)) / 5
        row = dict(
            workflow_name=name, dataset_sources=dataset, representative_task_ids=ids,
            **dict(zip(WEIGHTS, scores)), weighted_score=score,
            estimated_complexity=complexity, environment_requirements=environment,
            key_advantages=upside, key_disadvantages=downside,
            ground_truth=oracle, major_implementation_risks=risk,
            human_demos_for_representative_ids=sum(int(item["human_demonstrations"] or 0) for item in evidence),
            source_links=" | ".join(dict.fromkeys(item["source_url"] for item in evidence)),
            oracle_links=" | ".join(dict.fromkeys(item["supporting_url"] for item in evidence if item["supporting_url"])),
        )
        scored.append(row)
    scored.sort(key=lambda row: row["weighted_score"], reverse=True)
    path = args.research / "project_selection" / "ranked_workflows.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["rank", *scored[0]])
        writer.writeheader()
        for rank, row in enumerate(scored, 1):
            writer.writerow({"rank": rank, **row})
            print(f"{rank:2}  {row['weighted_score']:5.1f}  {row['workflow_name']}")


if __name__ == "__main__":
    main()
