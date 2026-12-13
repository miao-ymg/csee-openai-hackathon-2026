# Team Con-Fusion · Make It Hackathon

This repository contains Team Con-Fusion’s browser-based task autocomplete
prototypes for [Marble’s Make It Hackathon](https://github.com/marble-company/make-it-hackathon).

[Langfuse project](https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d)

## Run the Fast Forward demo

Fast Forward is the floating orb in the Marble Corp. ERP demo. These examples use
a local inbox and synthetic records. They run without API keys.

### Setup

Use macOS with Google Chrome, Python 3.10 or later, Node.js with npm, and the
Xcode Command Line Tools. Run these commands from the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pypdf playwright
npm ci --prefix 'fast forward'
```

### Smalltown Mutual commission statement

This sample uses the same commission statement as the showcase. The checkout on
`main` offers the handoff from the attachment preview and enters the approved
rows through the ERP’s CSV import.

1. Launch directly into the Smalltown Mutual email:

   ```sh
   python -B final/sop-matcher/local_demo.py --fast-forward --message scenario_05
   ```

2. In the Chrome window opened by the launcher, expand **Attachment preview**
   in **comission report attached (sorry for delay)**. Keep the email open.
   After a short pause, the orb shows **Prepare commission statement**.
3. Select **Review rows** in the orb. The proposal contains **8 policy lines**
   totaling **$1,008.32**.
4. Choose **Take over task**. Fast Forward opens reconciliation, imports the
   rows, saves the statement and reads back the saved revision. The orb shows
   **Finished task** once it has verified the save.
5. To inspect the result, select **Open reconciliation → Policy Lines** on the
   source email and check the saved rows in `STM-2026-11`.

To replay the example, stop the launcher and run the same command again. Each
launch starts with fresh demo records.

### Other Fast Forward samples

Use the same launch command and replace the value after `--message`.

| Sample | Launch ID | What to do and expect |
| --- | --- | --- |
| Liberty Mutual commission statement | `scenario_01` | Expand **Attachment preview**. Review and approve the proposed **15 policy lines** totaling **$2,442.69**. |
| October commission figures | `scenario_06` | Open the email. The figures are in the message body. The orb offers a commission statement with **5 policy lines**. |
| November closeout | `scenario_11` | Open the email and choose **Reconcile commissions** or **Review invoice** in the orb. The commission option opens a proposal for approval. The invoice option opens the linked invoice for review. |
| Harborline Three-Document Closeout | `scenario_12` | Open one named PDF. The orb stays quiet until a document is selected. Each commission PDF saves to its own statement, and the invoice PDF offers a purchase order comparison. |
| Damaged Blender Refund Handoff | `scenario_13` | Expand **Attachment preview**, then click **Open refund request**. After verifying order **58291** and the **$86.39** receipt, the orb offers two draft options. The selected draft stays in the orb, and the refund remains **New**. |
| Marketing brochure and renewal notice | `scenario_08` or `scenario_09` | Expand **Attachment preview**. The orb stays quiet. |

## Run the ERP on its own

To try the same workspace with in-page approvals, launch without `--fast-forward`:

```sh
python -B final/sop-matcher/local_demo.py
```

See the [Marble Corp. ERP guide](final/sop-matcher/README.md#manual-walkthrough-for-all-ten-emails)
for the ten manual inbox walkthroughs.

### Verification

```sh
python -B -m unittest discover -s final/sop-matcher/agent
python -B final/sop-matcher/langfuse_eval/run_eval.py --offline
python -B final/sop-matcher/local_demo.py --replay
python -B final/sop-matcher/local_demo.py --replay-fast-forward
```

## Other prototypes

- [Fast Forward](fast%20forward/README.md) contains the invoice desk and
  catalog companion demos.
- [Encore](encore/README.md) contains a decision engine and browser companion
  for finance desk handovers and the WONDERBREAD catalog workflow.
