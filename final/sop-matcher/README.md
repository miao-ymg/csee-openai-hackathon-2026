# Marble Corp. ERP

This local practice ERP links a shared inbox with commission reconciliation,
accounts payable and refund requests. The offline matcher uses the synthetic
email and attachment evidence to offer a commission plan, ask a question or
stay quiet.

## Start the workspace

Use Python 3.10 or later and an installed copy of Google Chrome. Run the
following commands from the repository root.

```sh
python3 -m pip install pypdf playwright
python3 -B final/sop-matcher/local_demo.py
```

The launcher opens My Work in a fresh Chrome session. Records share a local
server for the duration of the run. Reloading a page reads the saved revision.
Restarting the launcher reseeds the practice data.

## Use the Fast Forward companion

On macOS, install the Fast Forward dependencies from the repository root and
launch the same practice workspace with the native orb.

```sh
npm ci --prefix 'fast forward'
python3 -B final/sop-matcher/local_demo.py --fast-forward
```

In the Chrome window opened by the launcher, open a message and expand
**Attachment preview** to read the PDF inline. For figures in the email body,
opening the message is enough. The orb shows the source evidence and the
proposed statement total. Use **Review rows**, **Edit rows**, or
**Take over task** in the orb. The down chevron collapses the panel.
The workspace records the save and verifies the revision and policy lines in
a fresh view. The renewal notice and brochure stay quiet.

Use `--message scenario_11` to start on **November closeout — two items ready**.
The orb offers **Reconcile commissions** and **Review invoice**. The first opens
the proposed policy rows for approval. The second opens the linked invoice for
review. Use `--message scenario_06` for the inline October statement alone.

Use `--message scenario_12` for **Harborline Three-Document Closeout**. Expand
one named attachment to get an offer for that document. Each commission PDF
saves to a separate statement. The invoice is compared with a synthetic
purchase order on its Accounts Payable record.

Use `--message scenario_13` for **Damaged Blender Refund Handoff**. Expand the
receipt preview, then select **Open refund request**. After checking the order
and amount, the orb asks which draft to prepare. The draft stays in the orb
for review and the refund record remains **New**.

Open the source email for **INV-88213** or **RF-58291** to see a handoff to the
linked Accounts Payable or Refund Requests record. The companion opens the
record for the operator to review. The companion session keeps approvals in
the orb. The standard Cedarbridge launcher offers its in-page approval flow.

Run `python3 -B final/sop-matcher/local_demo.py --replay-fast-forward` to replay
the companion’s offers, browser actions and verification checks headlessly.

## Workspace routes

| Workspace | Route | What to try |
|---|---|---|
| My Work | `/` | Open the unread mail, draft statement or exception queue. |
| Mail | `/mail` | Search by subject or sender, change read status, preview a PDF, or open a linked record. |
| Commission Reconciliation | `/finance/reconciliation` | Filter by carrier, period or status, then open a statement. |
| Accounts Payable | `/finance/payables` | Browse the invoice queue, open `INV-88213`, and follow its source email. |
| Refund Requests | `/service/refunds` | Browse the refund queue, open `RF-58291`, and follow its source email. |

For **manual entry**, open **November 2026 Commission Statement** in Mail,
choose **Open reconciliation**, and go to **Policy Lines**. Edit a row or use
**CSV import**, then choose **Save statement**. Reload to check the saved
values. **Activity** records the operator's save and **Source Email** takes
you back to the original message.

### Manual walkthrough for all ten emails

Start in **Mail** and search for the subject shown below. For every commission
statement, use **Open reconciliation → Policy Lines → Save statement**.
Check the source first, correct any values in the table, and reload after
saving. **Activity** should show **Saved by Operator**.

| Case | Search for this subject | What to do by hand |
|---|---|---|
| 01 | November 2026 Commission Statement | Expand **Attachment preview**. Check the 15 rows and **$2,442.69** total, then save `LM-2026-11-184`. |
| 02 | Invoice INV-88213 for PO-55210 | Click **Open invoice**. Check the supplier, PO `PO-55210`, and **$2,495.36**. This demo's invoice workflow ends at review. |
| 03 | Refund request - broken blender | Click **Open refund request**. Check order `58291`, the damage reason, and **$86.39**. This demo's refund workflow ends at review. |
| 04 | Agency production and commission summary | Compare the PDF with the 12 rows and **$2,052.53** total in `PP-113026-CB`, then save. |
| 05 | comission report attached | Read the uneven PDF one row at a time. Check 8 rows and **$1,008.32** in `STM-2026-11`, then save. |
| 06 | Oct commission figures | Use the 5 rows in the email body and check **$562.75** in `HI-2026-10`. Leave the missing premium and rate fields blank. Save and confirm the status remains **Needs review**. |
| 07 | Producer compensation ledger export | Match the ledger columns to the policy table. Check 9 rows and **$1,453.76** in `NG-2026-11`, then save. |
| 08 | New Partner Rewards Program | Preview the brochure to identify it as marketing, then move to the next email. |
| 09 | Policy Renewal Notice | Preview the notice and check that the amount is a renewal premium for one policy. Return to the inbox after reviewing it. |
| 10 | Reminder: Submit your timesheet | Read the HR reminder and move to the next email. |

