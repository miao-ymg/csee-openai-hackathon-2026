# Update on-hand stock from a receipt

3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.

**Use case.** A receiving clerk records an incoming quantity on the right product variant.

**Observed.** 768 @ 2023-12-31-04-23-22 searches the catalog and chooses an exact size/color SKU before editing quantity and saving. The benchmark expects quantity five and an in-stock state. After the save toast, the clip still shows Out of Stock with quantity five. A second recording, 768 @ 2024-01-04-20-15-19, explicitly uses the stock selector and the final screenshot confirms quantity five and In Stock.

**Workflow structure.** Catalog → Products → match exact SKU → inspect old quantity → edit field → save → verify quantity and availability.

**Interpretation and boundaries.** The interpretation of a receipt as increment versus replacement requires confirmation. Retry safety needs a new fixture oracle.

**Evaluation.** Correct record, previous plus received amount, one mutation, correct receipt. The source reference in task 768 is [{"exact_match": "5"}, {"exact_match": "1"}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 768 | 768 @ 2023-12-31-04-23-22 | `demos/768 @ 2023-12-31-04-23-22/768 @ 2023-12-31-04-23-22.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/768 @ 2023-12-31-04-23-22/768 @ 2023-12-31-04-23-22.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; failure. At 24.7 s quantity 5 is entered while Stock Status is Out of Stock. After the 26.38 s Save action the 30.9 s frame shows You saved the product and quantity 5, with Stock Status still Out of Stock. The expected in-stock flag is unmet. |
| 769 | 769 @ 2024-01-02-14-28-45 | `demos/769 @ 2024-01-02-14-28-45/769 @ 2024-01-02-14-28-45.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/769 @ 2024-01-02-14-28-45/769 @ 2024-01-02-14-28-45.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 1 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** The receipt item and quantity are visible and the clerk opens its inventory record. Clarify add versus replace, SKU variant and any discrepancy before approval.

**Langfuse.** Correct record, previous plus received amount, one mutation, correct receipt. Is the stock delta and its evidence clear enough for approval? Use separate human timing labels.

**Implementation estimate.** 18–25 h; medium. Repeated execution can double an increment. Product variant identity needs a stable fixture.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Catalog --> FindExactSku
    FindExactSku --> StockForm
    StockForm --> EnterQuantity
    EnterQuantity --> Save
    Save --> QuantityAndStatus
    QuantityAndStatus -. Status inconsistent .-> StopAndExplain
```

[Back to the ranked shortlist](../../ranked_workflows.md)
