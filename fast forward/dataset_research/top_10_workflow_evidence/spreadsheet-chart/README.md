# Turn a selected cell range into a chart

3 variants · 18 human demos · 18 human videos · 18 paired video/log files · ≥1 synchronized.

**Use case.** A spreadsheet user creates a chart from an existing selected range.

**Observed.** A11y-CUA task 30 holds a chart-creation instruction constant across human conditions. PSAI supplies related pie and bar chart tasks. In sampled task 30 videos, one chart included an extra series and another used a line chart for the requested bar-chart goal. Verify dataset range, chart type and labels independently.

**Workflow structure.** Select the source cells → open Insert Chart → choose a chart type → inspect data range, series and output.

**Interpretation and boundaries.** Ask what comparison the chart should communicate and verify exact range and output in a local fixture.

**Evaluation.** Compare range, series, chart type, labels and output location. The source reference in task 30 is Open Task ID 43.xlsx in Documents > Task 43 folder, create a bar chart where the x-axis is "Book Title" and the y-axis is the "Days to Finish". The title of the chart is "Summer Reading.

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 30 | SU/SU6/30 | `SU/SU6/30/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/SU/SU6/30/screen.mp4) | `SU/SU6/30/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU6/30/1_explorer.exe.json) | Partial; success. Clustered-column selection is visible at MP4 49.50–50.50 s and in the Excel click log at session +52.055 s. The title ends as Summer Reading, with an extra Rating series. Self-reported success. |
| 30 | BLVU/BLVU4/30 | `BLVU/BLVU4/30/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU4/30/screen.mp4) | `BLVU/BLVU4/30/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU4/30/1_explorer.exe.json) | Partial; failure. A keyboard-only navigation path produced a line chart with an extra Rating series and the default title. This agrees with self-reported failure. |
| 30 | BLVU/BLVU1/30 | `BLVU/BLVU1/30/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU1/30/screen.mp4) | `BLVU/BLVU1/30/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU1/30/1_explorer.exe.json) | Unknown; failure. Session metadata and interaction payloads parsed; screen media not viewed. |
| cm9qi2sx5000gx60w6g73vkf7 | cm9qi2tb90066x60weoi8qkqc | `videos/cm9qi2tb90066x60weoi8qkqc.mp4` · [source](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9qi2tb90066x60weoi8qkqc.mp4) | `default/train row 1403 / events` · [source](https://datasets-server.huggingface.co/rows?dataset=anaisleila%2Fcomputer-use-data-psai&config=default&split=train&offset=1403&length=1) | Unknown; unlabeled. Author-attributed human vendor; media not reviewed. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 4 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.
- Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix](../../psai_a11y_appendix.md).

**Marble.** The user selects a structured data range and signals analysis intent. Confirm chart type, axes or headers when more than one interpretation fits.

**Langfuse.** Compare range, series, chart type, labels and output location. Does the selected visual communicate the intended comparison? Use separate human timing labels.

**Implementation estimate.** 17–24 h; medium. Live Office use depends on installed versions and fixtures; mock fidelity can dominate setup.

**Frame check for SU/SU6/30.** Clustered-column selection is visible at MP4 49.50–50.50 s and in the Excel click log at session +52.055 s. The title ends as Summer Reading, with an extra Rating series. Self-reported success.

**Frame check for BLVU/BLVU4/30.** A keyboard-only navigation path produced a line chart with an extra Rating series and the default title. This agrees with self-reported failure.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    DataRange --> InsertMenu
    InsertMenu --> ChartType
    ChartType --> Chart
    Chart -. Validate range and series .-> Readback
    Readback -. Extra series or wrong type .-> CorrectOrAsk
```

[Back to the ranked shortlist](../../ranked_workflows.md)
