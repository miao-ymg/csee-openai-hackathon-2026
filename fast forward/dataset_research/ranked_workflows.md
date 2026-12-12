# Ranked workflow shortlist

Scores are triage estimates for a 30-hour prototype. A higher score prioritizes evidence review. The shortlist includes workflows with repeat human executions, contrasting read-only and approval-heavy paths, and synthetic fallback options.

## Scoring rubric

Each criterion is scored 1–5. The weighted score sums criterion weight × score ÷ five. Three evidence scores are derived from indexed human captures, sampled quality, media availability and confirmed alignment. The other scores reflect the proposed demo scope and the reviewed task evidence. An unknown alignment result cannot earn the same score as an aligned sample.

| Criterion | Weight |
|---|---:|
| Human demonstration evidence | 10% |
| Screen recording availability | 6% |
| Synchronized trace evidence | 7% |
| Workflow variation | 8% |
| Proactive potential | 10% |
| Human ai collaboration | 9% |
| Computer use depth | 6% |
| Objective evaluation | 10% |
| Environment reproducibility | 8% |
| Feasibility within 30h | 10% |
| Novelty | 4% |
| Commercial relevance | 5% |
| Demo impact | 7% |

[Exact scoring inputs and rationale](ranked_workflows.csv) · [Scoring rules](scripts/assemble.py)

## 1. Pending-order follow-up · 90.0/100

