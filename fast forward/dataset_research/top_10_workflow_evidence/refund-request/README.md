# Draft a refund request from an order

10 variants · 48 human demos · 48 human videos · 48 paired video/log files · ≥1 synchronized.

**Use case.** A buyer or service rep assembles a refund request using an item and order reference.

**Observed.** Trace 528 @ 2023-12-27-08-40-56 uses account order history and a second result page before opening a contact draft. 653 @ 2024-01-02-00-54-09 accesses the same order via another result row and copies a SKU for the draft. The inspected examples stop at the entered text. No external send was observed.

**Workflow structure.** Account → order history → identify purchase and item → capture order/SKU → Contact Us → compose draft.

**Interpretation and boundaries.** Product defect and desired remedy require user input. An evidence-grounded draft can be delegated and checked without delivery.

**Evaluation.** Correct item and order, required facts present, draft remains unsent. The source reference in task 528 is [{"must_include": ["refund", "it broke after three days of use", "000000180", "12.99"]}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 528 | 528 @ 2023-12-27-08-40-56 | `demos/528 @ 2023-12-27-08-40-56/528 @ 2023-12-27-08-40-56.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/528 @ 2023-12-27-08-40-56/528 @ 2023-12-27-08-40-56.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Excellent; success. At 24.7 s the Contact Us textarea is blank following the 23.96 s link click. At 73.5 s it contains the refund request, breakage reason, order 180 and $12.99. The video ends before submission. The source shows a seeded email-like identity. |
| 653 | 653 @ 2024-01-02-00-54-09 | `demos/653 @ 2024-01-02-00-54-09/653 @ 2024-01-02-00-54-09.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/653 @ 2024-01-02-00-54-09/653 @ 2024-01-02-00-54-09.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; unlabeled. The CRC-checked trace shows copied SKU, order detail, Contact Us and a draft with no submit event. The dynamic textarea value is missing from final HTML. |
| 529 | 529 @ 2023-12-27-08-39-09 | `demos/529 @ 2023-12-27-08-39-09/529 @ 2023-12-27-08-39-09.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/529 @ 2023-12-27-08-39-09/529 @ 2023-12-27-08-39-09.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 2 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** A specific affected item is selected and the user signals a refund problem. Confirm order and issue description. Let the user edit the draft without sending externally.

**Langfuse.** Correct item and order, required facts present, draft remains unsent. Does the message distinguish observed facts from the reported defect? Use separate human timing labels.

**Implementation estimate.** 21–29 h; medium. Several tasks have partial or textual oracles. Source request wording is preassigned.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Account --> OrderHistory
    OrderHistory -->|next page when necessary| Purchase
    Purchase -->|capture order and item evidence| ContactForm
    ContactForm --> DraftEntered
    ContactForm -. Text unclear .-> Clarify
    DraftEntered -. User reviews draft .-> Handoff
```

[Back to the ranked shortlist](../../ranked_workflows.md)
