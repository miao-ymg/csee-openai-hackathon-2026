# Evaluation opportunities

Use source task checks for assigned intent and outcome where available. To evaluate proactive behavior, create fresh cases with visible context prefixes, acceptable interruption windows and user responses. A recorded human click is a reference action given an assigned goal. It does not disclose whether the operator would have welcomed help.

Across each candidate, propose 12 development and 24 held-out scenarios. Split by task family and fixture identity. Use a subset of six to eight browser runs for state verification and approval boundaries. Version the data before comparing current-state and context-aware baselines. Log both offered and suppressed decisions. Use reviewers for contested intent, user effort and natural-language quality. Score mechanical correctness separately.

## 1. Pending-order follow-up

- **Existing reference.** program_html. Task 494 records [{"exact_match": "Yo, your order will be shipped soon!"}]
- **Deterministic.** Correct order, exact note, notification state, no duplicate, valid approval. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Are all claims in the draft grounded in the visible order and authorized text? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The rep opens Notes for a verified pending order and pauses after establishing contact intent. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: The source provides the message and does not label the right moment to intervene. Compare a targeted correction on unchanged holdout cases.

## 2. Transfer web tabular data into a sheet

- **Existing reference.** Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Task 40 records Visit wikipedia.com and search for the most popular book. Paste in the first two books under the "Between 50 million and 100 million copies" into the Excel Task ID 60.xlsx in Documents > Task 60 folder.
- **Deterministic.** Check exact rows, header order, destination cells, and no truncation. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the source and any normalization explained accurately? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. A stable table is visible and the analyst opens or focuses a matching destination. Study self-reports are outcome context; assistance feedback needs collection.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Different applications and source inputs require a scoped fixture and careful cross-app handoff. Compare a targeted correction on unchanged holdout cases.

## 3. Place a spreadsheet chart in a presentation

- **Existing reference.** Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Task 43 records Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents > Task 63 Folder.
- **Deterministic.** Check source chart fingerprint, destination slide and inserted object. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the chart placed legibly with the expected content? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. A chart is selected and the operator opens a compatible destination slide. Study self-reports are outcome context; assistance feedback needs collection.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: The commercial suites are version-specific. The two sources demonstrate different transfer paths. Compare a targeted correction on unchanged holdout cases.

## 4. Draft a refund request from an order

- **Existing reference.** program_html | url_match. Task 528 records [{"must_include": ["refund", "it broke after three days of use", "000000180", "12.99"]}]
- **Deterministic.** Correct item and order, required facts present, draft remains unsent. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the message distinguish observed facts from the reported defect? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. A specific affected item is selected and the user signals a refund problem. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Several tasks have partial or textual oracles. Source request wording is preassigned. Compare a targeted correction on unchanged holdout cases.

## 5. Update on-hand stock from a receipt

- **Existing reference.** program_html. Task 768 records [{"exact_match": "5"}, {"exact_match": "1"}]
- **Deterministic.** Correct record, previous plus received amount, one mutation, correct receipt. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the stock delta and its evidence clear enough for approval? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The receipt item and quantity are visible and the clerk opens its inventory record. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Repeated execution can double an increment. Product variant identity needs a stable fixture. Compare a targeted correction on unchanged holdout cases.

## 6. Draft and assign a GitLab issue

- **Existing reference.** program_html | url_match. Task 658 records [{"exact_match": "401 bad gateway"}, {"must_include": ["Dec 31, 2030"]}, {"must_include": ["Roshan Jossey"]}]
- **Deterministic.** Inspect the new issue's project, title, exact assignee, date and duplicate count. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the proposed summary actionable and faithful to the observed issue context? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The issue composer is open with a stable project and incomplete known fields. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: The original GitLab instance was not recreated. Repository opening alone is weak context. Compare a targeted correction on unchanged holdout cases.

## 7. Run a date-range operations report

- **Existing reference.** program_html | url_match. Task 704 records [{"exact_match": "2/1/23"}, {"exact_match": "2/28/23"}]
- **Deterministic.** Check report route, normalized boundaries, range policy and visible result. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the clarification ask only for a material missing input? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. An empty report form has a known purpose and a user-supplied or saved period. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Some paths visit different reports. Relative dates require fixed calendar semantics. Compare a targeted correction on unchanged holdout cases.

## 8. Read a bestsellers report

- **Existing reference.** string_match. Task 0 records {"exact_match": "Quest Lumaflex™ Band"}
- **Deterministic.** Verify date and grouping, derive correct rank and handle a tie consistently. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the answer cite appropriate rows and explain aggregation accurately? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The report has opened and the date and report dimension are known or worth clarifying. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: A product view can support several goals. Brand and category mapping require explicit fixtures. Compare a targeted correction on unchanged holdout cases.

## 9. Turn a selected cell range into a chart

- **Existing reference.** Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Task 30 records Open Task ID 43.xlsx in Documents > Task 43 folder, create a bar chart where the x-axis is "Book Title" and the y-axis is the "Days to Finish". The title of the chart is "Summer Reading
- **Deterministic.** Compare range, series, chart type, labels and output location. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the selected visual communicate the intended comparison? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The user selects a structured data range and signals analysis intent. Study self-reports are outcome context; assistance feedback needs collection.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Live Office use depends on installed versions and fixtures; mock fidelity can dominate setup. Compare a targeted correction on unchanged holdout cases.

## 10. Attach carrier tracking to an order

- **Existing reference.** program_html. Task 496 records [{"must_include": ["Tracking number 8974568499 for Federal Express assigned"]}]
- **Deterministic.** Match order and shipment, carrier and number, unique visible history entry. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the proposed action explain the source and uncertainty clearly? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The order and source tracking value are visible while the shipment form is ready. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Carrier and shipment matching remain application-specific. Some trace variants are sparse. Compare a targeted correction on unchanged holdout cases.

