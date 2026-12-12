# Pending-order follow-up

2 variants · 8 human demos · 8 human videos · 8 paired video/log files · ≥1 synchronized.

**Use case.** A store support rep records a customer update on a selected pending order.

**Observed.** WONDERBREAD 494 and 495 end in a pending-order history entry with the supplied comment and a visible notification indicator. The recordings show keyword search by button and Enter, and explicit status/customer filters. The same goal does not require the same row position or input sequence.

**Workflow structure.** Dashboard → Orders → find the matching pending order → Notes → enter supplied text → select notification → submit → visible history.

**Interpretation and boundaries.** The recording supplies intent and wording. Duplicate detection, exact approval, and proactive silence are proposed product behaviors.

**Evaluation.** Correct order, exact note, notification state, no duplicate, valid approval. The source reference in task 494 is [{"exact_match": "Yo, your order will be shipped soon!"}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 494 | 494 @ 2023-12-30-23-48-17 | `demos/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Excellent; success. At 42 s order 304 has Pending status, the supplied draft, and the notification checkbox checked. At 48 s the UI displays the saved matching comment and Customer Notified history marker. External delivery was not tested. |
| 495 | 495 @ 2023-12-30-23-49-26 | `demos/495 @ 2023-12-30-23-49-26/495 @ 2023-12-30-23-49-26.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/495 @ 2023-12-30-23-49-26/495 @ 2023-12-30-23-49-26.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; success. The trace shows keyword search, order 303, then the comment and Notify Customer by Email. Final page HTML shows saved history. |
| 494 | 494 @ 2024-01-07-17-31-39 | `demos/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; success. The trace shows customer keyword search, selection of pending order 304, and a matching message plus notification history. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 4 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** The rep opens Notes for a verified pending order and pauses after establishing contact intent. Confirm recipient and exact text, accept corrections or dismissal, and approve the simulated update.

**Langfuse.** Correct order, exact note, notification state, no duplicate, valid approval. Are all claims in the draft grounded in the visible order and authorized text? Use separate human timing labels.

**Implementation estimate.** 20–27 h; medium. The source provides the message and does not label the right moment to intervene.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Desk --> Locate
    Locate -->|keyword search| Detail
    Locate -->|status and customer filters| Detail
    Detail --> Notes
    Notes --> HistoricalSubmit
    HistoricalSubmit --> History
    Notes -. Requires scoped approval in prototype .-> HistoricalSubmit
    Detail -. Missing evidence .-> Clarify
```

[Back to the ranked shortlist](../../ranked_workflows.md)
