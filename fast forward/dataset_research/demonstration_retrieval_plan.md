# Minimum demonstration retrieval plan

Start with a small subset of the top five scored workflow families. Media bytes are published uncompressed file sizes. ZIP ranges transfer the requested compressed member plus a shared directory and header overhead. Fetch event logs first and play the selected videos only as needed. An extraction holdout tests recipe reconstruction. Product and timing holdouts need distinct fixtures and new permission or timing labels.

## 1. Pending-order follow-up

Retrieve a search or filter recipe, then map semantic note and receipt actions from the trace.

- Use the exact archive member paths with the [selective media helper](scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |
|---|---|---|---|---|---|
| Learning | WONDERBREAD / 494 | 494 @ 2023-12-30-23-48-17 | `demos/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 43,682,022 | `demos_sop_and_trace_only/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 6,059,748 | [{"exact_match": "Yo, your order will be shipped soon!"}] |
| Learning | WONDERBREAD / 495 | 495 @ 2023-12-30-23-49-26 | `demos/495 @ 2023-12-30-23-49-26/495 @ 2023-12-30-23-49-26.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 48,094,080 | `demos_sop_and_trace_only/495 @ 2023-12-30-23-49-26/495 @ 2023-12-30-23-49-26.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 6,034,077 | [{"exact_match": "Thanks, your order is ready to be shipped!"}] |
| Development | WONDERBREAD / 494 | 494 @ 2024-01-07-17-31-39 | `demos/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 78,000,169 | `demos_sop_and_trace_only/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 7,379,904 | [{"exact_match": "Yo, your order will be shipped soon!"}] |
| Held-back extraction | WONDERBREAD / 495 | 495 @ 2024-01-06-21-17-23 | `demos/495 @ 2024-01-06-21-17-23/495 @ 2024-01-06-21-17-23.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 31,509,157 | `demos_sop_and_trace_only/495 @ 2024-01-06-21-17-23/495 @ 2024-01-06-21-17-23.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 4,144,174 | [{"exact_match": "Thanks, your order is ready to be shipped!"}] |

[Full evidence folder](top_10_workflow_evidence/pending-order-follow-up/README.md)

## 2. Transfer web tabular data into a sheet

Learn table selection, browser export or clipboard steps and spreadsheet placement.

- Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.
- Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix](psai_a11y_appendix.md).

| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |
|---|---|---|---|---|---|
| Learning | A11y-CUA / 40 | BLVU/BLVU5/40 | `BLVU/BLVU5/40/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU5/40/screen.mp4) · 8,391,581 | `BLVU/BLVU5/40/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU5/40/1_explorer.exe.json) · Unknown | The two matching titles appear in workbook cells A13–A14. Verify cell values and persistence separately. |
| Learning | A11y-CUA / 40 | SU/SU6/40 | `SU/SU6/40/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/SU/SU6/40/screen.mp4) · 8,472,260 | `SU/SU6/40/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU6/40/1_explorer.exe.json) · Unknown | The two matching titles appear in workbook cells A13–A14. Verify cell values and persistence separately. |
| Held-back extraction | PSAI / cma092hpk00aawu0vj9tksvfs | cma092ib400fbwu0v80x6y8up | `videos/cma092ib400fbwu0v80x6y8up.mp4` · [source](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cma092ib400fbwu0v80x6y8up.mp4) · 5,575,229 | `default/train row 1239 / events` · [source](https://datasets-server.huggingface.co/rows?dataset=anaisleila%2Fcomputer-use-data-psai&config=default&split=train&offset=1239&length=1) · Unknown | A new fixture outcome is required. |

[Full evidence folder](top_10_workflow_evidence/web-data-to-sheet/README.md)

## 3. Place a spreadsheet chart in a presentation

Learn chart selection, export or copy, destination switch and insert.

- Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.
- Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix](psai_a11y_appendix.md).

| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |
|---|---|---|---|---|---|
| Learning | A11y-CUA / 43 | BLVU/BLVU4/43 | `BLVU/BLVU4/43/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU4/43/screen.mp4) · 4,970,400 | `BLVU/BLVU4/43/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU4/43/1_explorer.exe.json) · Unknown | Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents &gt; Task 63 Folder. |
| Development | PSAI / cm9u690s7000hxm0u0atrh4z9 | cm9u690zt001uxm0ujgshxqci | `videos/cm9u690zt001uxm0ujgshxqci.mp4` · [source](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9u690zt001uxm0ujgshxqci.mp4) · 880,893 | `default/train row 1117 / events` · [source](https://datasets-server.huggingface.co/rows?dataset=anaisleila%2Fcomputer-use-data-psai&config=default&split=train&offset=1117&length=1) · Unknown | A new fixture outcome is required. |
| Held-back extraction | A11y-CUA / 43 | SU/SU8/43 | `SU/SU8/43/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/SU/SU8/43/screen.mp4) · 2,472,302 | `SU/SU8/43/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU8/43/1_explorer.exe.json) · Unknown | Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents &gt; Task 63 Folder. |

