# Read a bestsellers report

7 variants · 35 human demos · 35 human videos · 35 paired video/log files · ≥2 synchronized.

**Use case.** A retail analyst finds top products, brands or categories for a specified period.

**Observed.** Tasks 0 and 1 visit the same Magento Bestsellers report from the dashboard. Task 0 seeks a product in a calendar year, while task 1 seeks a brand in a quarter; the latter needs a brand aggregation across product rows.

**Workflow structure.** Reports → Bestsellers → choose dates/period → show report → read or aggregate visible quantity rows.

**Interpretation and boundaries.** Same route can conceal the report dimension. Clarify brand versus product and verify the lower-level mapping.

**Evaluation.** Verify date and grouping, derive correct rank and handle a tie consistently. The source reference in task 0 is {"exact_match": "Quest Lumaflex™ Band"}.

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 0 | 0 @ 2024-01-05-01-55-35 | `demos/0 @ 2024-01-05-01-55-35/0 @ 2024-01-05-01-55-35.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/0 @ 2024-01-05-01-55-35/0 @ 2024-01-05-01-55-35.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Excellent; success. At 8.0 s the Bestsellers form is open following the recorded Reports menu selection. At 23.6 s the 2022 annual report shows the benchmark product first with order quantity 5. |
| 1 | 1 @ 2024-01-08-15-20-51 | `demos/1 @ 2024-01-08-15-20-51/1 @ 2024-01-08-15-20-51.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/1 @ 2024-01-08-15-20-51/1 @ 2024-01-08-15-20-51.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; incomplete. At 5.0 s the same Bestsellers form is open. At 29.0 s the clip shows the Q1 product-level results. The video and trace show neither brand-level aggregation nor a final answer. |
| 2 | 2 @ 2023-12-25-15-27-33 | `demos/2 @ 2023-12-25-15-27-33/2 @ 2023-12-25-15-27-33.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/2 @ 2023-12-25-15-27-33/2 @ 2023-12-25-15-27-33.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 2 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** The report has opened and the date and report dimension are known or worth clarifying. Ask product versus brand when ambiguous and preview the applied filter.

**Langfuse.** Verify date and grouping, derive correct rank and handle a tie consistently. Does the answer cite appropriate rows and explain aggregation accurately? Use separate human timing labels.

**Implementation estimate.** 17–24 h; medium. A product view can support several goals. Brand and category mapping require explicit fixtures.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Reports --> Bestsellers
    Bestsellers --> Period
    Period --> ReportRows
    ReportRows -->|product goal| ReadTopProduct
    ReportRows -->|brand goal| AggregateBrand
    Bestsellers -. Goal ambiguous .-> Clarify
```

[Back to the ranked shortlist](../../ranked_workflows.md)
