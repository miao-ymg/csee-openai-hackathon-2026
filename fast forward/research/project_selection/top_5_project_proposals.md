# Five project proposals

The estimates below assume a small team and one local browser surface. Each estimate includes minimum evaluation and rehearsal. The [ranking](ranked_workflows.csv) uses the internal weighted rubric. Counts refer to trace-provenance classes explained in the [inventory](../dataset_analysis/dataset_inventory.md).

## 1. Pending-order follow-up · 94/100

- **Concept and operator.** Support reps repeatedly locate a pending order, confirm fulfillment facts, and enter a customer update in the order history. An offer after the order and purpose are clear can save typing and navigation while preserving control of what the customer would receive.
- **Evidence and environment.** Eight human records across IDs 494 and 495 in WONDERBREAD. Use a single local store practice desk with status, fulfillment note, Notes area and history. Original notes were supplied by the task, with exact-text and expected-order checks. Two actual variants identify different orders, and the procedures show keyword search and structured filters. [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) · [WebArena oracle](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)
- **Behavior and handoff.** The human opens a pending order marked for contact. A settled detail state and a retrieved recipe predict the notes step. A small offer appears after input activity settles. Accept to preview, edit or cancel. Ask for the missing fulfillment detail in an ambiguous case. Revalidate exact scope at approval, use visible click and type actions, and verify history. An explicit session preference can limit future offers to drafts.
- **Evaluation and improvement.** Trace context, recipe, candidate action, delivery decision, human response, authorization, actions and receipt. Measure false interruption, recall, receipt correctness, duplicates and unauthorized writes. Have two teammates label offer timing and judge draft grounding. Baseline offers on coarse status, revision adds context supported by development failures. Use the planned 12 dev and 24 held-out scenarios plus the small browser suite. [Evaluation strategy](../evaluation/evaluation_strategy.md)
- **Delivery.** 21–27 elapsed hours on the critical path, with overlapping streams where staffing allows. MVP covers one simulated update, one ambiguity and negative controls. Stretch to a second operation or durable preferences. Biggest risks are guessing intent from status and a brittle post-approval path. Pitch a support rep's flow with quiet browse, approved update and verified receipt, then show the failure trace and improvement. This has a natural owner and a clear point where a wrong interruption or update matters.

## 2. Relative-date sales-order reports · 87/100

- **Concept and operator.** Merchandising or finance associates open an Orders Report to run month-end and period comparisons. Filling the dates and showing the result saves repeated filtering and calendar arithmetic.
- **Evidence and environment.** IDs 704, 705 and 707 have five human captures each. IDs 706 and 708 document refund and tax neighbors. Use a local report page with a frozen reference date, realistic date inputs, seed rows and a visible result. WebArena checks route and date fields. Test whether compact fields preserve date formatting and normalize date strings in the independent oracle. [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) · [WebArena oracle](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)
- **Behavior and handoff.** A user opens the report and pauses before date entry. Retrieve the period-entry recipe using report type and recent steps. If a valid period is already expressed in the workspace or explicitly stored as a session default, offer to fill it. For ambiguous periods, ask one question. The user can correct the preview, dismiss it or cancel before execution. Use browser actions to select the dates, click Show Report and read the header and results.
- **Evaluation and improvement.** Trace report surface, calendar reference, period resolution, activity, intervention decision, approval and final state. Check date and route correctness, empty-result behavior, interruptions and completion time. Review timing and question friction independently. Compare an early page-entry baseline to a context-aware version after dev traces. Use held-out leap years, month changes, custom ranges, busy users and wrong-report visits with frozen dates.
- **Delivery.** 15–22 hours. MVP is one report and two date modes. Stretch to tax/refund and scheduled defaults. Locale-sensitive date inputs and inclusive ranges are the main risks. Open the empty report, show an approved correct period and score both date logic and interruption quality. This is the strongest alternate across both prizes when reliability or remaining time matters most.

## 3. Overdue invoice follow-up · 82/100

