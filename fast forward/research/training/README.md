# Pending-order workflow examples

A labeled seed dataset for teaching the agent the order-update workflow through retrieval or few-shot examples. Each JSONL row is one real browser demonstration from the WONDERBREAD release, normalized into visible states, semantic actions and a recorded outcome.

| Split | File | Human recordings | Labeled steps |
|---|---|---:|---:|
| Learning | [train.jsonl](train.jsonl) | 3 | 35 |
| Development | [development.jsonl](development.jsonl) | 1 | 10 |
| Held-back extraction check | [heldout.jsonl](heldout.jsonl) | 1 | 12 |

Train examples include keyword search submitted by button, status filtering followed by keyboard search, and a matching order in a different result position. The held-back recording uses the Customer name and Status fields together. The five recordings come from WebArena task IDs 494 and 495, so the splits separate recordings of a shared task family. Evaluate behavior on new order fixtures separately. [Evaluation strategy](../evaluation/evaluation_strategy.md)

## How to use it

1. Load only `train.jsonl` into the agent's example store. Retrieve by workflow phase and current visible state. Give the agent the semantic example and current interface evidence.
2. Resolve `<customer_name>`, `<message_text>` and `<order_id>` from the current authorized task and matching order. In the source recordings the message was supplied by the assigned task. Use the examples to learn where and when to enter known text in the workflow.
3. Treat the two notification steps as historical operator actions. In the prototype, require explicit approval scoped to the current order, exact text and simulated effect before either step. Verify the newest visible history entry for the same order, matching text and the expected notification indicator.
4. Use the development and held-back files for checking whether the same semantic steps can be extracted from other recordings. The training file has enough examples to seed retrieval or prompting. Fine-tuning and learning whether a person welcomes a proactive nudge require additional data. The source recordings contain no offer, dismissal, or agent authorization labels.

## Fields and provenance

- `source` gives the original task ID, recording ID, release and archive member, plus SHA-256 for the exact trace JSON used.
- `task` defines the goal and placeholders, with `order_id` resolved from the visible interface.
- `steps` lists the observed interface context and a normalized operator action or recorded result. `source_event_indices` are zero-based indices into the original JSON's `trace` array. Multiple indices can support one step. The final state is a browser snapshot.
- `prototype_requires_explicit_approval` is an annotation for the planned agent. `annotation_notes` records omissions or ambiguous capture details, such as a stale typing target that can be resolved using the focus action and final history.

The release authors license WONDERBREAD under CC BY 4.0. These annotations replace record-specific values with placeholders and omit original screenshots, HTML, addresses and click coordinates. The [download guide](../scripts/README.md) shows how to retrieve the exact public trace or SOP by recording ID. [WONDERBREAD paper](https://arxiv.org/abs/2406.13264) · [Original release](https://zenodo.org/records/14094162)