[Full evidence folder](top_10_workflow_evidence/sheet-to-slide/README.md)

## 4. Draft a refund request from an order

Learn navigation from order history to the contact form and extract required facts.

- Use the exact archive member paths with the [selective media helper](scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |
|---|---|---|---|---|---|
| Learning | WONDERBREAD / 528 | 528 @ 2023-12-27-08-40-56 | `demos/528 @ 2023-12-27-08-40-56/528 @ 2023-12-27-08-40-56.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 60,252,462 | `demos_sop_and_trace_only/528 @ 2023-12-27-08-40-56/528 @ 2023-12-27-08-40-56.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 2,116,033 | [{"must_include": ["refund", "it broke after three days of use", "000000180", "12.99"]}] |
| Development | WONDERBREAD / 653 | 653 @ 2024-01-02-00-54-09 | `demos/653 @ 2024-01-02-00-54-09/653 @ 2024-01-02-00-54-09.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 62,453,639 | `demos_sop_and_trace_only/653 @ 2024-01-02-00-54-09/653 @ 2024-01-02-00-54-09.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 3,976,310 | [{"must_include": ["refund", "it broke after three days of use", "000000180", "B087QJN9W1"]}] |
| Held-back extraction | WONDERBREAD / 529 | 529 @ 2023-12-27-08-39-09 | `demos/529 @ 2023-12-27-08-39-09/529 @ 2023-12-27-08-39-09.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 63,704,879 | `demos_sop_and_trace_only/529 @ 2023-12-27-08-39-09/529 @ 2023-12-27-08-39-09.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 2,126,570 | [{"must_include": ["refund", "it broke after three days of use", "000000148", "169.95"]}] |

[Full evidence folder](top_10_workflow_evidence/refund-request/README.md)

## 5. Update on-hand stock from a receipt

Learn product resolution, quantity editing and visible save paths.

- Use the exact archive member paths with the [selective media helper](scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

| Role | Dataset / task | Recording | Video file / size bytes | Event file / size bytes | Expected output |
|---|---|---|---|---|---|
| Learning | WONDERBREAD / 768 | 768 @ 2024-01-04-20-15-19 | `demos/768 @ 2024-01-04-20-15-19/768 @ 2024-01-04-20-15-19.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 39,026,482 | `demos_sop_and_trace_only/768 @ 2024-01-04-20-15-19/768 @ 2024-01-04-20-15-19.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 7,223,480 | [{"exact_match": "5"}, {"exact_match": "1"}] |
| Negative development case | WONDERBREAD / 768 | 768 @ 2023-12-31-04-23-22 | `demos/768 @ 2023-12-31-04-23-22/768 @ 2023-12-31-04-23-22.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 21,811,372 | `demos_sop_and_trace_only/768 @ 2023-12-31-04-23-22/768 @ 2023-12-31-04-23-22.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 5,858,393 | [{"exact_match": "5"}, {"exact_match": "1"}] This capture failed the referenced outcome check. |
| Held-back extraction | WONDERBREAD / 769 | 769 @ 2024-01-02-14-28-45 | `demos/769 @ 2024-01-02-14-28-45/769 @ 2024-01-02-14-28-45.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) · 148,142,581 | `demos_sop_and_trace_only/769 @ 2024-01-02-14-28-45/769 @ 2024-01-02-14-28-45.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) · 12,433,371 | [{"exact_match": "478"}, {"exact_match": "478"}, {"exact_match": "478"}, {"exact_match": "478"}, {"exact_match": "478"}] |

[Full evidence folder](top_10_workflow_evidence/stock-receipt/README.md)

## Retrieval sanity checks

- Match the complete recording ID and file member path. When an original WONDERBREAD ZIP member includes an alias suffix, use it verbatim.
- Read the exact WebArena or study instruction before deciding whether the run completed. Apparent UI success can coexist with a wrong field.
- Check final GUI state and benchmark result separately. Use at least two unambiguous media/action anchors before marking alignment verified.
- Keep training traces out of held-out prototype cases. Rebuild the smallest needed screen surface with fictional data.