- **Concept and operator.** Accounts-receivable teammates repeatedly inspect overdue invoices and recent replies. A reminder draft or an explicit follow-up date can be offered from the existing desk.
- **Evidence and environment.** Marble provides two synthetic rollouts and videos. Demo-01 follows a vague payment reply and saves a reminder draft. Demo-02 follows a reply promising Friday and saves a follow-up. The supplied offline browser desk and starter are the lowest setup risk. The cases show two decisions and zero independently verified human recordings. [Marble source](https://github.com/marble-company/make-it-hackathon/tree/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up)
- **Behavior and handoff.** The person reads the reply, then the agent proposes either a draft or follow-up date based on source text and retrieved branch examples. A vague date or deferral preference leads to a question. After approval, use browser actions to fill and save the correct local form, then verify the visible status. Allow edit, dismissal and cancellation in the desk. A user can explicitly choose to always review proposed dates.
- **Evaluation and improvement.** Trace reply category, example ID, date evidence, branch, silent/offer decision, operator response and outcome. Check branch, resolved date, correct invoice and approval state. Use fresh paid, vague, contradictory and explicit-date cases. Judge whether the proposed wording and timing are helpful. Compare a keyword branch baseline to a date-evidence policy motivated by traces. Use separately recorded fictional human walkthroughs before claiming human demonstration transfer.
- **Delivery.** 13–19 hours if the supplied desk is suitable under the organizer's reuse terms. MVP is two branches and a receipt. Stretch to installment promises and learned review preferences. Risk is looking like the organizer's starter with extra tracing. Show an intentional quiet state and a difficult case that the simple baseline gets wrong. The commercial case is routine AR work with visible, verifiable handoffs.

## 4. Summarize product reviews · 78/100

- **Concept and operator.** A merchandising teammate repeatedly opens a SKU's reviews to decide what customers like or dislike. Offer a short evidence-linked summary after approved reviews for the intended SKU load.
- **Evidence and environment.** Templates 250 and 249 each have five WebArena tasks and 25 converted human recordings. Use the single-product subset first, with IDs 120–122 and 213 as examples. Seed a product search and short review table with stable IDs. WebArena supplies reference answer text. Product reviews do not provide objective labels for every reasonable aspect or for the appropriate timing of a summary. [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) · [WebArena oracle](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)
- **Behavior and handoff.** The person searches and opens reviews. Retrieve the review-reading recipe, then offer a summary once the SKU is resolved and there are reviews. Use the visible table and pagination. If the person hasn't expressed a preference for positive, negative or mixed feedback, ask or give a clearly labeled mixed preview. The person can reject, correct or cancel while the agent reads. A declared preference controls the offered summary mode.
- **Evaluation and improvement.** Trace SKU, source IDs, review count, retrieval, model claims, offer and user response. Deterministic checks score SKU, approved review scope, cited snippets and empty results. Human or calibrated judge scores entailment, representativeness and omissions. Use new SKUs, repeated excerpts, mixed sentiment and empty cases. Compare all-visible-text summarization to evidence-constrained generation after inspecting unsupported claims.
- **Delivery.** 18–25 hours. MVP is one SKU and a handful of reviews. Stretch to multi-SKU aggregation with explicit sampling. Subjective output and a less consequential human approval are the largest risks. Demo a useful summary with linked evidence and a case that stays quiet while search is in progress. This brings a familiar commercial UX and an evaluation story based on grounded claims.

## 5. Bestselling products and brands · 77/100

- **Concept and operator.** An ecommerce analyst repeatedly filters the same report to answer product or brand questions. Help complete the date range and return a supported answer using the visible table.
- **Evidence and environment.** IDs 0–6 have five converted human captures each. 0 and 1 are available locally and visit the same initial report route with distinct goals. Use a seeded report, amount or units column, and product-to-brand mapping visible on screen. Benchmark reference answers include the bestselling product for ID 0 and the bestselling brand for ID 1. [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) · [WebArena oracle](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)
- **Behavior and handoff.** Recognize the loaded report and retrieve the report-filter recipe. Ask for product/brand and range when neither is established. With confirmed goals, offer to fill filters, run the report through the browser and read the result or traverse the visible rows. Let the person review the inferred target, dismiss or cancel. Apply explicitly stated period/type preferences only where applicable.
- **Evaluation and improvement.** Trace task mode, recipe, selected filters, row coverage, offer decision, user reply and result. Score type, range and ranking against independent fixtures with ties, zero results and multiple brands. Human labels evaluate timing and clarification burden. Compare a report-route default to a goal-aware policy that clarifies when the route is ambiguous.
- **Delivery.** 18–24 hours. MVP is product and brand for one report and local mapping. Stretch to category and multi-page aggregation. Risk is reading the first row as the brand answer. Demo the same screen leading to two valid results after appropriate clarification. High value for ops reporting, with a tighter evaluation story than open-ended dashboards.

## Demo retrieval

WONDERBREAD records below have verified offsets in Hugging Face **default / train**. Extract the exact files from the original [SOP-and-trace archive](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) with [retrieve_wonderbread.py](../scripts/retrieve_wonderbread.py). For each full workflow ID in the table, the two exact members are `demos_sop_and_trace_only/<workflow ID>/<workflow ID>.json` and `demos_sop_and_trace_only/<workflow ID>/SOP - <workflow ID>.txt`. The table gives compressed member bytes, excluding the shared 3.13 MB ZIP index and negligible per-member headers. The one-row Hugging Face endpoint returned a scan-limit error in both configs for the selected examples. Offsets document the matching source records. [Archive metadata](https://zenodo.org/records/14094162/files/metadata.json) · [Hugging Face parquet](https://huggingface.co/datasets/tkukurin/wonderbread/blob/5a2847972539b3ac42af67b863cbd6e5e349942f/parquet/wonderbread.parquet)

| Project | Workflow ID | HF row | Trace + SOP bytes on wire | Role and value |
|---|---|---:|---:|---|
| 1 | 494 @ 2023-12-30-23-48-17 | 1605 | 402,761 | Learn from the local keyword-search, edit, notify and history path. |
| 1 | 494 @ 2024-01-07-01-45-44 | 1606 | 645,473 | Learn a separate walkthrough of the same outcome. |
| 1 | 494 @ 2024-01-07-17-31-39 | 1607 | 516,200 | Development check for extraction consistency on 494. |
| 1 | 495 @ 2023-12-30-23-49-26 | 1609 | 402,654 | Learn a second customer, order and message. |
| 1 | 495 @ 2024-01-06-21-17-23 | 1611 | 425,845 | Hold back to check extraction of the structured-filter variant. |
| 2 | 704 @ 2024-01-07-20-32-15 | 2490 | 147,646 | Learn the locally available last-month route and fields. |
| 2 | 704 @ 2024-01-05-19-59-26 | 2489 | 168,805 | Check another performance of the same task during development. |
| 2 | 705 @ 2023-12-28-19-23-20 | 2491 | 137,135 | Learn rolling date-range semantics. |
| 2 | 705 @ 2024-01-02-11-30-48 | 2493 | 169,404 | Development check of the rolling workflow. |
| 2 | 707 @ 2024-01-07-20-41-58 | 2505 | 174,354 | Hold back the previous-year variant for structure checking. |
| 4 | 120 @ 2023-12-28-01-20-43 | 110 | 136,299 | Local learn example with actual review evidence. |
| 4 | 121 @ 2023-12-28-01-23-23 | 115 | 135,686 | Learn a second SKU. |
| 4 | 121 @ 2024-01-30-15-37-51 | 119 | 121,973 | Development check for alternate navigation. |
| 4 | 122 @ 2023-12-31-10-12-50 | 122 | 114,282 | Hold back a new product for a structure check. |
| 4 | 213 @ 2024-02-04-17-00-46 | 527 | 466,884 | Hold back a contrasting negative-review intent. |
| 5 | 0 @ 2024-01-05-01-55-35 | 2 | 176,101 | Local learn example for a product result. |
| 5 | 1 @ 2024-01-08-15-20-51 | 8 | 154,000 | Local learn example for brand aggregation from the same route. |
| 5 | 2 @ 2023-12-25-15-27-33 | 457 | 150,984 | Development case for distinguishing category from brand. |
| 5 | 3 @ 2024-01-05-02-00-16 | 829 | 176,123 | Development case for multiple results. |
| 5 | 4 @ 2024-02-11-23-42-34 | 1182 | 187,170 | Hold back a month-filtered product case. |

For the five local records, use the existing sibling directory `wonderbread-sample` and its source manifest. Across these records, the manifest reports 11,635,437 trace JSON bytes, 110,617,201 video bytes and 3,133 SOP bytes. No additional downloads are needed for them. The 494 trace takes 6,059,748 bytes by itself. Local sample IDs and file names are documented in the [dataset access report](../dataset_analysis/dataset_access_report.md).

For project 3, the organizer source has no standard split. Download the two named rollout JSONs and recordings only if the fallback is selected. Use both for learning, then record separate fictional human cases for development and evaluation.

| ID | Trace and bytes | Recording and bytes | Value |
|---|---|---|---|
| demo-01 | [JSON](https://raw.githubusercontent.com/marble-company/make-it-hackathon/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up/rollouts/demo-01.json) · 1,068 | [MP4](https://raw.githubusercontent.com/marble-company/make-it-hackathon/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up/recordings/demo-01.mp4) · 104,154 | Vague reply and reminder draft. |
| demo-02 | [JSON](https://raw.githubusercontent.com/marble-company/make-it-hackathon/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up/rollouts/demo-02.json) · 934 | [MP4](https://raw.githubusercontent.com/marble-company/make-it-hackathon/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up/recordings/demo-02.mp4) · 66,845 | Specific promise and scheduled follow-up. |

The held-back external data checks recipe extraction. Use fresh prototype fixture families for the product comparison so the held-out results measure timing and user control on distinct cases.
