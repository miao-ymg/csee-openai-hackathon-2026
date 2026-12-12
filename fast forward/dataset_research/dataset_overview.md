# Dataset overview

These counts describe the public datasets and indexed files examined on December 11, 2026. The original release grain appears alongside the deduplicated workflow analysis.

| Dataset | Unique tasks or cases | Workflow families | Human demos | Human videos | AI demos | Video + event traces, all origins | Objective ground truth tasks | Reproducible environment |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [WONDERBREAD](https://zenodo.org/records/14094162) | 606 | 163 | 2,928 | 2,928 | 0 | 2,928 | 564 | WebArena application setup available; original seeded instance unverified. |
| [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai) | 2,700 | 28 | 3,167 | 3,167 | 0 | 3,162 | 0 | Live websites and installed apps varied; no resettable fixture verified. |
| [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA) | 60 | 16 | 960 | 960 | 360 | 1,259 | 0 | Windows, browser and Office versions and study fixtures need setup. |
| [GUIOpsBench](https://arxiv.org/html/2611.38462v1) | 942 | 4 | 0 | 0 | 942 | 0 | 0 | No resettable local cloud-console environment was verified. |
| [SOP-Bench](https://huggingface.co/datasets/amazon/sop-bench) | 2,159 | 14 | 0 | 0 | 0 | 0 | 2,159 | Publisher provides mock tools; browser environment requires separate development. |
| [Marble examples](https://github.com/marble-company/make-it-hackathon) | 6 | 2 | 0 | 0 | 0 | 2 | 6 | Offline invoice desk and small purchase desk supplied. Desktop starter optional. |

A family is an intent group produced by explicit benchmark templates, curated cross-source memberships or semantic rules over the actual task descriptions. Unassigned task buckets remain visible and are excluded from family counts. Within a family, exact task IDs count once and recordings retain their own grain.

A known count accompanied by unknowns is a lower bound. Video + event traces means both assets are present; confirmed synchronization requires alignment evidence. See [field definitions](#reading-the-counts).

## WONDERBREAD

- **Coverage.** Canonical HF projection and original release assets reconciled by recording identity. See appendix. Release records or indexed items: **2,928**. Separately attributed recording records: **2,928**. Human captures in canonical release; archive-only leads retained as separate flags. [WONDERBREAD](https://zenodo.org/records/14094162)
- **Modalities (all origins).** Clicks 2,917, keyboard 1,998, timestamps 2,928, screenshots 2,928, DOM 2,928, accessibility 0.
- **Provenance.** ≥13 distinct demonstrator IDs where attributable, 0 synthetic rollouts and 0 unresolved archive-only runs. 15 labeled successes, 2 failures, 1 incomplete and 2,910 unlabeled. Outcome definitions vary by source.
- **Access and size.** Magento admin/storefront, GitLab, Reddit. 305,696,311 bytes for HF parquet; 132,654,580,976-byte original demos ZIP. Public Parquet, ZIPs, Drive folders and benchmark definitions. License is CC BY 4.0.
- **Limits.** Human capture does not establish synchronized playback, uniqueness of the person or success.

## PSAI

- **Coverage.** All metadata rows projected; capture IDs, per-row attached media and event evidence in appendix. Release records or indexed items: **3,267**. Separately attributed recording records: **3,167**. Raw rows; 100 repeated capture IDs removed from demonstration catalog. [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai)
- **Modalities (all origins).** Clicks 3,160, keyboard 2,836, timestamps 3,162, screenshots 1,349, DOM 1,766, accessibility 1,763.
- **Provenance.** Unknown distinct demonstrator IDs where attributable, 0 synthetic rollouts and 0 unresolved archive-only runs. 0 labeled successes, 0 failures, 0 incomplete and 3,167 unlabeled. Outcome definitions vary by source.
- **Access and size.** Mixed consumer sites, spreadsheets, Office, Outlook and desktop apps. 7,872,082,092 bytes of Viewer Parquet; publisher reports 49.2 GB for full repo. Public row reader and individual media references. License is MIT (publisher card).
- **Limits.** Task templates and unique recordings have different counts. No independent output oracle verified.

## A11y-CUA

- **Coverage.** Session IDs reconciled against Full and Reduced; events and original task metadata audited. Release records or indexed items: **1,320**. Separately attributed recording records: **1,320**. Human or AI study sessions; Reduced mirrors Full. [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA)
- **Modalities (all origins).** Clicks 698, keyboard 1,042, timestamps 1,262, screenshots 0, DOM 353, accessibility 1,262.
- **Provenance.** 16 distinct demonstrator IDs where attributable, 0 synthetic rollouts and 0 unresolved archive-only runs. 982 labeled successes, 338 failures, 0 incomplete and 0 unlabeled. Outcome definitions vary by source.
- **Access and size.** Windows and Chrome, Word, Excel, PowerPoint and assistive tools. See Full and Reduced storage and asset details in the appendix. Public Full and Reduced Hub mirrors. License is CC BY 4.0.
- **Limits.** Human outcome labels are self-reported. Author-reviewed AI outcomes use a different procedure.

## GUIOpsBench

- **Coverage.** All 24 ZIP directories and 942 completion JSON files parsed; 941 SOP descriptions from packaged completion. Release records or indexed items: **18,187**. Separately attributed recording records: **942**. Public packaged completion trajectories plus understanding and grounding items. [GUIOpsBench](https://arxiv.org/html/2611.38462v1)
- **Modalities (all origins).** Clicks 935, keyboard 103, timestamps 942, screenshots 942, DOM 942, accessibility Unknown.
- **Provenance.** 0 distinct demonstrator IDs where attributable, 0 synthetic rollouts and 0 unresolved archive-only runs. 203 labeled successes, 0 failures, 0 incomplete and 739 unlabeled. Outcome definitions vary by source.
- **Access and size.** AWS, Google Cloud, Alibaba Cloud and Volcengine consoles. Public ZIPs sum to 22,309,166,168 bytes; paper reports 101.86 GB for study dataset. Public Drive ZIPs with HTTP byte ranges. License is Dataset reuse terms unverified.
- **Limits.** 12,212 QA and 5,033 grounding items are inventoried separately. Study and public counts differ.

## SOP-Bench

- **Coverage.** 14 configurations, all decoded case rows; the Viewer counts 2,163 input rows. Release records or indexed items: **2,159**. Separately attributed recording records: **0**. 2,154 well-formed main-export rows plus 5 alternate conflict-branch rows. [SOP-Bench](https://huggingface.co/datasets/amazon/sop-bench)
- **Modalities (all origins).** Clicks 0, keyboard 0, timestamps 0, screenshots 0, DOM 0, accessibility 0.
- **Provenance.** 0 distinct demonstrator IDs where attributable, 0 synthetic rollouts and 0 unresolved archive-only runs. 0 labeled successes, 0 failures, 0 incomplete and 0 unlabeled. Outcome definitions vary by source.
- **Access and size.** Structured input tables and mocked tools. 584,329 bytes of CSV input reported by the Viewer, including conflicted email source. Public structured cases and mock-tool specs. License is CC BY-NC 4.0.
- **Limits.** Human-authored SOPs and evaluated outputs, with no GUI execution demonstration.

## Marble examples

- **Coverage.** Both workflows and all six click traces inspected; two invoice recordings checked. Release records or indexed items: **6**. Separately attributed recording records: **6**. Synthetic practice rollouts across two workflow graphs. [Marble examples](https://github.com/marble-company/make-it-hackathon)
- **Modalities (all origins).** Clicks 6, keyboard 1, timestamps 6, screenshots 0, DOM 0, accessibility 0.
- **Provenance.** 0 distinct demonstrator IDs where attributable, 6 synthetic rollouts and 0 unresolved archive-only runs. 2 labeled successes, 0 failures, 0 incomplete and 4 unlabeled. Outcome definitions vary by source.
- **Access and size.** Two small organizer-supplied browser desks. 170,999 bytes of listed invoice video; optional desktop image 4.7 GB. Public synthetic trace files and browser source. License is No explicit reuse license found.
- **Limits.** Synthetic examples and operator feedback. No genuine human-screen corpus.

## Reading the counts

- The WONDERBREAD union includes original index pointers outside the canonical 598-task export. An extra pointer can aid retrieval and remains distinct from an attributed human demonstration.
- A11y-CUA Full and Reduced are two representations of the same execution. Human success is a study self-report. AI scores use the study's adjudication.
- GUIOpsBench understanding and grounding samples have IDs, labels and files at a different grain from an execution. The [sample index](guiops_sample_index.csv) lists 17,245 public members. The 942 completion episodes are in both catalogs, with different roles. Reviewer criteria and author flags are not live replay verification.
- SOP-Bench unit rows are structured cases. Zero in a recording field for this source denotes absence of a human GUI capture in the release.
- A conservative objective flag requires a stated exact expected result or a specific URL or application-state check. Open-ended answers, self-report, and a visible success toast alone do not qualify. Structured SOP output cases qualify at case grain.
- Demonstrator IDs refer to source-attributable anonymized identities. A distinct recording or machine is insufficient to identify a person.
- Aligned examples were sampled intentionally for usefulness and accessibility. They are unsuitable for estimating the share of all synchronized recordings.

## Inspect the evidence

- [Inventory with counts and unknown denominators](dataset_inventory.csv)
- [Task-level catalog](workflow_catalog.csv) and [recording-level catalog](demonstration_catalog.csv)
- [Workflow groups](workflow_clusters.csv) and [decision dashboard](dataset_dashboard.html)
- [Source and measurement notes](methods.md)