## 11. Summarize customer review evidence

- **Existing reference.** string_match. Task 120 records {"fuzzy_match": ["It is comfortable"]}
- **Deterministic.** Check SKU, approved-review scope, selected IDs and cited excerpts. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Are the claims supported and representative of the reviewed evidence? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The SKU and reviews are settled, and the user has shown an analysis goal or preference. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Reference answers are partial and product-wide themes can depend on review sampling. Compare a targeted correction on unchanged holdout cases.

## 12. Draft a merge-request follow-up

- **Existing reference.** program_html. Task 415 records [{"exact_match": "@davepgreene"}]
- **Deterministic.** Correct thread and reply branch. Verify no external publish on cancel. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the proposed reply warranted by the author response and appropriate in tone? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The reviewer opens an assigned thread and pauses after reaching its last relevant comment. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Some traces are free-text posts with supplied wording; behavioral labels need a fresh study. Compare a targeted correction on unchanged holdout cases.

## 13. Draft product copy from review quotes

- **Existing reference.** program_html. Task 464 records [{"must_include": ["This is in regular rotation at the gym", "Its colorful and looks kinda cute under my exercise tanks", "it's very stylish for yoga or something else low impact"]}]
- **Deterministic.** Match quote to source and target product; send no update on cancel. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Are the claims faithful and do quotes represent the supporting reviews? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. Relevant product review evidence is visible and the operator opens the listing editor. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Requires source attribution and text quality beyond ordinary form correctness. Compare a targeted correction on unchanged holdout cases.

## 14. Create a sender-based mail routing rule

- **Existing reference.** No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Deterministic.** Check exact sender, target folder, rule scope and active state. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Is the expected future effect and exception scope clear? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. Repeated moves to the same folder and stable sender create an offer opportunity. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Public app actions show rule creation. Repetition and preferred behavior need new annotations. Compare a targeted correction on unchanged holdout cases.

## 15. Correct an order's shipping address

- **Existing reference.** program_html. Task 538 records [{"must_include": ["456 Oak Avenue", "Apartment 5B", "New York", "10001"]}]
- **Deterministic.** Compare target order and normalized address fields, and check cancellation. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the proposed diff accurately reflect the stated correction? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The order is identified and an authorized replacement address is present. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Has high real-world impact. Use fictional addresses and a simulated save only. Compare a targeted correction on unchanged holdout cases.

## 16. Filter and inspect orders by status

- **Existing reference.** string_match | program_html | url_match. Task 198 records {"exact_match": "Lily Potter"}
- **Deterministic.** Check filter value, exact visible IDs and ordering. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the assistant ask a useful question when several interpretations fit? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The operator opens Orders with a stated status or searches a matching segment. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Low-stakes read-only workflow gives a smaller collaboration payoff. Compare a targeted correction on unchanged holdout cases.

## 17. Prepare an invite from scheduling context

- **Existing reference.** No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Deterministic.** Compare date, timezone, attendees, event title and link, and prevent external invites. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the clarification avoid asking already available information? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The operator starts an event while the purpose, date or participant context is available. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Source applications differ and real credentials are unnecessary for a scoped demo. Compare a targeted correction on unchanged holdout cases.

## 18. Create a project milestone

- **Existing reference.** program_html | url_match. Task 590 records [{"must_include": ["product launch"]}, {"must_include": ["Jan 16, 2030"]}, {"must_include": ["Jan 30, 2030"]}]
- **Deterministic.** Correct title, project, date interval, and no duplicate. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the assistant identify conflicts with existing milestone names or dates? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The operator opens a milestone form after naming a delivery window. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: Few meaningful exceptions beyond dates and project identity. Compare a targeted correction on unchanged holdout cases.

## 19. Summarize sales with a pivot table

- **Existing reference.** No independent final-state oracle documented for the release. A new fixture outcome is required.
- **Deterministic.** Check source range, grouping fields, exact sums or counts and output cells. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the pivot match the user's requested analytical question? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. Data has headers, the chosen range is settled and analysis intent is explicit. Assigned tasks or cases provide outcome evidence; collect actual acceptance, dismissal and corrections in observed trials.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: The source captures are not a resettable workbook benchmark, and some tasks are generic. Compare a targeted correction on unchanged holdout cases.

## 20. Apply consistent document headings

- **Existing reference.** Human self-report and agent manual verification; no resettable oracle verified | No independent final-state oracle documented for the release. Task 25 records Create a new document, add the text "Solar System" in any shade of green. Then, make it a heading and align it to the center side of the document.
- **Deterministic.** Verify paragraph text remains intact and expected style applies to matched headings. Count verified completions over accepted eligible runs; report failures and unverified outcomes.
- **Judge.** Does the proposed heading hierarchy reflect the document structure? Use evidence quotes, a blind rubric and human adjudication for disagreements.
- **Human labels and feedback.** Label when to offer, wait or ask. The user selects a heading or applies the same style to several sections. Study self-reports are outcome context; assistance feedback needs collection.
- **Effort and timing.** Compare human clicks, edits and time on paired manual/assisted cases. Include clarification and review effort. Measure timely-offer recall, false interruptions, post-dismissal repeats and missed opportunities.
- **Langfuse comparison.** Trace context, source recipe, nudge decision and delivery, human response, browser state and result. Inspect the failed cases relevant to this workflow: The human screenshots and demo setup vary across Office applications. Compare a targeted correction on unchanged holdout cases.