For **assisted entry**, open an unsaved statement email, such as **Agency
production and commission summary | Nov 2026**. Review the proposed rows
in Mail, then choose **Accept**, **Edit** and confirm, or **Reject**. Playwright
uses the same import and save controls as an operator, then checks the
revision and policy rows in a freshly opened statement. A concurrent change
stops the save. The orb handles the two-choice closeout example.

Run the browser checks headlessly from the repository root.

```sh
python3 -B final/sop-matcher/local_demo.py --replay
```

The replay covers reaching the tenth unread email after a refresh, scrolling
through expanded mail on desktop and narrow screens, cross-module navigation,
retained list filters and selection, manual and assisted edits, rejection,
stale approval and a save acknowledgement without a persisted revision. The
demo and browser replay use the offline matcher without API or observability
credentials.

## Run the offline regression replay

Run the matcher checks from the repository root after installing the PDF reader.

```sh
python3 -m pip install pypdf
python3 -B final/sop-matcher/langfuse_eval/run_eval.py --offline
python3 -B -m unittest discover -s final/sop-matcher/agent
```

Offline replay applies deterministic evidence rules to the actual fixture emails
and PDFs. Both policies receive the same candidates. The evaluator reads expected
labels from the [scenario manifest](../synthetic_data/manifest.json).
The renewal (`scenario_09`) stays quiet and the closeout email (`scenario_11`)
triggers a choice. The replay exits with an error if SOP recognition or
intervention disagrees with the manifest.

## Optional hosted matcher comparison

Set `OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in your
environment. Set `MATCHER_MODEL` or `LANGFUSE_BASE_URL` if you use a different
model or Langfuse deployment.

```sh
python3 -m pip install -r final/sop-matcher/requirements.txt
python3 -B final/sop-matcher/langfuse_eval/run_eval.py
```

This runs the naive prompt and legacy policy against the updated prompt and
policy. Both runs use the same cases and model. Metrics cover SOP recognition,
intervention decisions, false offers, missed offers and false asks. The offline
comparison isolates the policy, while the hosted experiment measures the
combined prompt and policy change.

## Decision contract

- `offer` carries a matched SOP and a concrete plan. A clear candidate without a
  usable plan stays quiet.
- `ask` carries two plausible SOP candidates. The orb shows choices once both
  resolve to distinct actions available in the active Cedarbridge message.
- `quiet` leaves the orb collapsed when the available evidence supports no action.
- `recognized_sop` can identify a clear candidate even when the policy withholds
  an offer. Scores are internal signals. The evaluator reads its reference labels
  separately from the input given to the matcher.

## Send a new commission PDF through Fast Forward

Install `requirements.txt` and use the macOS orb with Chrome.

```sh
python3 -B final/sop-matcher/local_demo.py --fast-forward \
  --statement-pdf /path/to/statement.pdf \
  --workbook /path/to/sandbox-ledger.xlsx \
  --env-file /path/to/.env
```

Open **Attachment preview**, review the policy lines in the orb, and choose
**Save statement**. The worksheet starts blank when the workbook path is new.
Fast Forward uses Cedarbridge's CSV import and Save controls, then reopens the
ERP record and the XLSX to compare the saved rows to the approval. Use a fresh
workbook path to run the same statement again.

The parser accepts text-based PDF tables with policy ID, policyholder, premium,
rate and commission, plus a printed commission total that matches the extracted
rows. The sandbox worksheet has eight available policy rows. The Langfuse
trace includes the evidence pages, SOP branch, approval, save and verification.
If credentials are already exported, omit `--env-file`.

For a headless replay use `--replay-workbook` instead of `--fast-forward`
and add `--expected-workbook /path/to/expected.json`. The JSON contains
`rows` in policy, policyholder, premium, rate, commission order and a
`total` such as `"$1,810.65"`. The replay includes an acknowledged save
whose rows never reached the workbook.
