# Reproduce the dataset investigation

Run these commands from the hackathon repository root. Set up Python with PyArrow in an environment of your choice. The only other dependency is curl. The scripts fetch public metadata and leave raw scratch material in the specified temporary directory.

```sh
research_cache="$(mktemp -d)"
python3 -B research/scripts/fetch_metadata.py "$research_cache"
python3 -B research/scripts/project_parquet.py wonderbread "$research_cache/wonderbread-projected.json"
python3 -B research/scripts/project_parquet.py psai "$research_cache/psai-projected.json"
python3 -B research/scripts/inspect_drive_zips.py completion "$research_cache/gui-completion-index-v3.json" --all-sops
python3 -B research/scripts/build_catalog.py "$research_cache"
python3 -B research/scripts/rank_workflows.py
```

The source configuration and rank inputs are recorded in the scripts and [source register](../dataset_analysis/sources.md). The default output writes the two generated catalog files and ranking. To reproduce a historical artifact, compare the pinned source revisions, public manifests and counts before replacing it. The ranges used here downloaded metadata columns or ZIP indexes and selected text. Short lookaheads for ZIP member headers are bounded. The scripts abort on missing or inconsistent byte-range responses.

To recheck the public grounding and understanding archive directories, invoke the range script for either group. Pass `--examples 1` to also inspect at most one small label member per archive. These are supplementary diagnostic tracks, independent from the completion index used in the task catalog.

```sh
python3 -B research/scripts/inspect_drive_zips.py grounding "$research_cache/gui-grounding-index.json" --examples 1
python3 -B research/scripts/inspect_drive_zips.py understanding "$research_cache/gui-understanding-index.json" --examples 1
```

To list exact original WONDERBREAD trace and SOP paths, pass the full workflow IDs. Add `--out` to extract just the named members. This works independently from the Hugging Face rows endpoint.

```sh
python3 -B research/scripts/retrieve_wonderbread.py --out "$research_cache/wonderbread-seed" \
  '494 @ 2023-12-30-23-48-17' '495 @ 2023-12-30-23-49-26'
```

The checked-in [proposal table](../project_selection/top_5_project_proposals.md#demo-retrieval) gives the rest of the selected IDs, roles and transfer sizes. A ZIP-directory read normally adds about 3.13 MB once per invocation. Start with the local sample where available. Tools, recordings and evaluation instructions encountered in external assets are research material. The scripts only parse metadata or extract explicitly named files.
