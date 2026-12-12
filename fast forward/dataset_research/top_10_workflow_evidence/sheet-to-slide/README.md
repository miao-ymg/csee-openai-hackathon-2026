# Place a spreadsheet chart in a presentation

2 variants · 17 human demos · 17 human videos · 17 paired video/log files · ≥3 synchronized.

**Use case.** A reporting teammate moves a prepared spreadsheet chart onto a target slide.

**Observed.** A11y-CUA task 43 instructs a user to export a chart as an image and insert it into a presentation. A PSAI task transfers an Excel chart through copy and paste instead. SU/SU8/43 shows the chart in slide 2. BLVU/BLVU4/43 does so right before the recording ends, after an earlier blank slide.

**Workflow structure.** Select chart → copy or export → switch to slide → choose destination → insert → inspect rendered slide.

**Interpretation and boundaries.** Keep image and editable object modes explicit. Approval depends on the destination and whether an existing chart is replaced.

**Evaluation.** Check source chart fingerprint, destination slide and inserted object. The source reference in task 43 is Insert the bar chart visualization from Task ID 63.xlsx into PowerPoint Task ID 63.pptx, both in Documents > Task 63 Folder..

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 43 | BLVU/BLVU4/43 | `BLVU/BLVU4/43/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/BLVU/BLVU4/43/screen.mp4) | `BLVU/BLVU4/43/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/BLVU/BLVU4/43/1_explorer.exe.json) | Good; success. A keyboard-run Excel horizontal clustered bar chart appears on slide 2 near the last second of the MP4. The PowerPoint paste is logged at session +92.631 s and becomes visible between MP4 91.29 and 91.50 s. No post-paste save verified. |
| cm9u690s7000hxm0u0atrh4z9 | cm9u690zt001uxm0ujgshxqci | `videos/cm9u690zt001uxm0ujgshxqci.mp4` · [source](https://huggingface.co/datasets/anaisleila/computer-use-data-psai/resolve/0e1b7c63072833ba58b89dcfcc0cbac45107b0f4/videos/cm9u690zt001uxm0ujgshxqci.mp4) | `default/train row 1117 / events` · [source](https://datasets-server.huggingface.co/rows?dataset=anaisleila%2Fcomputer-use-data-psai&config=default&split=train&offset=1117&length=1) | Good; unlabeled. An existing Sales pie chart with three months is copied from Excel to PowerPoint slide 2 and resized. The PowerPoint focus event at OBS +7.71 s matches the app transition in the MP4. Save persistence unverified. |
| 43 | SU/SU8/43 | `SU/SU8/43/screen.mp4` · [source](https://huggingface.co/datasets/berkeley-hci/A11y-CUA/resolve/e1680f3b1733a90404a56e7c192051406183ad1f/SU/SU8/43/screen.mp4) | `SU/SU8/43/1_explorer.exe.json` · [source](https://huggingface.co/datasets/berkeley-hci/Reduced-A11y-CUA/resolve/26ee1103f74436cb7051543ba65d0c57902c0eb6/SU/SU8/43/1_explorer.exe.json) | Good; success. An Excel column chart is copied to slide 2 around MP4 25.90–26.80 s. PowerPoint events at session +28.615 and +30.952 s record paste and save. Chart type, axis labels and series should be checked independently for a stricter task. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 4 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the Full Hub video URL and the Reduced Hub metadata/event paths for the same recording ID. The session folder lists the rest of the per-application events.
- Use the exact video URL. Get the event array from the exact Hub Viewer row pointer or repeat the metadata projection in the [PSAI appendix](../../psai_a11y_appendix.md).

**Marble.** A chart is selected and the operator opens a compatible destination slide. Confirm the target slide and linked or static output before insertion.

**Langfuse.** Check source chart fingerprint, destination slide and inserted object. Is the chart placed legibly with the expected content? Use separate human timing labels.

**Implementation estimate.** 21–29 h; medium. The commercial suites are version-specific. The two sources demonstrate different transfer paths.

**Frame check for BLVU/BLVU4/43.** A keyboard-run Excel horizontal clustered bar chart appears on slide 2 near the last second of the MP4. The PowerPoint paste is logged at session +92.631 s and becomes visible between MP4 91.29 and 91.50 s. No post-paste save verified.

**Frame check for SU/SU8/43.** An Excel column chart is copied to slide 2 around MP4 25.90–26.80 s. PowerPoint events at session +28.615 and +30.952 s record paste and save. Chart type, axis labels and series should be checked independently for a stricter task.

**Frame check for cm9u690zt001uxm0ujgshxqci.** An existing Sales pie chart with three months is copied from Excel to PowerPoint slide 2 and resized. The PowerPoint focus event at OBS +7.71 s matches the app transition in the MP4. Save persistence unverified.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    Chart --> Clipboard
    Chart --> ImageExport
    Clipboard --> Slide
    ImageExport --> Slide
    Slide --> Insert
    Insert --> RenderedSlide
    Slide -. Confirm destination and effect .-> Insert
```

[Back to the ranked shortlist](../../ranked_workflows.md)