A store support rep records a customer update on a selected pending order. 2 variants · 8 human demos · 8 human videos · 8 paired video/log files · ≥1 synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [494](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Notify Alex Thomas in their most recent pending order with message "Yo, your order will be shipped soon!"

- **Prototype and evidence.** A local orders list and history form with a simulated notification. Retrieve a search or filter recipe, then map semantic note and receipt actions from the trace.
- **Timing and handoff.** The rep opens Notes for a verified pending order and pauses after establishing contact intent. Confirm recipient and exact text, accept corrections or dismissal, and approve the simulated update.
- **Evaluation.** Correct order, exact note, notification state, no duplicate, valid approval. Source ground truth: program_html. Example 494: [{"exact_match": "Yo, your order will be shipped soon!"}]
- **Feasibility.** 20–27 h; medium. The source provides the message and does not label the right moment to intervene.
- [Recording evidence and retrieval](top_10_workflow_evidence/pending-order-follow-up/README.md)

## 2. Transfer web tabular data into a sheet · 89.6/100

An analyst collects a website table or CSV into a spreadsheet for reuse. 4 variants · 19 human demos · 19 human videos · 19 paired video/log files · ≥2 synchronized.
Applications include EXCEL.EXE | chrome.exe | explorer.exe | Web Browser | Web Browser, Microsoft Excel. [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA), [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [40](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/40/metadata_40.json)**

> Visit wikipedia.com and search for the most popular book. Paste in the first two books under the "Between 50 million and 100 million copies" into the Excel Task ID 60.xlsx in Documents &gt; Task 60 folder.

- **Prototype and evidence.** One local source table and a sheet-like view with CSV import or paste. Learn table selection, browser export or clipboard steps and spreadsheet placement.
- **Timing and handoff.** A stable table is visible and the analyst opens or focuses a matching destination. Clarify columns and destination range. Preview before overwriting cells.
- **Evaluation.** Check exact rows, header order, destination cells, and no truncation. Source ground truth: Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Example 40: Visit wikipedia.com and search for the most popular book. Paste in the first two books under the "Between 50 million and 100 million copies" into the Excel Task ID 60.xlsx in Documents > Task 60 folder.
- **Feasibility.** 20–28 h; medium. Different applications and source inputs require a scoped fixture and careful cross-app handoff.
- [Recording evidence and retrieval](top_10_workflow_evidence/web-data-to-sheet/README.md)

## 3. Place a spreadsheet chart in a presentation · 86.4/100

A reporting teammate moves a prepared spreadsheet chart onto a target slide. 2 variants · 17 human demos · 17 human videos · 17 paired video/log files · ≥3 synchronized.
Applications include EXCEL.EXE | POWERPNT.EXE | explorer.exe | Microsoft Excel, Microsoft PowerPoint. [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA), [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [43](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/43/metadata_43.json)**

> Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents &gt; Task 63 Folder.

- **Prototype and evidence.** Two scoped local app surfaces with an image-export or clipboard handoff. Learn chart selection, export or copy, destination switch and insert.
- **Timing and handoff.** A chart is selected and the operator opens a compatible destination slide. Confirm the target slide and linked or static output before insertion.
- **Evaluation.** Check source chart fingerprint, destination slide and inserted object. Source ground truth: Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Example 43: Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents > Task 63 Folder.
- **Feasibility.** 21–29 h; medium. The commercial suites are version-specific. The two sources demonstrate different transfer paths.
- [Recording evidence and retrieval](top_10_workflow_evidence/sheet-to-slide/README.md)

## 4. Draft a refund request from an order · 86.2/100

A buyer or service rep assembles a refund request using an item and order reference. 10 variants · 48 human demos · 48 human videos · 48 paired video/log files · ≥1 synchronized.
Applications include shopping. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [528](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Draft a refund message via their "contact us" form for the phone screen protector I bought March 2023. It broke after three days of use. The shop requires the order id, the reason and the amount to refund in the message. Don't submit yet

- **Prototype and evidence.** A local order history and contact form with draft-only handoff. Learn navigation from order history to the contact form and extract required facts.
- **Timing and handoff.** A specific affected item is selected and the user signals a refund problem. Confirm order and issue description. Let the user edit the draft without sending externally.
- **Evaluation.** Correct item and order, required facts present, draft remains unsent. Source ground truth: program_html | url_match. Example 528: [{"must_include": ["refund", "it broke after three days of use", "000000180", "12.99"]}]
- **Feasibility.** 21–29 h; medium. Several tasks have partial or textual oracles. Source request wording is preassigned.
- [Recording evidence and retrieval](top_10_workflow_evidence/refund-request/README.md)

## 5. Update on-hand stock from a receipt · 85.4/100

A receiving clerk records an incoming quantity on the right product variant. 3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [768](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> 5 blue Cronus yoga pants with size 33 arrived, update the stock

- **Prototype and evidence.** A small catalog and quantity edit with current and proposed totals shown. Learn product resolution, quantity editing and visible save paths.
- **Timing and handoff.** The receipt item and quantity are visible and the clerk opens its inventory record. Clarify add versus replace, SKU variant and any discrepancy before approval.
- **Evaluation.** Correct record, previous plus received amount, one mutation, correct receipt. Source ground truth: program_html. Example 768: [{"exact_match": "5"}, {"exact_match": "1"}]
- **Feasibility.** 18–25 h; medium. Repeated execution can double an increment. Product variant identity needs a stable fixture.
- [Recording evidence and retrieval](top_10_workflow_evidence/stock-receipt/README.md)

## 6. Draft and assign a GitLab issue · 85.0/100

A developer creates a new issue, sometimes with owner and due date. 12 variants · 60 human demos · 60 human videos · 60 paired video/log files · ≥1 synchronized.
Applications include gitlab. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [658](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Create an issue in a11yproject repo with title "401 bad gateway". Assign the issue to Roshanjossey. Set due date to be the end of 2030

- **Prototype and evidence.** An isolated issues list and composer with field previews and fake contributors. Infer the project-to-composer path and optional assignee and due-date branches.
- **Timing and handoff.** The issue composer is open with a stable project and incomplete known fields. Disambiguate project and assignee, preview content, then wait for approval.
- **Evaluation.** Inspect the new issue's project, title, exact assignee, date and duplicate count. Source ground truth: program_html | url_match. Example 658: [{"exact_match": "401 bad gateway"}, {"must_include": ["Dec 31, 2030"]}, {"must_include": ["Roshan Jossey"]}]
- **Feasibility.** 19–28 h; medium. The original GitLab instance was not recreated. Repository opening alone is weak context.
- [Recording evidence and retrieval](top_10_workflow_evidence/issue-draft-and-assignment/README.md)

## 7. Run a date-range operations report · 84.8/100

A store analyst reruns an order, refund or tax report for a reporting period. 10 variants · 49 human demos · 49 human videos · 49 paired video/log files · ≥1 synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [704](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Today is 3/15/2023, generate a sales order report for last month

- **Prototype and evidence.** One local report page. Start with the Orders report, relative periods and explicit dates. Extract report menu, blank date fields, range entry and visible report state from repeats.
- **Timing and handoff.** An empty report form has a known purpose and a user-supplied or saved period. Clarify the period or report type, show exact dates and accept a correction.
- **Evaluation.** Check report route, normalized boundaries, range policy and visible result. Source ground truth: program_html | url_match. Example 704: [{"exact_match": "2/1/23"}, {"exact_match": "2/28/23"}]
- **Feasibility.** 15–22 h; high. Some paths visit different reports. Relative dates require fixed calendar semantics.
- [Recording evidence and retrieval](top_10_workflow_evidence/period-report/README.md)

## 8. Read a bestsellers report · 84.4/100

A retail analyst finds top products, brands or categories for a specified period. 7 variants · 35 human demos · 35 human videos · 35 paired video/log files · ≥2 synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [0](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> What is the top-1 best-selling product in 2022

- **Prototype and evidence.** A sales report with visible date selectors, result rows and a brand lookup. Learn shared report navigation and different period and aggregation paths.
- **Timing and handoff.** The report has opened and the date and report dimension are known or worth clarifying. Ask product versus brand when ambiguous and preview the applied filter.
- **Evaluation.** Verify date and grouping, derive correct rank and handle a tie consistently. Source ground truth: string_match. Example 0: {"exact_match": "Quest Lumaflex™ Band"}
- **Feasibility.** 17–24 h; medium. A product view can support several goals. Brand and category mapping require explicit fixtures.
- [Recording evidence and retrieval](top_10_workflow_evidence/bestsellers-report/README.md)

## 9. Turn a selected cell range into a chart · 84.0/100

A spreadsheet user creates a chart from an existing selected range. 3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.
Applications include EXCEL.EXE | explorer.exe | Google Sheets | Microsoft Excel, Google Sheets. [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA), [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [30](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/30/metadata_30.json)**

> Open Task ID 43.xlsx in Documents &gt; Task 43 folder, create a bar chart where the x-axis is "Book Title" and the y-axis is the "Days to Finish". The title of the chart is "Summer Reading

- **Prototype and evidence.** A browser sheet supporting two chart types and visible series settings. Compare keyboard and mouse routes to Insert Chart and map range/series settings.
- **Timing and handoff.** The user selects a structured data range and signals analysis intent. Confirm chart type, axes or headers when more than one interpretation fits.
- **Evaluation.** Compare range, series, chart type, labels and output location. Source ground truth: Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Example 30: Open Task ID 43.xlsx in Documents > Task 43 folder, create a bar chart where the x-axis is "Book Title" and the y-axis is the "Days to Finish". The title of the chart is "Summer Reading
- **Feasibility.** 17–24 h; medium. Live Office use depends on installed versions and fixtures; mock fidelity can dominate setup.
- [Recording evidence and retrieval](top_10_workflow_evidence/spreadsheet-chart/README.md)

## 10. Attach carrier tracking to an order · 83.2/100

A fulfillment associate copies a tracking number into an order shipment. 4 variants · 16 human demos · 16 human videos · 16 paired video/log files · Unknown synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [496](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Update order #299 with the Federal Express tracking number 8974568499

- **Prototype and evidence.** A local shipment form for two carriers with a visible tracking receipt. Retrieve the selected order, shipment form and carrier-specific field actions.
- **Timing and handoff.** The order and source tracking value are visible while the shipment form is ready. Ask if the carrier or shipment is ambiguous, then require approval before save.
- **Evaluation.** Match order and shipment, carrier and number, unique visible history entry. Source ground truth: program_html. Example 496: [{"must_include": ["Tracking number 8974568499 for Federal Express assigned"]}]
- **Feasibility.** 19–26 h; medium. Carrier and shipment matching remain application-specific. Some trace variants are sparse.
- [Recording evidence and retrieval](top_10_workflow_evidence/tracking-entry/README.md)

## 11. Summarize customer review evidence · 81.6/100

A merchandiser finds reasons customers like or dislike a selected product. 10 variants · 50 human demos · 50 human videos · 50 paired video/log files · ≥1 synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [120](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Tell me the reasons why customers like Ana Running Short

- **Prototype and evidence.** A product and review table with evidence-linked short summaries. Retrieve the route from a SKU to approved reviews and a bounded evidence selection sequence.
- **Timing and handoff.** The SKU and reviews are settled, and the user has shown an analysis goal or preference. Ask whether to focus on praise or issues. Accept dismissal and review-source corrections.
- **Evaluation.** Check SKU, approved-review scope, selected IDs and cited excerpts. Source ground truth: string_match. Example 120: {"fuzzy_match": ["It is comfortable"]}
- **Feasibility.** 17–24 h; medium. Reference answers are partial and product-wide themes can depend on review sampling.

## 12. Draft a merge-request follow-up · 80.0/100

A reviewer drafts a response after checking whether the author replied. 8 variants · 37 human demos · 37 human videos · 37 paired video/log files · ≥1 synchronized.
Applications include gitlab. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [415](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Go to the merge request on verification functions I have to review, find if the author of the merge request responded at the end, and reply "Thank you" if he did. Otherwise remind him with a simple @.

- **Prototype and evidence.** An isolated review thread with one response or reminder branch. Extract review outstanding state, last author response and draft or mention actions.
- **Timing and handoff.** The reviewer opens an assigned thread and pauses after reaching its last relevant comment. Show the branch evidence and proposed reply. Confirm target and draft.
- **Evaluation.** Correct thread and reply branch. Verify no external publish on cancel. Source ground truth: program_html. Example 415: [{"exact_match": "@davepgreene"}]
- **Feasibility.** 21–28 h; medium. Some traces are free-text posts with supplied wording; behavioral labels need a fresh study.

## 13. Draft product copy from review quotes · 77.8/100

A merchandiser drafts an evidence-backed product-description edit. 5 variants · 23 human demos · 23 human videos · 23 paired video/log files · Unknown synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [464](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Update the product description of Antonia Racer Tank to highlight the real user positive reviews by quoting the comments

- **Prototype and evidence.** Read a review table and preview a product copy change without publishing. Learn review selection, quote collection and product editing path.
- **Timing and handoff.** Relevant product review evidence is visible and the operator opens the listing editor. Confirm exact quote and SKU, show a diff and preserve draft status.
- **Evaluation.** Match quote to source and target product; send no update on cancel. Source ground truth: program_html. Example 464: [{"must_include": ["This is in regular rotation at the gym", "Its colorful and looks kinda cute under my exercise tanks", "it's very stylish for yoga or something else low impact"]}]
- **Feasibility.** 21–29 h; medium. Requires source attribution and text quality beyond ordinary form correctness.

## 14. Create a sender-based mail routing rule · 77.8/100

An inbox owner repeatedly files mail from one sender into a folder. 3 variants · 3 human demos · 3 human videos · 3 paired video/log files · Unknown synchronized.
Applications include Gmail, Outlook | Outlook. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [cm9kmd2ch00102g0vrpj5h4yc](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9kmd3jw002m2g0v44szxrz8.mp4)**

> Create a rule to automatically move emails from a specific sender to a designated folder.

- **Prototype and evidence.** A seeded mailbox with a reversible rule editor and match preview. Learn mail-settings navigation, sender condition and target folder assignment.
- **Timing and handoff.** Repeated moves to the same folder and stable sender create an offer opportunity. Ask about scope and existing mail. Preview affected messages and wait for approval.
- **Evaluation.** Check exact sender, target folder, rule scope and active state. Source ground truth: No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Feasibility.** 19–26 h; medium. Public app actions show rule creation. Repetition and preferred behavior need new annotations.

## 15. Correct an order's shipping address · 77.0/100

A support rep updates shipping details on a specific order after a customer correction. 5 variants · 24 human demos · 24 human videos · 24 paired video/log files · Unknown synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [538](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Modify the address of order #299 to 456 Oak Avenue, Apartment 5B, New York, NY, 10001

- **Prototype and evidence.** A local editable address form with an approval diff. Learn order lookup, edit panel, field reconciliation and save readback.
- **Timing and handoff.** The order is identified and an authorized replacement address is present. Preview changed fields, ask about conflicts, approve before save.
- **Evaluation.** Compare target order and normalized address fields, and check cancellation. Source ground truth: program_html. Example 538: [{"must_include": ["456 Oak Avenue", "Apartment 5B", "New York", "10001"]}]
- **Feasibility.** 19–27 h; medium. Has high real-world impact. Use fictional addresses and a simulated save only.

## 16. Filter and inspect orders by status · 75.4/100

A store operator wants a status segment or a particular recent order. 11 variants · 55 human demos · 55 human videos · 55 paired video/log files · Unknown synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [198](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Get the customer name of the most recent cancelled order

- **Prototype and evidence.** A local order grid and detail pane with filters, sort and result count. Learn statuses, sort order and list-to-detail transitions.
- **Timing and handoff.** The operator opens Orders with a stated status or searches a matching segment. Clarify status and whether to show the list or open one order.
- **Evaluation.** Check filter value, exact visible IDs and ordering. Source ground truth: string_match | program_html | url_match. Example 198: {"exact_match": "Lily Potter"}
- **Feasibility.** 12–19 h; high. Low-stakes read-only workflow gives a smaller collaboration payoff.

## 17. Prepare an invite from scheduling context · 75.4/100

A coordinator creates a calendar event or attaches a meeting link. 4 variants · 5 human demos · 5 human videos · 5 paired video/log files · Unknown synchronized.
Applications include Calendar | Outlook | Zoom | Zoom, Google Calendar. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [cm99e73zv009m1l0wpuuypj2o](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm99f70jx001que0uudp9w7zi.mp4)**

> Open the Calendar app and create an event for next Monday 10 AM.

- **Prototype and evidence.** A single test calendar with seeded timezones and a local meeting-link fixture. Learn event editor, date and attendee controls, and the optional link branch.
- **Timing and handoff.** The operator starts an event while the purpose, date or participant context is available. Clarify ambiguous time, timezone or attendee before drafting and approval.
- **Evaluation.** Compare date, timezone, attendees, event title and link, and prevent external invites. Source ground truth: No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Feasibility.** 21–29 h; medium. Source applications differ and real credentials are unnecessary for a scoped demo.

## 18. Create a project milestone · 75.2/100

A project lead captures an agreed milestone with start and end dates. 5 variants · 20 human demos · 20 human videos · 20 paired video/log files · Unknown synchronized.
Applications include gitlab. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [590](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Create a milestone for the upcoming event of product launch starting on 1/16/2023 and ending on 1/30/2023

- **Prototype and evidence.** A project milestone form with a preview and local receipt. Learn project selection, date fields and final milestone verification.
- **Timing and handoff.** The operator opens a milestone form after naming a delivery window. Confirm dates and target project before committing.
- **Evaluation.** Correct title, project, date interval, and no duplicate. Source ground truth: program_html | url_match. Example 590: [{"must_include": ["product launch"]}, {"must_include": ["Jan 16, 2030"]}, {"must_include": ["Jan 30, 2030"]}]
- **Feasibility.** 16–22 h; medium. Few meaningful exceptions beyond dates and project identity.

## 19. Summarize sales with a pivot table · 74.6/100

An analyst summarizes sales by region or category in a spreadsheet. 4 variants · 4 human demos · 4 human videos · 4 paired video/log files · Unknown synchronized.
Applications include Google Sheets | Microsoft Excel | Microsoft Excel, Google Sheets. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [cm9qi2sx6001rx60w9adtwikn](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9qi2tb8004tx60wj37r9ozk.mp4)**

> Create a PivotTable in Excel to summarize data by category.

- **Prototype and evidence.** A local sheet with one reusable pivot configuration and a visible result matrix. Extract source selection, field placement and fill/refresh actions.
- **Timing and handoff.** Data has headers, the chosen range is settled and analysis intent is explicit. Ask which dimension and aggregation to use and confirm output location.
- **Evaluation.** Check source range, grouping fields, exact sums or counts and output cells. Source ground truth: No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Feasibility.** 21–29 h; medium. The source captures are not a resettable workbook benchmark, and some tasks are generic.

## 20. Apply consistent document headings · 74.0/100

An editor applies heading and title styles to a working document. 4 variants · 21 human demos · 21 human videos · 21 paired video/log files · Unknown synchronized.
Applications include WINWORD.EXE | explorer.exe | Microsoft Word | Microsoft Word, Google Docs. [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA), [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [25](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/blob/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU1/25/metadata_25.json)**

> Create a new document, add the text "Solar System" in any shade of green. Then, make it a heading and align it to the center side of the document.

- **Prototype and evidence.** A local document editor with heading types and a preview diff. Learn heading selection and the semantic style controls from keyboard and mouse runs.
- **Timing and handoff.** The user selects a heading or applies the same style to several sections. Preview the outline changes and allow each section to be excluded.
- **Evaluation.** Verify paragraph text remains intact and expected style applies to matched headings. Source ground truth: Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Example 25: Create a new document, add the text "Solar System" in any shade of green. Then, make it a heading and align it to the center side of the document.
- **Feasibility.** 18–25 h; medium. The human screenshots and demo setup vary across Office applications.

## 21. Route a purchase request for review · 72.8/100

A purchasing teammate decides between the purchase, vendor-review and budget-review queues. 4 variants · 0 human demos · 0 human videos · 0 paired video/log files · 0 synchronized.
Applications include Marble practice desk. [Marble examples](https://github.com/marble-company/make-it-hackathon)

**Original example [P-101](https://github.com/marble-company/make-it-hackathon/blob/1958e83d4859937b826114b2de3d502962643e03/data/purchase-routing/rollouts/P-101.json)**

> Check budget → Inspect vendors → Operator confirms route → Purchasing → Read receipt

- **Prototype and evidence.** Reuse the supplied browser practice desk and add an in-review recommendation. Learn from four synthetic operator explanations, then collect human demonstrations.
- **Timing and handoff.** The person inspects the budget and vendor fields and pauses before the routing decision. Ask when constraints conflict and require queue confirmation.
- **Evaluation.** Check exact expected receipt, route reason and approval gate. Source ground truth: Explicit expected receipt. Example P-101: P-101 → Purchasing
- **Feasibility.** 15–22 h; high. Synthetic traces only. The optional desktop starter has a large image.

## 22. Summarize recent order totals · 72.6/100

An operations analyst looks up order counts or payment totals over a selected slice. 10 variants · 49 human demos · 49 human videos · 49 paired video/log files · Unknown synchronized.
Applications include shopping_admin. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [107](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Presents the monthly count of successful orders from May to December 2022 in MM:COUNT format

- **Prototype and evidence.** A local order dataset and visible filter or report; one aggregate mode first. Learn status, date and result-table patterns before calculating.
- **Timing and handoff.** A result table is loaded and the user has expressed a count or sum goal. Clarify count versus value, status or date and show the selected denominator.
- **Evaluation.** Check member IDs, output units and exact result on boundary cases. Source ground truth: string_match. Example 107: {"fuzzy_match": ["May: 8 orders", "June: 13 orders", "July: 9 orders", "August: 8 orders", "Sepetember: 10 orders", "October: 4 orders", "November: 5 orders", "December: 10 orders"]}
- **Feasibility.** 14–21 h; high. The two aggregate queries use related but distinct report surfaces.

## 23. Prepare a label-scoped issue triage view · 71.8/100

An engineer opens a project issue queue for a specific label or open-issue scope. 10 variants · 45 human demos · 45 human videos · 45 paired video/log files · Unknown synchronized.
Applications include gitlab. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [102](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Display the list of issues in the a11yproject/a11yproject.com repository that have labels related to help needed

- **Prototype and evidence.** A local issue list with seeded labels and a visible triage view. Learn project navigation, label selector and retrieval of issue rows.
- **Timing and handoff.** The user enters an issue queue and selects a project and triage purpose. Clarify the intended label or open scope before applying filters.
- **Evaluation.** Verify repo, label or open status and expected issue IDs. Source ground truth: url_match. Example 102: {"reference_url": "__GITLAB__/byteblaze/a11y-syntax-highlighting/-/issues/?label_name%5B%5D=help%20wanted"}
- **Feasibility.** 13–20 h; high. Some variants ask for listing behavior. Most control decisions are low stakes.

## 24. Triage an overdue invoice reply · 71.2/100

An accounts-receivable operator reads a reply and prepares a reminder or follow-up date. 2 variants · 0 human demos · 0 human videos · 0 paired video/log files · 0 synchronized.
Applications include Marble practice desk. [Marble examples](https://github.com/marble-company/make-it-hackathon)

**Original example [demo-01](https://github.com/marble-company/make-it-hackathon/blob/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up/rollouts/demo-01.json)**

> INV-118 · Alder Studio → Read latest reply → Prepare reminder → Reminder draft → Save draft

- **Prototype and evidence.** The supplied offline browser desk, with an in-page nudge and two branches. Use the two synthetic branches to shape extraction, then record additional fictional human examples.
- **Timing and handoff.** The operator opens the latest reply and pauses at the next-action decision. Clarify promised dates or competing choices and wait for review.
- **Evaluation.** Correct invoice, branch, resolved date and visible saved status. Source ground truth: Observed branch and fixture receipt. Example demo-01: Reminder draft saved
- **Feasibility.** 13–20 h; high. Organizer supplies two synthetic examples. Human trace coverage must be collected.

## 25. Summarize project contributions · 70.6/100

An engineering lead retrieves commit counts or top project contributors. 14 variants · 65 human demos · 65 human videos · 65 paired video/log files · Unknown synchronized.
Applications include gitlab. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [132](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> How many commits did kilian make to a11yproject on 3/5/2023?

- **Prototype and evidence.** A local repository activity view supporting one date range and rank table. Learn history filters, branch or project selection and result verification.
- **Timing and handoff.** The developer reaches the project activity view with a period and question in context. Clarify the branch, time window and meaning of contributor.
- **Evaluation.** Check exact commit membership, date and rank with a fixture history. Source ground truth: string_match. Example 132: {"must_include": ["1"]}
- **Feasibility.** 16–24 h; medium. GitLab and mocked data must reproduce the relevant date and commit semantics.

## 26. Look up an invoice amount · 70.4/100

An administrator opens a known invoice to retrieve a total or related document. 3 variants · 11 human demos · 11 human videos · 11 paired video/log files · Unknown synchronized.
Applications include Amazon | shopping_admin. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai), [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [94](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Telll me the grand total of invoice 000000001.

- **Prototype and evidence.** A local order/invoice explorer and a read-only amount lookup. Extract invoice matching and the appropriate total or download action.
- **Timing and handoff.** The requested invoice identifier is visible while the invoice list is in use. Ask when multiple invoices match and let the user choose the exact artifact.
- **Evaluation.** Verify invoice identity, currency, total and expected file handle. Source ground truth: No independent final-state oracle documented for the release | string_match. Example 94: {"must_include": ["36.39"]}
- **Feasibility.** 14–22 h; high. PSAI's consumer download example supports a neighboring input or output, not the exact admin task.

## 27. Compare retail listings by constraints · 69.8/100

A researcher or buyer compares listings under price, sort or category constraints. 10 variants · 51 human demos · 51 human videos · 51 paired video/log files · Unknown synchronized.
Applications include shopping. [WONDERBREAD](https://zenodo.org/records/14094162)

**Original example [324](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)**

> Show me the "chairs" listings by ascending price.

- **Prototype and evidence.** A seeded local product grid and a read-only comparative summary. Learn source navigation and sort/filter actions across catalog pages.
- **Timing and handoff.** User applies a repeatable product filter and pauses with a known research objective. Ask which sort or variant matters. Show matching evidence and avoid purchasing.
- **Evaluation.** Check filter, order and all relevant displayed results against seed data. Source ground truth: url_match. Example 324: {"reference_url": "__SHOPPING__/catalogsearch/result/index/?product_list_order=price&q=chairs&product_list_dir=asc"}
- **Feasibility.** 15–23 h; medium. Common navigation has a smaller novelty and handoff story.

## 28. Screen papers and capture source metadata · 68.4/100

A researcher repeatedly searches papers and captures titles, dates or abstracts. 4 variants · 5 human demos · 5 human videos · 5 paired video/log files · Unknown synchronized.
Applications include ArXiv. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [cmbcvar2m003oyl0xqt1gpnx7](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cmbcvas3500pmyl0x4o9b4cjb.mp4)**

> Locate the most recent research paper about 'Algebraic Topology' under Mathematics published on ArXiv. Provide the title of the paper, the name of the authors, and the abstract. (https://arxiv.org/)

- **Prototype and evidence.** A pinned local paper index plus a results scratchpad. Learn query entry, category/date narrowing and opening source abstracts.
- **Timing and handoff.** The operator opens a results list with stable query and topical restrictions. Ask whether to prioritize date or topic and show evidence links.
- **Evaluation.** Check title, category/date and source ID against pinned fixtures. Source ground truth: No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Feasibility.** 15–23 h; medium. Live latest-result tasks drift. Keep dates and the search snapshot fixed.

## 29. Set up an expense worksheet · 67.8/100

A team member formats an expense worksheet with template fields. 1 variants · 1 human demos · 1 human videos · 1 paired video/log files · Unknown synchronized.
Applications include Microsoft Excel, Google Sheets. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)

**Original example [cm9qi2sx80037x60wge6uykfs](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/blob/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9qi2tba0073x60w16zrpf3n.mp4)**

> Track expenses using a formatted expense report template.

- **Prototype and evidence.** A local worksheet and two small seed templates with total checks. Use the trace to learn template selection and entry stages. Add two fictional examples.
- **Timing and handoff.** The user opens a blank expense sheet with known reporting context. Confirm currency, date range and template before populating cells.
- **Evaluation.** Check fields, formulas, totals and preserved existing values. Source ground truth: No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Feasibility.** 17–24 h; medium. Only one selected source variant supplies coverage.

## 30. Classify seller email intent and draft an action · 65.0/100

A marketplace support operator reads a seller request and chooses the action. 191 variants · 0 human demos · 0 human videos · 0 paired video/log files · 0 synchronized.
Applications include the documented case tools. [SOP-Bench](https://huggingface.co/datasets/amazon/sop-bench)

**Original example [conflict-row-0001](https://huggingface.co/datasets/amazon/sop-bench/blob/92633eae202fbf66cceb374c6ad55da41ca693b6/data/email_intent/test_set_with_outputs.csv)**

> Classify seller email intent and select a response action

- **Prototype and evidence.** A seeded local inbox with draft labels or responses and adjudication. Use expert SOP stages and collect human traces for the GUI sequence.
- **Timing and handoff.** A seller thread is open and the relevant listing data has loaded. Clarify missing listing information, then preview the proposed action.
- **Evaluation.** Check intent and response action against the case outputs; confirm no outbound send. Source ground truth: Published expected output columns. Example conflict-row-0001: {"email_intent": "pricing_concern", "final_decision": "approved_price_adjustment"}
- **Feasibility.** 19–27 h; medium. Source has structured cases with no human GUI recordings; one upstream branch is conflicted.
