# Decision findings

The clearest candidates to compare before choosing are **pending-order follow-up**, **date-range operations reports**, and **web-to-spreadsheet transfer**. They exercise three different risks: authorization and notification, timing around a read-only task, and cross-app transfer. Refund drafting and GitLab issue creation are also well-supported workplace options. The ranking is a review queue for the team.

## What is available

- **6,473 task or case IDs** and **8,363 recording or trajectory records** in the main catalogs. The recording table includes human, agent and synthetic origins with individual source identifiers.
- **Most human captures.** PSAI (3,167), WONDERBREAD (2,928), A11y-CUA (960). A purposive media/trace audit assessed 20 human records as Good or Excellent. WONDERBREAD offers the cleanest combination of business task definitions, screen media and exact reference checks. PSAI has broader app coverage. A11y-CUA has the strongest evidence of repeated tasks across distinct people.
- **Existing reference outcomes.** WONDERBREAD's WebArena fixtures verify many exact URL, answer, and DOM conditions. SOP-Bench has structured labels with no human GUI traces. A11y-CUA human outcomes are self-reported. GUIOpsBench provides agent verification criteria and action traces.
- **A saved screen can still fail.** A stock-update recording saved quantity five while the SKU remained Out of Stock. A GitLab issue was created with the wrong year, and an A11y-CUA chart displayed an extra series. Field-level checks can expose errors that the source success label or save toast does not evaluate.
- **Easiest environment.** Marble's invoice and purchase examples come with small browser desks. Their synthetic inputs make them useful fallback demos. Among human-backed workflows, a narrow report fixture has the smallest surface.

### Families with the most confirmed human videos

| Intent family | Confirmed human videos | Human demonstrations | Task or case variants |
|---|---:|---:|---:|
| Plan travel or locate services | 178 | 178 | 114 |
| Create and update presentation slides | 100 | 100 | 49 |
| Look up educational information | 91 | 91 | 83 |
| Find and retrieve research papers | 83 | 83 | 46 |
| Calculate or summarize spreadsheet cells | 78 | 78 | 60 |
| Capture or crop screen content | 65 | 65 | 14 |

### Media alignment and repeat demonstrators

Confirmed synchronized examples are available for Pending-order follow-up (1), Transfer web tabular data into a sheet (2), Place a spreadsheet chart in a presentation (3), Draft a refund request from an order (1), Update on-hand stock from a receipt (1), Draft and assign a GitLab issue (1), Run a date-range operations report (1), Read a bestsellers report (2), Turn a selected cell range into a chart (1), Summarize customer review evidence (1), Draft a merge-request follow-up (1). These are verified minima from purposive spot checks, not estimates of complete coverage.
Families with distinct attributed demonstrators include Transfer web tabular data into a sheet (≥16), Place a spreadsheet chart in a presentation (≥16), Turn a selected cell range into a chart (≥16), Apply consistent document headings (≥16), Filter and inspect orders by status (10), Summarize project contributions (≥9), Draft a refund request from an order (≥8), Draft and assign a GitLab issue (7). A11y-CUA records the same 60 assigned tasks across 16 known human participants. Multiple PSAI capture IDs do not establish multiple people.

## Top ten to review

| Rank | Workflow | Score | Evidence |
|---:|---|---:|---|
| 1 | [Pending-order follow-up](top_10_workflow_evidence/pending-order-follow-up/README.md) | 90.0 | 8 human recordings over 2 variants |
| 2 | [Transfer web tabular data into a sheet](top_10_workflow_evidence/web-data-to-sheet/README.md) | 89.6 | 19 human recordings over 4 variants |
| 3 | [Place a spreadsheet chart in a presentation](top_10_workflow_evidence/sheet-to-slide/README.md) | 86.4 | 17 human recordings over 2 variants |
| 4 | [Draft a refund request from an order](top_10_workflow_evidence/refund-request/README.md) | 86.2 | 48 human recordings over 10 variants |
| 5 | [Update on-hand stock from a receipt](top_10_workflow_evidence/stock-receipt/README.md) | 85.4 | 18 human recordings over 3 variants |
| 6 | [Draft and assign a GitLab issue](top_10_workflow_evidence/issue-draft-and-assignment/README.md) | 85.0 | 60 human recordings over 12 variants |
| 7 | [Run a date-range operations report](top_10_workflow_evidence/period-report/README.md) | 84.8 | 49 human recordings over 10 variants |
| 8 | [Read a bestsellers report](top_10_workflow_evidence/bestsellers-report/README.md) | 84.4 | 35 human recordings over 7 variants |
| 9 | [Turn a selected cell range into a chart](top_10_workflow_evidence/spreadsheet-chart/README.md) | 84.0 | 18 human recordings over 3 variants |
| 10 | [Attach carrier tracking to an order](top_10_workflow_evidence/tracking-entry/README.md) | 83.2 | 16 human recordings over 4 variants |

## Three short evidence checks before selection

1. **Pending-order follow-up.** Compare a settled note-entry visit with a read-only visit to the same order. Check that the open-form and entered-text evidence is sufficient without assuming the goal. The distinct approval and visible receipt make a controlled Langfuse experiment feasible.
2. **Date-range operations reports.** Resolve one explicit and one relative range with a frozen calendar. Check the report type, dates and on-screen result. Then decide whether quiet/draft/clarify timing is compelling enough for the demo.
3. **Web-to-spreadsheet transfer.** Revisit one human keyboard-first and one mouse-oriented run. Check whether a minimal browser workbook can faithfully reproduce the transfer, destination confirmation and exact-cell oracle.

## Limits that can change the decision

- None of the reviewed releases labels when a person wants proactive help. Any timing comparison needs held-out episode labels and explicit human feedback.
- Complete screen recordings, event-log availability, verified alignment and correct outcomes are separate checks. Sampled quality and synchronization counts are lower bounds.
- GUIOpsBench's paper and public archive counts differ. The public completion set contains agent-generated episodes and needs a local or authorized console environment.
- A11y-CUA and PSAI provide useful alternative paths across actual applications. Shared trace goals do not guarantee compatibility with current desktop software, resettable data, or interaction preferences.
- PSAI task metadata can name one app while a paired recording uses another. Reviewed draft-message captures used a different messenger, and one showed a send. Keep initial demos in an isolated fixture and verify exact visible effects. [PSAI media audit](psai_a11y_appendix.md)

[Dashboard](dataset_dashboard.html) · [Full shortlist](ranked_workflows.md) · [Demo acquisition plan](demonstration_retrieval_plan.md) · [Evaluation opportunities](evaluation_opportunities.md)
