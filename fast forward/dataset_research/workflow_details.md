# What the recorded workflows actually show

The observed sequence below refers to reviewed traces or source study descriptions. The decision branches and proposed assistant behaviors indicate how to test the workflow on new inputs.

## Pending-order follow-up

2 variants · 8 human demos · 8 human videos · 8 paired video/log files · ≥1 synchronized.

- **Observed.** WONDERBREAD 494 and 495 end in a pending-order history entry with the supplied comment and a visible notification indicator. The recordings show keyword search by button and Enter, and explicit status/customer filters. The same goal does not require the same row position or input sequence. [Original example 494](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Dashboard → Orders → find the matching pending order → Notes → enter supplied text → select notification → submit → visible history. Duration and step units are source-specific: 48.7–48.7 seconds across 1 measured recordings; 11–18 events across 8 measured recordings.
- **Audited learning evidence.** 1 Excellent, 0 Good, 3 Partial, 0 Poor and 4 Unknown human records. Retrieve a search or filter recipe, then map semantic note and receipt actions from the trace.
- **What changes between runs.** The recording supplies intent and wording. Duplicate detection, exact approval, and proactive silence are proposed product behaviors.
- **Delegation and human judgment.** The rep opens Notes for a verified pending order and pauses after establishing contact intent. Confirm recipient and exact text, accept corrections or dismissal, and approve the simulated update.
- **Observable checks.** Correct order, exact note, notification state, no duplicate, valid approval.
- [Recording evidence and retrieval](top_10_workflow_evidence/pending-order-follow-up/README.md)

## Transfer web tabular data into a sheet

4 variants · 19 human demos · 19 human videos · 19 paired video/log files · ≥2 synchronized.

- **Observed.** A11y-CUA task 40 records the same instructed web-to-Excel transfer across two human cohorts and several agent conditions. PSAI supplies neighboring browser CSV extraction/import tasks. BLVU/BLVU5/40 uses a keyboard-based path and fills the second cell just before the recording ends. SU/SU6/40 types the titles. Narrow or clipped cells call for checking their actual values. [Original example 40](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/40/metadata_40.json)
- **Workflow structure.** Open source → identify table or file → extract selected values → switch to spreadsheet → paste/import → inspect populated cells. Duration and step units are source-specific: 75.4–1458.3 seconds across 25 measured recordings; 50–4491 events across 25 measured recordings.
- **Audited learning evidence.** 1 Excellent, 1 Good, 0 Partial, 0 Poor and 17 Unknown human records. Learn table selection, browser export or clipboard steps and spreadsheet placement.
- **What changes between runs.** The user decides target sheet and overwrites. Author self-report gives context; compare actual cell matrices in a new evaluator.
- **Delegation and human judgment.** A stable table is visible and the analyst opens or focuses a matching destination. Clarify columns and destination range. Preview before overwriting cells.
- **Observable checks.** Check exact rows, header order, destination cells, and no truncation.
- [Recording evidence and retrieval](top_10_workflow_evidence/web-data-to-sheet/README.md)

## Place a spreadsheet chart in a presentation

2 variants · 17 human demos · 17 human videos · 17 paired video/log files · ≥3 synchronized.

- **Observed.** A11y-CUA task 43 instructs a user to export a chart as an image and insert it into a presentation. A PSAI task transfers an Excel chart through copy and paste instead. SU/SU8/43 shows the chart in slide 2. BLVU/BLVU4/43 does so right before the recording ends, after an earlier blank slide. [Original example 43](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/43/metadata_43.json)
- **Workflow structure.** Select chart → copy or export → switch to slide → choose destination → insert → inspect rendered slide. Duration and step units are source-specific: 36.0–1464.6 seconds across 22 measured recordings; 0–1128 events across 23 measured recordings.
- **Audited learning evidence.** 0 Excellent, 3 Good, 0 Partial, 0 Poor and 14 Unknown human records. Learn chart selection, export or copy, destination switch and insert.
- **What changes between runs.** Keep image and editable object modes explicit. Approval depends on the destination and whether an existing chart is replaced.
- **Delegation and human judgment.** A chart is selected and the operator opens a compatible destination slide. Confirm the target slide and linked or static output before insertion.
- **Observable checks.** Check source chart fingerprint, destination slide and inserted object.
- [Recording evidence and retrieval](top_10_workflow_evidence/sheet-to-slide/README.md)

## Draft a refund request from an order

10 variants · 48 human demos · 48 human videos · 48 paired video/log files · ≥1 synchronized.

- **Observed.** Trace 528 @ 2023-12-27-08-40-56 uses account order history and a second result page before opening a contact draft. 653 @ 2024-01-02-00-54-09 accesses the same order via another result row and copies a SKU for the draft. The inspected examples stop at the entered text. No external send was observed. [Original example 528](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Account → order history → identify purchase and item → capture order/SKU → Contact Us → compose draft. Duration and step units are source-specific: 74.8–74.8 seconds across 1 measured recordings; 4–15 events across 48 measured recordings.
- **Audited learning evidence.** 1 Excellent, 0 Good, 1 Partial, 0 Poor and 46 Unknown human records. Learn navigation from order history to the contact form and extract required facts.
- **What changes between runs.** Product defect and desired remedy require user input. An evidence-grounded draft can be delegated and checked without delivery.
- **Delegation and human judgment.** A specific affected item is selected and the user signals a refund problem. Confirm order and issue description. Let the user edit the draft without sending externally.
- **Observable checks.** Correct item and order, required facts present, draft remains unsent.
- [Recording evidence and retrieval](top_10_workflow_evidence/refund-request/README.md)

## Update on-hand stock from a receipt

3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.

- **Observed.** 768 @ 2023-12-31-04-23-22 searches the catalog and chooses an exact size/color SKU before editing quantity and saving. The benchmark expects quantity five and an in-stock state. After the save toast, the clip still shows Out of Stock with quantity five. A second recording, 768 @ 2024-01-04-20-15-19, explicitly uses the stock selector and the final screenshot confirms quantity five and In Stock. [Original example 768](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Catalog → Products → match exact SKU → inspect old quantity → edit field → save → verify quantity and availability. Duration and step units are source-specific: 31.4–31.4 seconds across 1 measured recordings; 9–38 events across 18 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 2 Partial, 0 Poor and 16 Unknown human records. Learn product resolution, quantity editing and visible save paths.
- **What changes between runs.** The interpretation of a receipt as increment versus replacement requires confirmation. Retry safety needs a new fixture oracle.
- **Delegation and human judgment.** The receipt item and quantity are visible and the clerk opens its inventory record. Clarify add versus replace, SKU variant and any discrepancy before approval.
- **Observable checks.** Correct record, previous plus received amount, one mutation, correct receipt.
- [Recording evidence and retrieval](top_10_workflow_evidence/stock-receipt/README.md)

## Draft and assign a GitLab issue

12 variants · 60 human demos · 60 human videos · 60 paired video/log files · ≥1 synchronized.

- **Observed.** 658 @ 2023-12-25-09-37-13 reaches the issue composer via a global repo search, fills title, assignee and due date, and creates issue 1534. A separate 659 run typed a date different from the benchmark request. A created issue can still fail field checks. [Original example 658](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** GitLab project → Issues → New issue → enter title → optional assignee/date → create → read back exact fields. Duration and step units are source-specific: 60.2–60.2 seconds across 1 measured recordings; 4–17 events across 60 measured recordings.
- **Audited learning evidence.** 1 Excellent, 0 Good, 1 Partial, 0 Poor and 58 Unknown human records. Infer the project-to-composer path and optional assignee and due-date branches.
- **What changes between runs.** Human intent and permissions determine project and assignee. Use a test fixture and confirm before creating.
- **Delegation and human judgment.** The issue composer is open with a stable project and incomplete known fields. Disambiguate project and assignee, preview content, then wait for approval.
- **Observable checks.** Inspect the new issue's project, title, exact assignee, date and duplicate count.
- [Recording evidence and retrieval](top_10_workflow_evidence/issue-draft-and-assignment/README.md)

## Run a date-range operations report

10 variants · 49 human demos · 49 human videos · 49 paired video/log files · ≥1 synchronized.

- **Observed.** Task 704 takes the request's March 15 reference date to the Orders report for February 1–28. The selected 704 recording reaches the report and shows submitted values. Other task IDs vary the report or period. [Original example 704](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Sales dashboard → Reports → select report type → enter From/To → show report → read the populated result. Duration and step units are source-specific: 32.0–32.0 seconds across 1 measured recordings; 7–10 events across 49 measured recordings.
- **Audited learning evidence.** 1 Excellent, 0 Good, 0 Partial, 0 Poor and 48 Unknown human records. Extract report menu, blank date fields, range entry and visible report state from repeats.
- **What changes between runs.** Confirm calendar semantics and provide the date rationale. An empty form alone cannot tell the agent which period to use.
- **Delegation and human judgment.** An empty report form has a known purpose and a user-supplied or saved period. Clarify the period or report type, show exact dates and accept a correction.
- **Observable checks.** Check report route, normalized boundaries, range policy and visible result.
- [Recording evidence and retrieval](top_10_workflow_evidence/period-report/README.md)

## Read a bestsellers report

7 variants · 35 human demos · 35 human videos · 35 paired video/log files · ≥2 synchronized.

- **Observed.** Tasks 0 and 1 visit the same Magento Bestsellers report from the dashboard. Task 0 seeks a product in a calendar year, while task 1 seeks a brand in a quarter; the latter needs a brand aggregation across product rows. [Original example 0](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Reports → Bestsellers → choose dates/period → show report → read or aggregate visible quantity rows. Duration and step units are source-specific: 24.2–31.2 seconds across 2 measured recordings; 8–15 events across 35 measured recordings.
- **Audited learning evidence.** 1 Excellent, 0 Good, 1 Partial, 0 Poor and 33 Unknown human records. Learn shared report navigation and different period and aggregation paths.
- **What changes between runs.** Same route can conceal the report dimension. Clarify brand versus product and verify the lower-level mapping.
- **Delegation and human judgment.** The report has opened and the date and report dimension are known or worth clarifying. Ask product versus brand when ambiguous and preview the applied filter.
- **Observable checks.** Verify date and grouping, derive correct rank and handle a tie consistently.
- [Recording evidence and retrieval](top_10_workflow_evidence/bestsellers-report/README.md)

## Turn a selected cell range into a chart

3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.

- **Observed.** A11y-CUA task 30 holds a chart-creation instruction constant across human conditions. PSAI supplies related pie and bar chart tasks. In sampled task 30 videos, one chart included an extra series and another used a line chart for the requested bar-chart goal. Verify dataset range, chart type and labels independently. [Original example 30](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/30/metadata_30.json)
- **Workflow structure.** Select the source cells → open Insert Chart → choose a chart type → inspect data range, series and output. Duration and step units are source-specific: 26.3–1266.1 seconds across 24 measured recordings; 0–1840 events across 24 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 2 Partial, 0 Poor and 16 Unknown human records. Compare keyboard and mouse routes to Insert Chart and map range/series settings.
- **What changes between runs.** Ask what comparison the chart should communicate and verify exact range and output in a local fixture.
- **Delegation and human judgment.** The user selects a structured data range and signals analysis intent. Confirm chart type, axes or headers when more than one interpretation fits.
- **Observable checks.** Compare range, series, chart type, labels and output location.
- [Recording evidence and retrieval](top_10_workflow_evidence/spreadsheet-chart/README.md)

## Attach carrier tracking to an order

4 variants · 16 human demos · 16 human videos · 16 paired video/log files · Unknown synchronized.

- **Observed.** 496 @ 2023-12-31-00-26-31 opens order 299, enters the shipment workflow, adds a carrier and number, and clicks Submit Shipment. Its action trace supports learning the sequence. Final carrier/number agreement needs explicit inspection. [Original example 496](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Sales → Orders → matching order → Ship → add tracking → set carrier and number → submit shipment → inspect receipt. Duration and step units are source-specific: duration unknown; 8–20 events across 16 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 1 Partial, 0 Poor and 15 Unknown human records. Retrieve the selected order, shipment form and carrier-specific field actions.
- **What changes between runs.** The assistant must distinguish writing a tracking reference from creating a shipment. Scope and approval need fresh labels.
- **Delegation and human judgment.** The order and source tracking value are visible while the shipment form is ready. Ask if the carrier or shipment is ambiguous, then require approval before save.
- **Observable checks.** Match order and shipment, carrier and number, unique visible history entry.
- [Recording evidence and retrieval](top_10_workflow_evidence/tracking-entry/README.md)

## Summarize customer review evidence

10 variants · 50 human demos · 50 human videos · 50 paired video/log files · ≥1 synchronized.

- **Observed.** The inspected 120 recording opens the review list for the specified product and shows several approved reviews. One review supports the comfort theme. Positive and negative task templates differ in the evidence the operator is seeking. [Original example 120](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Reports → review-by-product page → product lookup → open matching reviews → inspect the relevant evidence. Duration and step units are source-specific: 18.7–18.7 seconds across 1 measured recordings; 5–13 events across 50 measured recordings.
- **Audited learning evidence.** 0 Excellent, 1 Good, 0 Partial, 0 Poor and 49 Unknown human records. Retrieve the route from a SKU to approved reviews and a bounded evidence selection sequence.
- **What changes between runs.** Ask what dimension to summarize and cite specific review IDs. The source reference is a partial answer.
- **Delegation and human judgment.** The SKU and reviews are settled, and the user has shown an analysis goal or preference. Ask whether to focus on praise or issues. Accept dismissal and review-source corrections.
- **Observable checks.** Check SKU, approved-review scope, selected IDs and cited excerpts.

## Draft a merge-request follow-up

8 variants · 37 human demos · 37 human videos · 37 paired video/log files · ≥1 synchronized.

- **Observed.** 415 @ 2023-12-29-08-25-13 reviews a thread then posts an author mention. 416 @ 2024-02-09-19-47-51 uses the review requests view and posts a thank-you after reading the author reply. 417 follows the reminder branch on a different review. [Original example 415](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Assigned reviews → relevant merge-request thread → inspect latest author response → draft thank-you or reminder → check thread. Duration and step units are source-specific: 16.4–96.2 seconds across 2 measured recordings; 6–17 events across 37 measured recordings.
- **Audited learning evidence.** 1 Excellent, 1 Good, 1 Partial, 0 Poor and 34 Unknown human records. Extract review outstanding state, last author response and draft or mention actions.
- **What changes between runs.** Propose evidence and wording for review. Avoid inferring that a thread view alone implies intent to post.
- **Delegation and human judgment.** The reviewer opens an assigned thread and pauses after reaching its last relevant comment. Show the branch evidence and proposed reply. Confirm target and draft.
- **Observable checks.** Correct thread and reply branch. Verify no external publish on cancel.

## Draft product copy from review quotes

5 variants · 23 human demos · 23 human videos · 23 paired video/log files · Unknown synchronized.

- **Observed.** Task 464 is indexed with recording IDs and reviewed at the metadata level. [Original example 464](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Learn review selection, quote collection and product editing path. Duration and step units are source-specific: duration unknown; 14–33 events across 23 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 0 Partial, 0 Poor and 23 Unknown human records. Learn review selection, quote collection and product editing path.
- **What changes between runs.** Requires source attribution and text quality beyond ordinary form correctness.
- **Delegation and human judgment.** Relevant product review evidence is visible and the operator opens the listing editor. Confirm exact quote and SKU, show a diff and preserve draft status.
- **Observable checks.** Match quote to source and target product; send no update on cancel.

## Create a sender-based mail routing rule

3 variants · 3 human demos · 3 human videos · 3 paired video/log files · Unknown synchronized.

- **Observed.** PSAI gives three exact task templates for sender-based routing in Outlook or Gmail. These provide direct evidence for rule creation. The trigger based on repeated manual filing is a design hypothesis. [Original example cm9kmd2ch00102g0vrpj5h4yc](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9kmd3jw002m2g0v44szxrz8.mp4)
- **Workflow structure.** Open mail options → create rule → specify sender → select target folder → inspect rule before enabling. Duration and step units are source-specific: 39.9–50.5 seconds across 3 measured recordings; 1058–2698 events across 3 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 0 Partial, 0 Poor and 3 Unknown human records. Learn mail-settings navigation, sender condition and target folder assignment.
- **What changes between runs.** Show rule scope and effect. Ask whether it should apply to existing mail or future mail only.
- **Delegation and human judgment.** Repeated moves to the same folder and stable sender create an offer opportunity. Ask about scope and existing mail. Preview affected messages and wait for approval.
- **Observable checks.** Check exact sender, target folder, rule scope and active state.

## Correct an order's shipping address

5 variants · 24 human demos · 24 human videos · 24 paired video/log files · Unknown synchronized.

- **Observed.** Task 538 is indexed with recording IDs and reviewed at the metadata level. [Original example 538](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)
- **Workflow structure.** Learn order lookup, edit panel, field reconciliation and save readback. Duration and step units are source-specific: duration unknown; 16–31 events across 24 measured recordings.
- **Audited learning evidence.** 0 Excellent, 0 Good, 0 Partial, 0 Poor and 24 Unknown human records. Learn order lookup, edit panel, field reconciliation and save readback.
- **What changes between runs.** Has high real-world impact. Use fictional addresses and a simulated save only.
- **Delegation and human judgment.** The order is identified and an authorized replacement address is present. Preview changed fields, ask about conflicts, approve before save.
- **Observable checks.** Compare target order and normalized address fields, and check cancellation.

## Additional workflow leads from the recording audit

- **Shortlist software for procurement.** PSAI task cef5a3fed4eeef8beca89c388 and recording cmdycjjt5009y4orhl9x4rke1 show an operator opening Capterra's CRM category, applying a sort, comparing two rating pages, then writing the conclusion in Notepad. An isolated fixture could compare selected listing IDs, review counts and ranking constraints. The single verified recording and ambiguity about default versus applied sort make this an exploration candidate. [PSAI recording](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cmdycjjt5009y4orhl9x4rke1.mp4)
- **Transfer a chart between apps.** Office media and logs show clipboard, image-export and paste-special variants. The rendered artifact and its editability are separate outcome checks. [Paired media audit](psai_a11y_appendix.md)
