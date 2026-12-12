# Fast Forward

## Cedarbridge ERP

Launch with `python3 -B data/sop-matcher/local_demo.py --fast-forward` from the
repository root to use the native orb in Cedarbridge. See the [Cedarbridge ERP
guide](../data/sop-matcher/README.md#use-the-fast-forward-companion) for setup
and replay commands.

## Commission Desk

Start the demo server and choose **Open commission desk** in the [Fast Forward launcher](http://127.0.0.1:8765/companion/index.html). Open the Smalltown Mutual email and its attachment. Fast Forward highlights the evidence and previews eight rows in the commission ledger. Select **Stage rows**, then use **Review ERP import** after the companion hands control back. The ledger persists in the current tab.

The sample picker also includes commission figures in an email and a brochure. **Reset** clears the selected sample. With the demo server running, run `npm run replay:commission` to check the flows and the approval guard.

## Sam’s sample site

Start the demo server from the `fast forward` directory, then choose **Open Sam’s sample site** in the [Fast Forward launcher](http://127.0.0.1:8765/companion/index.html). This opens the sibling `webapp-mockup` site in Chromium with the floating macOS companion.

1. Scroll to **Product Reviews**. After a short pause, Fast Forward offers the grounded WB:544 excerpts from the actual review table.
2. Choose **Preview edit** to read the exact addition. Scroll back to **Short Description** to see it in place.
3. Choose **Fast forward**. Playwright moves to the editor, types the addition, and clicks the site's Save button. The sample stores the description in the demo browser, and Fast Forward checks the saved text in a fresh tab before showing a verified receipt.

Close the demo browser and relaunch the sample to start over. Run `npm run replay:wb544:sam` against the local demo server to check a successful save, a stale approval, and a save toast that did not persist anything. This sample workflow uses the existing WB:544 rules and runs without a model key.

## Catalog Desk

Open the [Fast Forward launcher](http://127.0.0.1:8765/companion/index.html) and choose **Open Catalog Desk**. A small icon floats near the bottom of the screen over Catalog Desk. You can also launch it with `npm run companion:wb544` while the demo server is running.

1. Choose **Open listing** on the **Add review highlights** work item.
2. Expand **Product reviews**. The suggestion names the product and shows the steps Fast Forward will take. The visible portion of the addition appears in gray inside **Short Description**. Choose **Preview edit** to read the full text or **×** to dismiss.
3. Choose **Fast forward** in the floating panel. The gray preview clears and a blue companion pointer moves to **Short Description** before Playwright types the addition. Watch the pointer click **Save description** and **View saved listing**. After readback, the receipt shows the number of quotes added and the time from approval to verification.
4. Choose **Reset catalog demo** to replay in the same tab.

The [WB:544 SOP tree](dataset_research/fast_forward_wonderbread/sop_tree.json) drives the decision path with fixed rules. Try opening the listing directly from **Products** before opening the work item. The icon stays collapsed while you browse. The companion panel and gray preview are separate macOS windows. The preview follows the visible field and lets clicks through to the page. The work item and starting short description are demo fixtures. [Wonderbread source](https://zenodo.org/records/14094162)

Run the demo and replay suite from the `fast forward` directory. The floating window builds with the macOS command-line tools.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
npm ci
npx playwright install chromium
.venv/bin/python scripts/serve_demo.py
```

In another terminal, from the same directory, run `npm run replay:wb544` to exercise the same Playwright driver across all nine cases.

### Langfuse

Copy `.env.example` to `.env` and fill in the API key pair and base URL from your Langfuse project. The server reads it on its next trace. The browser sends the workflow evidence to the loopback server and the Python SDK sends the traces and scores to Langfuse. Local runs work without keys. Use `--local-only` to explicitly keep a run local.

- Search for **wb544-fast-forward** in Langfuse. One trace contains the completed SOP branch, with separate observations for the quote lookup, approval recheck, native save and read-back. The **apply_ui** observation identifies the driver and its browser actions.
- Open **load_reviews** to see review IDs, the approved excerpts and the Wonderbread recording and timestamp. Only the public fixture excerpts are exported. The approved and persisted descriptions are compared using SHA-256 digests.
- Use the **approval_guard**, **quotes_grounded** and **saved_edit_matches** scores on live runs. The latter applies to save attempts. Replays also attach **replay_pass** from independent browser assertions and attach all nine cases to one Langfuse session.
- The replay command prints each branch's terminal node and writes `.langfuse/wb544-replay.json`. The collector also saves full sanitized traces in `.langfuse/wb544-traces.jsonl`. A trace URL appears when the SDK submits to a configured Langfuse project.

For the one-minute walkthrough, show the gray preview, choose **Fast forward**, then open the trace from the verified receipt and show the three review sources. Finish on **banner-with-missing-quotes** from the replay session. Its **verify_saved** observation shows that Save was acknowledged, the digests differ, and `saved_edit_matches` is 0. Its `replay_pass` is 1 because the agent correctly flagged the mismatch. [Langfuse tracing best practices](https://langfuse.com/docs/observability/best-practices) · [SDK scores](https://langfuse.com/docs/evaluation/evaluation-methods/scores-via-sdk)

## Invoice Desk

Open [Invoice Desk](invoice-desk/index.html) in a browser. The practice desk runs locally with fictional data.

1. Select **Bramble Audio** and choose **Read latest reply**.
2. Expand **Customer reply · Payment ledger** to inspect the transfer match, selected workflow branch and proposed steps.
3. Choose **Fast forward** to record the matched payment. The invoice shows the verified result and an activity entry.

Choose **Reset invoice** beside the status, then choose **Read latest reply** to replay the same invoice in the same tab.

**Fern Workshop** offers to schedule a follow-up from the payment date in the reply. **Alder Studio** offers to save a draft asking for a date. **Larkspur Print Co.** has a conditional promise, so the desk stays quiet.

The prototype compiles semantic action sequences into a branching workflow. Its input is labeled walkthrough events. Two sequences are derived from Marble’s synthetic practice rollouts and the ledger route follows the local practice form. The browser reads the current invoice and reply, checks the simulated ledger when needed, and fills and submits the existing controls after approval. Drafts are saved locally.

Run the workflow checks with `node --test`. [Marble practice rollouts](https://github.com/marble-company/make-it-hackathon/tree/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up)
