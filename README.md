<div align="center">

<img src="docs/showcase/openai-csee.png" alt="OpenAI x CSEE" height="56">

# Team Con-Fusion · Make It Hackathon

This repository contains Team Con-Fusion’s browser-based task autocomplete
prototypes for [Marble’s Make It Hackathon](https://github.com/marble-company/make-it-hackathon).

[Langfuse project](https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d)

### Autocomplete the task, not just the sentence

A companion that watches the last minute of a finance clerk's work, works out which documented process they are in among look-alikes, and offers to finish it. **Tab** hands the whole plan over, **Esc** stops it, and when two processes fit it asks instead of guessing.

CSEE x OpenAI Hackathon, Munich, December 2026 · Marble Cognition track and Langfuse bonus

![Marble track](https://img.shields.io/badge/Marble-Cognition%20track-1f2937?style=flat-square)
![Langfuse](https://img.shields.io/badge/Langfuse-traces%20%C2%B7%20datasets%20%C2%B7%20experiments-e11d48?style=flat-square)
![OpenAI](https://img.shields.io/badge/judge-OpenAI%20log--probabilities-111111?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.12%2B%20%C2%B7%20uv%20%C2%B7%20Playwright-3776ab?style=flat-square)

<img src="docs/showcase/agent-handover.gif" alt="The companion offers a plan when the statement opens, the clerk presses Tab, and it types the eight rows into the ERP and reads them back" width="880">

<sub>The clerk opens a late commission report. Encore reads the PDF, offers one plan, and after a single Tab enters all eight rows through the ERP's own screens, then reloads and checks them.</sub>

</div>

## The two videos

#### Marble track demo · 5:14

The problem, the clerk by hand, Encore on the same email, how it decides when to step in, and how it got better.

https://github.com/user-attachments/assets/1813f335-18e1-44ed-a23a-f111421cda3d

#### Langfuse bonus · 69 s

A problem we did not know we had, found in the traces, fixed, and measured.

https://github.com/user-attachments/assets/5392ad73-4792-4293-aaa0-bef84b68d2e1

<sub>The players stream a 720p copy. The 1080p originals are in the repository: [5-minute demo](encore/out/video5/final.mp4) and [Langfuse video](encore/out/langfuse_video/final.mp4).</sub>

## The problem

A finance desk at an insurance broker runs six processes that look alike from the outside: reconciling a carrier's commission statement, paying a premium invoice, handling a commission clawback, disputing a commission, onboarding a carrier, and answering a carrier's question. The same email ("October documents, see attached") can start any of them. Autocompleting a sentence is easy. Autocompleting the task means knowing **which** task, knowing **when** the evidence is strong enough to step in, and staying out of the way the rest of the time.

<table>
<tr>
<th width="50%">By hand</th>
<th width="50%">With Encore</th>
</tr>
<tr>
<td><img src="docs/showcase/by-hand.gif" alt="The clerk types eight policy lines into the ERP by hand while a counter tracks clicks, keystrokes and time"></td>
<td><img src="docs/showcase/agent-handover.gif" alt="Encore enters the same eight lines after one Tab"></td>
</tr>
<tr>
<td align="center"><b>45 clicks · 275 keystrokes · 2 min 1 s</b><br><sub>for one statement of eight lines</sub></td>
<td align="center"><b>1 Tab · 32 s</b><br><sub>44 clicks and fields done by the agent, read back line by line</sub></td>
</tr>
</table>

## How it decides

At every click Encore looks only at what a colleague looking over the clerk's shoulder would see: the open email, the open attachment and the last minute of actions. It then asks the model three questions and reads the answers as probabilities from the token log-probabilities, not from a number the model writes.

```mermaid
flowchart LR
    A["Clerk clicks<br/>mail · sheet · ERP"] --> B["Last minute on screen<br/>email, attachment, recent actions"]
    B --> Q1["Which process is it?<br/>six look-alikes"]
    B --> Q2["Is it clear yet?<br/>yes / no gate"]
    B --> Q3["Which column holds<br/>which value?"]
    Q1 --> P{"Policy"}
    Q2 --> P
    Q3 --> P
    P -->|"one process clear,<br/>every value read"| O["Offer one plan<br/>Tab hands over · Esc stops"]
    P -->|"two processes fit"| K["Ask one question"]
    P -->|"not enough evidence"| S["Stay quiet"]
    O --> X["Run it through the ERP's own screens<br/>reload and verify line by line"]
```

| Question | Why it matters | How it is answered |
|---|---|---|
| **Which process?** | The same email can start different work | A choice over the six documented processes, asked twice with the options reversed and averaged, pooled with how often each process followed this click in past runs |
| **Is it clear yet?** | Stepping in too early is worse than not at all | A yes/no gate; Encore only offers above 90 %, a threshold fitted on separate cases |
| **Which column holds which value?** | A plan with one wrong field is a wrong plan | A choice over the file's columns including "none of these"; if the model is sure, it takes a second look with that column hidden and asks the clerk when another column fits as well |

When two processes stay close, it asks one question instead of guessing:

<div align="center">
<img src="docs/showcase/asks-instead.gif" alt="A renewal notice looks a little like a statement: Encore stays quiet, then asks one question" width="820">
</div>

## Results

Every number below comes from a scored run that is saved in the repository; the method and the full tables are in [encore/README.md](encore/README.md) and [encore/docs](encore/docs).

<div align="center">
<img src="docs/showcase/chart-process.png" alt="Share of moments where the right process is named: keyword baseline 96, 69 and 57 percent; Encore 99, 100 and 97 percent" width="860">
</div>

The harder the cases get, the further a keyword matcher falls behind. On cases written with new carriers and look-alike subjects it names the right process 69 % of the time; Encore stays at 100 %. On 20 hard cases that were sealed before development finished and scored once, it is 57 % against 97 %.

| Test | What it shows | Result |
|---|---|---|
| 24 fresh cases, settings frozen | Handovers on cases nobody tuned on | 16 right, 0 wrong, 2 missed of 18 (keyword baseline: 7 right) |
| 20 sealed hard cases, scored once | Whether the improvements carry over | right handovers 8 → 10, wrong ones 7 → 5 |
| 110 scenarios written by a teammate | Someone else's cases | right process 79 of 79, silent on all 16 "nothing to do" emails |
| The held-back half of those 110 | The live desk path on unfamiliar files | right offers 0 → 32, wrong offers 0 |
| Confidence on the same 110 | Is the stated confidence honest? | calibration error 0.08, AUROC 0.94 for clear against unclear cases |
| 40 hand-reworded emails | Robustness to wording | 34 right against 28 for hand-written rules; all 4 refusals ("we will not issue a refund") understood, rules 0 of 4 |

## Langfuse made it better, not just measured it

<div align="center">
<img src="docs/showcase/langfuse-story.gif" alt="A Langfuse trace where the process is right at 1.00 but the gate says not clear at 0.03, then wrong moments drop from 32 to 5" width="860">
</div>

1. **We did not know there was a problem.** The companion named the right process 99 times in 100, yet sometimes it sat silent while the clerk did the work by hand.
2. **Langfuse showed where.** Filtering the traces to wrong moments, 31 of 32 looked the same: the right process at 1.00 and the gate saying "not clear" at 0.03. It knew, and never said so.
3. **The traces showed why.** Every "no" came while the clerk had only opened the file. Our question asked "has the clerk started?" instead of "is it clear which process?".
4. **We fixed it and measured it.** A gate wording written from those traces, stored as version 5 of a Langfuse prompt with the `production` label, cut wrong moments from 32 to 5. The same loop then caught a column read 99.9 % sure but wrong (gross instead of net), which the second look fixed, and evaluation rejected two changes that only looked better.

<div align="center">
<img src="docs/showcase/chart-sealed.png" alt="On 20 sealed cases: right handovers 3 for the keyword baseline, 8 before the loop, 10 after; wrong handovers 8, 7 and 5" width="860">
</div>

| Langfuse feature | What we used it for |
|---|---|
| Tracing, sessions and tags | One trace per click with exactly what the model saw; a session per case to replay it click by click; tags for prompt version, data split and run |
| Generations | Model, tokens and latency of every question; the column second look costs about 1.4 s |
| Scores | Right or wrong for process, gate and outcome on every trace, so failures are one filter away |
| Datasets and experiments | `desk-moments` (429 moments) and `elsa-scenarios` (110); 12 experiment runs compared side by side |
| Prompt management | The gate question in six versions; the matcher loads whichever one carries `production` |
| API | An agent pulled the wrong moments through the API to group failures before each fix |

The full log of every loop, with what Langfuse showed, the idea, the change and the before and after, is in [encore/docs/improvement_log.md](encore/docs/improvement_log.md).

## Honest limits

- Five wrong handovers remain on the sealed set, mostly when a covering letter is opened before the real file.
- Reading log-probabilities is not more honest than asking the model to write a confidence number: on the same cases and the same model the two came out level. Both are close to how often the model is right.
- Scanned PDFs get no offer; the clerk is asked instead.
- The judge was built for TypeSafe's Jev. No Jev key was available during the hackathon, so every model number here comes from the OpenAI stand-in behind the same interface.

## What is in this repository

| Folder | What it is | Mainly by |
|---|---|---|
| [`encore/`](encore) | The decision core: state, judge, pooling, policy, executor with read-back, evaluation, Langfuse loop, videos | Ruiyao Jiang |
| [`fast forward/`](fast%20forward) | Fast Forward, the native macOS orb that shows the offer and drives the browser | Elhassan Ould El Moustapha |
| [`data/sop-matcher/`](data/sop-matcher) | Cedarbridge, the practice ERP with a shared inbox, reconciliation, payables and refunds | MaxEntGirl |
| [`data/synthetic_data/`](data/synthetic_data) | 110 labelled email scenarios with expected process and confidence tier | Elsa Fernanda |
| [`final/`](final) | The merged build: the Marble Corp. workspace with the Fast Forward flows | Elsa Fernanda, Elhassan Ould El Moustapha |
| [`webapp-mockup/`](webapp-mockup) | A catalog site for the second task (quote a review in a product description) | Sam Miao |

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

## Run Encore

Encore runs offline with a keyword judge; an OpenAI key and Langfuse keys switch on the model judge and tracing.

```sh
cd encore
uv sync
uv run playwright install chromium
cp .env.example .env                          # optional: OPENAI_API_KEY, LANGFUSE_* keys
uv run pytest -q
uv run encore match --judge stub --split fresh   # score the fresh cases with the keyword judge
uv run encore cedarbridge --judge stub           # a browser window on the practice ERP, companion attached
```

The Fast Forward orb and the ERP have their own instructions above: [Run the Fast Forward demo](#run-the-fast-forward-demo) and [Run the ERP on its own](#run-the-erp-on-its-own).

## Team Con-Fusion

Ruiyao Jiang · Elhassan Ould El Moustapha · Elsa Fernanda · MaxEntGirl · Sam Miao

Built at the CSEE x OpenAI Hackathon in Munich for Marble's track "Autocomplete the task, not just the sentence", with observability and evaluation in [Langfuse](https://langfuse.com).
