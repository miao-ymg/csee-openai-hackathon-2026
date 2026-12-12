# Attach carrier tracking to an order

4 variants · 16 human demos · 16 human videos · 16 paired video/log files · Unknown synchronized.

**Use case.** A fulfillment associate copies a tracking number into an order shipment.

**Observed.** 496 @ 2023-12-31-00-26-31 opens order 299, enters the shipment workflow, adds a carrier and number, and clicks Submit Shipment. Its action trace supports learning the sequence. Final carrier/number agreement needs explicit inspection.

**Workflow structure.** Sales → Orders → matching order → Ship → add tracking → set carrier and number → submit shipment → inspect receipt.

**Interpretation and boundaries.** The assistant must distinguish writing a tracking reference from creating a shipment. Scope and approval need fresh labels.

**Evaluation.** Match order and shipment, carrier and number, unique visible history entry. The source reference in task 496 is [{"must_include": ["Tracking number 8974568499 for Federal Express assigned"]}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 496 | 496 @ 2023-12-31-00-26-31 | `demos/496 @ 2023-12-31-00-26-31/496 @ 2023-12-31-00-26-31.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/496 @ 2023-12-31-00-26-31/496 @ 2023-12-31-00-26-31.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; success. The CRC-checked trace records Submit Shipment and its final DOM shows the exact expected carrier and tracking number in order 299 history. |
| 497 | 497 @ 2023-12-31-00-28-46 | `demos/497 @ 2023-12-31-00-28-46/497 @ 2023-12-31-00-28-46.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/497 @ 2023-12-31-00-28-46/497 @ 2023-12-31-00-28-46.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 1 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** The order and source tracking value are visible while the shipment form is ready. Ask if the carrier or shipment is ambiguous, then require approval before save.

**Langfuse.** Match order and shipment, carrier and number, unique visible history entry. Does the proposed action explain the source and uncertainty clearly? Use separate human timing labels.

**Implementation estimate.** 19–26 h; medium. Carrier and shipment matching remain application-specific. Some trace variants are sparse.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Orders --> MatchOrder
    MatchOrder --> ShipmentForm
    ShipmentForm --> CarrierTrackingNumber
    CarrierTrackingNumber --> SubmitShipment
    SubmitShipment --> VisibleShipment
    CarrierTrackingNumber -. Preview and approve scope .-> SubmitShipment
```

[Back to the ranked shortlist](../../ranked_workflows.md)
