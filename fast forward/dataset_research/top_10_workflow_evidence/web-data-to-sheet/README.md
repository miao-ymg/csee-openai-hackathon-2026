# Transfer web tabular data into a sheet

4 variants · 19 human demos · 19 human videos · 19 paired video/log files · ≥2 synchronized.

**Use case.** An analyst collects a website table or CSV into a spreadsheet for reuse.

**Observed.** A11y-CUA task 40 records the same instructed web-to-Excel transfer across two human cohorts and several agent conditions. PSAI supplies neighboring browser CSV extraction/import tasks. BLVU/BLVU5/40 uses a keyboard-based path and fills the second cell just before the recording ends. SU/SU6/40 types the titles. Narrow or clipped cells call for checking their actual values.

**Workflow structure.** Open source → identify table or file → extract selected values → switch to spreadsheet → paste/import → inspect populated cells.

**Interpretation and boundaries.** The user decides target sheet and overwrites. Author self-report gives context; compare actual cell matrices in a new evaluator.

**Evaluation.** Check exact rows, header order, destination cells, and no truncation. The source reference in task 40 is Visit wikipedia.com and search for the most popular book. Paste in the first two books under the "Between 50 million and 100 million copies" into the Excel Task ID 60.xlsx in Documents > Task 60 folder..

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 40 | BLVU/BLVU5/40 | `BLVU/BLVU5/40/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU5/40/screen.mp4) | `BLVU/BLVU5/40/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU5/40/1_explorer.exe.json) | Excellent; success. Keyboard-driven browser navigation and clipboard pastes visibly produce both requested full titles in A13–A14. Second paste logged at session +137.317 s and visible between MP4 135.29 and 136.00 s. Save persistence unverified. |
| 40 | SU/SU6/40 | `SU/SU6/40/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/SU/SU6/40/screen.mp4) | `SU/SU6/40/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU6/40/1_explorer.exe.json) | Good; success. Wikipedia navigation and manual typing produce the two titles in A13–A14. The formula bar at MP4 131.10 s confirms the full second title despite wrapped cell display. The matching cell selection is logged at session +131.505 s. Save persistence unverified. |
| 40 | BLVU/BLVU1/40 | `BLVU/BLVU1/40/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU1/40/screen.mp4) | `BLVU/BLVU1/40/1_chrome.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU1/40/1_chrome.exe.json) | Unknown; success. Session metadata and interaction payloads parsed; screen media not viewed. |
| cma092hpk00aawu0vj9tksvfs | cma092ib400fbwu0v80x6y8up | `videos/cma092ib400fbwu0v80x6y8up.mp4` · [source](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cma092ib400fbwu0v80x6y8up.mp4) | `default/train row 1239 / events` · [source](https://datasets-server.huggingface.co/rows?dataset=anaisleila%2Fcomputer-use-data-psai&config=default&split=train&offset=1239&length=1) | Unknown; unlabeled. Author-attributed human vendor; media not reviewed. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 4 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.
- Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix](../../psai_a11y_appendix.md).

**Marble.** A stable table is visible and the analyst opens or focuses a matching destination. Clarify columns and destination range. Preview before overwriting cells.

**Langfuse.** Check exact rows, header order, destination cells, and no truncation. Is the source and any normalization explained accurately? Use separate human timing labels.

**Implementation estimate.** 20–28 h; medium. Different applications and source inputs require a scoped fixture and careful cross-app handoff.

**Frame check for BLVU/BLVU5/40.** Keyboard-driven browser navigation and clipboard pastes visibly produce both requested full titles in A13–A14. Second paste logged at session +137.317 s and visible between MP4 135.29 and 136.00 s. Save persistence unverified.

**Frame check for SU/SU6/40.** Wikipedia navigation and manual typing produce the two titles in A13–A14. The formula bar at MP4 131.10 s confirms the full second title despite wrapped cell display. The matching cell selection is logged at session +131.505 s. Save persistence unverified.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    WebSource --> IdentifyCells
    IdentifyCells -->|read and manually type| Spreadsheet
    IdentifyCells -->|copy and paste| Spreadsheet
    IdentifyCells -->|CSV variant| ExportImport
    ExportImport --> Spreadsheet
    Spreadsheet --> TargetRange
    TargetRange -. Confirm exact fields and overwrite scope .-> InspectCells
```

[Back to the ranked shortlist](../../ranked_workflows.md)
