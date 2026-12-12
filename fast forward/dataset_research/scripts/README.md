# Reproduce the dataset investigation

Run from the hackathon repository root. Python 3.10+, curl, Git and PyArrow are used for analysis. macOS Swift/AVFoundation and Vision scripts can reproduce the media probes where available. Asset files are staged in a temporary directory. Generated CSV, Markdown, HTML and compact excerpts are the review surface.

## Source collection and normalized tables

Start with the pinned inputs and original task catalog in the [earlier research scripts](../../research/scripts/README.md). Their cache contains the WebArena task definitions, Marble practice material and all SOP-Bench test configurations. The deep pass reads execution metadata and sample media in addition to that task-level snapshot.

```sh
seed_cache="$(mktemp -d)"
deep_cache="$(mktemp -d)"
python3 -B research/scripts/fetch_metadata.py "$seed_cache"
python3 -B research/scripts/inspect_drive_zips.py completion "$seed_cache/gui-completion-index-v3.json" --all-sops
python3 -B research/scripts/inspect_drive_zips.py grounding "$seed_cache/gui-grounding-index.json" --examples 1
python3 -B research/scripts/inspect_drive_zips.py understanding "$seed_cache/gui-understanding-index.json" --examples 1
python3 -B dataset_research/scripts/guiops.py "$seed_cache/gui-completion-index-v3.json" "$deep_cache/guiops.jsonl"
python3 -B dataset_research/scripts/index_gui_samples.py "$seed_cache" dataset_research/guiops_sample_index.csv
```

- **WONDERBREAD and Marble.** Follow the [recording audit and commands](../wonderbread_marble_appendix.md). They produce `wonderbread.jsonl` and `marble.jsonl`. One WONDERBREAD metadata Parquet is approximately 306 MB. The archive helper reads central directories and only requested member ranges. The source paper and reported totals are linked from the appendix.
- **PSAI and A11y-CUA.** Follow the [recording audit and commands](../psai_a11y_appendix.md). They produce `psai.jsonl`, `a11y.jsonl` and `a11y-tasks.json`. PSAI projects the selected metadata and event columns. A11y uses the pinned structured mirror without cloning large Full video assets. Sample checks reproduce offset and end-state observations.
- Save the normalized JSONL files in the same `deep_cache` directory. Put any selected WONDERBREAD raw JSONs under `wonderbread-evidence/` with their full recording ID in the filename and keep the A11y Reduced clone under `a11y-reduced/`. The evidence builder also recognizes the earlier local sibling WONDERBREAD sample and the `wb-chosen/` folder under the seed cache. It writes source pointers where the local raw files are unavailable.

## Rebuild outputs

```sh
python3 -B dataset_research/scripts/assemble.py "$deep_cache"
python3 -B dataset_research/scripts/write_reports.py
python3 -B dataset_research/scripts/write_evidence.py "$deep_cache" "$seed_cache"
python3 -B dataset_research/scripts/build_dashboard.py
python3 -B dataset_research/scripts/verify.py
```

The [source and measurement notes](../methods.md) explain the task keys, candidate membership, scores and unknown modality denominators. Source servers can change or rate-limit requests. Keep unknown fields on partial access and recheck the published counts before updating the catalog. Input caches contain raw source material and should stay outside the repository. The dashboard embeds the reviewed tables and can open without a network connection.
