# Draft and assign a GitLab issue

12 variants · 60 human demos · 60 human videos · 60 paired video/log files · ≥1 synchronized.

**Use case.** A developer creates a new issue, sometimes with owner and due date.

**Observed.** 658 @ 2023-12-25-09-37-13 reaches the issue composer via a global repo search, fills title, assignee and due date, and creates issue 1534. A separate 659 run typed a date different from the benchmark request. A created issue can still fail field checks.

**Workflow structure.** GitLab project → Issues → New issue → enter title → optional assignee/date → create → read back exact fields.

**Interpretation and boundaries.** Human intent and permissions determine project and assignee. Use a test fixture and confirm before creating.

**Evaluation.** Inspect the new issue's project, title, exact assignee, date and duplicate count. The source reference in task 658 is [{"exact_match": "401 bad gateway"}, {"must_include": ["Dec 31, 2030"]}, {"must_include": ["Roshan Jossey"]}].

## Representative recordings

| Task | Recording ID | Media | Events | Quality and outcome |
|---|---|---|---|---|
| 658 | 658 @ 2023-12-25-09-37-13 | `demos/658 @ 2023-12-25-09-37-13/658 @ 2023-12-25-09-37-13.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/658 @ 2023-12-25-09-37-13/658 @ 2023-12-25-09-37-13.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Excellent; success. At 43 s issue title and assignee are visible, before the due date is completed. At 57 s the create click is loading, and by 59 s issue 1534 shows the requested title, Dec 31 2030, and the requested assignee handle. The benchmark display-name spelling differs from the displayed profile. |
| 659 | 659 @ 2023-12-25-09-41-21 | `demos/659 @ 2023-12-25-09-41-21/659 @ 2023-12-25-09-41-21.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/659 @ 2023-12-25-09-41-21/659 @ 2023-12-25-09-41-21.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Partial; failure. The trace shows that the intended issue was created and assigned. Its final DOM shows April 1, 2030. The expected date is April 1, 2033. |
| 660 | 660 @ 2023-12-25-09-44-44 | `demos/660 @ 2023-12-25-09-44-44/660 @ 2023-12-25-09-44-44.mp4` · [source](https://zenodo.org/records/14094162/files/demos.zip) | `demos_sop_and_trace_only/660 @ 2023-12-25-09-44-44/660 @ 2023-12-25-09-44-44.json` · [source](https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip) | Unknown; unlabeled. Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings. |

Read [exact task instructions and oracles](task_examples.csv) and [timestamped trace excerpts](trace_examples.jsonl). 2 sampled traces include compact observed events. The excerpts omit typed values, screenshots, and incidental account data.

## Retrieval

- Use the exact archive member paths with the [selective media helper](../../scripts/wonderbread_archives.py). From the repo root, run `python3 dataset_research/scripts/wonderbread_archives.py extract CACHE demos '<recording ID>' --kind video`. For traces, select the `demos_sop_and_trace_only` archive and pass `--kind trace sop`. The table's ZIP link points to the complete archive.

**Marble.** The issue composer is open with a stable project and incomplete known fields. Disambiguate project and assignee, preview content, then wait for approval.

**Langfuse.** Inspect the new issue's project, title, exact assignee, date and duplicate count. Is the proposed summary actionable and faithful to the observed issue context? Use separate human timing labels.

**Implementation estimate.** 19–28 h; medium. The original GitLab instance was not recreated. Repository opening alone is weak context.

## Generalized state graph

Solid paths summarize observed sequences or published variants. Dotted transitions are proposed prototype behavior to test with new inputs.

```mermaid
flowchart LR
    FindProject --> Issues
    Issues --> Composer
    Composer --> Title
    Title -->|explicit owner and date| Assignment
    Assignment --> SavedIssue
    Title -->|basic issue variant| SavedIssue
    SavedIssue -. Compare field values .-> Readback
```

[Back to the ranked shortlist](../../ranked_workflows.md)
