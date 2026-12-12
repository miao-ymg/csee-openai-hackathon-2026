# Run a date-range operations report

10 variants · 49 human demos · 49 human videos · 49 paired video/log files · ≥1 synchronized.

**Use case.** A store analyst reruns an order, refund or tax report for a reporting period.

**Observed.** Task 704 takes the request's March 15 reference date to the Orders report for February 1–28. The selected 704 recording reaches the report and shows submitted values. Other task IDs vary the report or period.

**Workflow structure.** Sales dashboard → Reports → select report type → enter From/To → show report → read the populated result.

**Interpretation and boundaries.** Confirm calendar semantics and provide the date rationale. An empty form alone cannot tell the agent which period to use.

**Evaluation.** Check report route, normalized boundaries, range policy and visible result. The source reference in task 704 is [{"exact_match": "2/1/23"}, {"exact_match": "2/28/23"}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 704 | 704 @ 2024-01-07-20-32-15 | `demos/704 @ 2024-01-07-20-32-15/704 @ 2024-01-07-20-32-15.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/704 @ 2024-01-07-20-32-15/704 @ 2024-01-07-20-32-15.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Excellent; success. At 16 s the Orders Report form is blank after the recorded navigation. At 31 s the output shows February 1–28, 2023 and seven records. The processed trace misattributes the second typing target to From. |
| 705 | 705 @ 2023-12-28-19-23-20 | `demos/705 @ 2023-12-28-19-23-20/705 @ 2023-12-28-19-23-20.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/705 @ 2023-12-28-19-23-20/705 @ 2023-12-28-19-23-20.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 1 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** An empty report form has a known purpose and a user-supplied or saved period. Clarify the period or report type, show exact dates and accept a correction.

**Langfuse.** Check report route, normalized boundaries, range policy and visible result. Does the clarification ask only for a material missing input? Use separate human timing labels.

**Implementation estimate.** 15–22 h; high. Some paths visit different reports. Relative dates require fixed calendar semantics.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    ReportsMenu --> ReportForm
    ReportForm -->|relative period resolved| Dates
    ReportForm -->|explicit range| Dates
    Dates --> Results
    ReportForm -. Period unknown .-> Clarify
    Results -. Verify date and report kind .-> ReceiptCheck
```

[Back to the ranked shortlist](../../ranked_workflows.md)
