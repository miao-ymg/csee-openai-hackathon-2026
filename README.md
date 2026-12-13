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
[![Langfuse](https://img.shields.io/badge/Langfuse-traces%20%C2%B7%20datasets%20%C2%B7%20experiments-e11d48?style=flat-square)](https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d)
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
| 40 hand-reworded emails | Robustness to wording | 34 right against 28 for hand-written rules; all 4 refusals ("we will not issue a refund") understood, rules 0 of 4 |

## Can you trust its confidence?

Encore acts on a number, so the number has to mean something. An offer threshold of 0.9 is only a promise if "0.9" is right about nine times in ten on cases nobody picked for the demo, and if it drops when the evidence does. We treated the confidence as a claim to be tested, and fixed how we would test it before looking at the answers.

### How the tests were set up

**The confidence is measured, then scored like a forecast.** Each probability comes from the model's token log-probabilities over the options, asked twice with the options reversed so their order cannot tilt it. We score it with calibration error (does 0.9 mean 90 %?), Brier score, AUROC (are clear cases ranked above unclear ones?) and reliability curves, with 95 % bootstrap intervals over cases. Accuracy alone cannot tell a lucky guess from a justified one.

**A wrong handover counts for more than a missed one.** A wrong one types the wrong rows into the ERP; a missed one costs the clerk a couple of minutes. Results are counted as right, wrong and missed handovers, and the thresholds were fitted with one wrong offer costing as much as three right ones save.

**Each test set is harder, and less seen, than the one before.**

| Set | What it is | How it was used |
|---|---|---|
| tune, 13 cases | our first cases | the only place thresholds are fitted |
| dev, 8 cases | cases like the first | we read its failures while rewording the gate, so it no longer counts as held out |
| fresh, 24 cases | new carriers, look-alike subjects and distractor emails, written after the wording was frozen | scored once |
| sealed, 20 cases | keyword traps, near-synonym columns, covering letters opened first; written by a separate writer before the improvement loop, traces never sent to Langfuse | scored once per configuration |
| 110 scenarios | written by a teammate who did not build the matcher, each tagged with the confidence a person would expect: high, ambiguous or none | scored once with frozen settings |

**Unseen data gets the last word.** A lower gate threshold of 0.6 looked better on the tuning cases. On the sealed set it gave 9 right and 7 wrong handovers against 10 and 5 for 0.9, so we dropped it. When the live desk path made no offers at all on the 110 scenarios, we committed an odd/even split first, fixed things on the odd half only, and scored the even half once.

**Every result sits next to something that could beat it:** the keyword baseline, constant confidences, the team's hand-written rules, and the team's other matcher, which asks the model to write its confidence down as a number. One constant shows why a single metric is not enough: always saying 0.72 gets a perfect calibration error on the 110 scenarios and ranks nothing (AUROC 0.50). So calibration error never appears here without a ranking measure next to it.

### What came out

<div align="center">
<img src="docs/showcase/chart-tiers.png" alt="Encore's confidence on 110 scenarios by expected tier: 69 of 79 clear cases above 0.9, 4 of 15 ambiguous, 0 of 16 with nothing to do" width="860">
</div>

On the 110 scenarios that none of our tuning had seen, the confidence lands where it should. 69 of the 79 clear cases are above the 0.9 line, 4 of the 15 ambiguous ones, and none of the 16 emails with nothing to do. Above the line it named the right process 69 times out of 73.

<div align="center">
<img src="docs/showcase/chart-calibration.png" alt="Gate calibration error on tune, dev and fresh: keyword baseline 0.391, 0.279, 0.407; first wording 0.240, 0.149, 0.312; wording written from the traces 0.030, 0.015, 0.032" width="860">
</div>

The yes/no gate ("is it clear which process?") was badly calibrated at first: it said no on moments that were already clear. The wording we rewrote after reading those moments in the traces cut its calibration error from 0.31 to 0.03 on the 24 fresh cases, which were written after that wording was frozen.

| Question | How it was tested | Result |
|---|---|---|
| Does 0.9 mean about 90 %? | The gate on 24 fresh cases, scored once | calibration error 0.032 (first wording 0.312, keyword baseline 0.407) |
| Does it rank cases someone else wrote? | 110 scenarios, settings frozen, scored once | AUROC 0.94 [0.88, 0.98], calibration error 0.08 [0.05, 0.14]; keyword baseline 0.90 and 0.20 |
| Does it stay out when there is nothing to do? | The 16 "none" scenarios | quiet on all 16 |
| Does a threshold tuned on easy cases hold up? | Gate 0.6 against 0.9 on the sealed set | 0.6 dropped: 9 right / 7 wrong against 10 / 5 |
| Was the live-path fix real? | Fixed on the odd half, the even half scored once | right offers 0 → 32, wrong offers 0, quiet on 16 of 16 "none" |
| Are log-probabilities more honest than a written number? | Same model, same 121 sealed moments, only the source of the confidence changed | level: 117 and 118 right, calibration error 0.02 for both, so we claim neither is better |

The same tests show where the confidence should not be trusted yet. The log-probabilities saturate (63 of the 79 clear cases sit at exactly 1.000, so a threshold cannot rank inside that group), 4 ambiguous cases still got offers, and refund emails come in under-confident because the judge is told it works on an insurance finance desk. The full analysis is in [encore/docs/calibration.md](encore/docs/calibration.md).

### Why we spent so much of the hackathon here

It is easy to put "95 % confident" next to an answer in a demo, and on a hand-picked example it will look right. That number tells a reviewer nothing until it has been checked on cases nobody chose, written by someone else, with the settings fixed before anyone saw the answers. We put a large part of our time into that checking instead of into bigger headline numbers, and it changed what we built: it threw out a threshold we liked, it found why the companion stayed silent on a whole data set, and it stopped us from claiming that our way of reading confidence beats the simpler one. Every number in this README has a saved run in the repository behind it and was scored the way it is described here.

## Langfuse made it better, not just measured it

<div align="center">
<img src="docs/showcase/langfuse-story.gif" alt="A Langfuse trace where the process is right at 1.00 but the gate says not clear at 0.03, then wrong moments drop from 32 to 5" width="860">
</div>

1. **We did not know there was a problem.** The companion named the right process 99 times in 100, yet sometimes it sat silent while the clerk did the work by hand.
2. **Langfuse showed where.** Filtering the traces to wrong moments, 31 of 32 looked the same: the right process at 1.00 and the gate saying "not clear" at 0.03. It knew, and never said so.
3. **The traces showed why.** Every "no" came while the clerk had only opened the file. Our question asked "has the clerk started?" instead of "is it clear which process?".
4. **We fixed it and measured it.** A gate wording written from those traces, stored as version 5 of a Langfuse prompt with the `production` label, cut wrong moments from 32 to 5. The same loop then caught a column read 99.9 % sure but wrong (gross instead of net), which the second look fixed, and evaluation rejected two changes that only looked better.

#### See one of these moments for yourself

This trace is public, so it opens without a Langfuse login. It is the Northwind Mutual October commission statement at the clerk's third click: the CSV is open and Sheets is in front, so everything needed to step in is on screen. Under the first gate wording this exact moment was one of the 32 wrong ones.

<div align="center">
<a href="https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d/traces/1adc75a0a9b3a00031f05db98689682f"><img src="docs/showcase/langfuse-trace.jpg" alt="The public Langfuse trace of the Northwind Mutual moment: scores live_outcome offer, p_working 1.00, correct True, and the gate answer working yes 1. Click to open it." width="860"></a>
</div>

| The same moment | Which process? | Clear enough to step in? | What the companion did | Scored |
|---|---|---|---|---|
| First gate wording | commission reconciliation, 1.00 | 0.02 | stayed silent | wrong |
| Final configuration, [the public trace](https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d/traces/1adc75a0a9b3a00031f05db98689682f) | commission reconciliation, 1.00 | 1.00 | offered the plan | right |

What to look at in the trace: **Input** is exactly what the model saw (the email, the open file and its columns, the last three clicks). **Output** holds the probabilities, where `working` is the gate and the `col:` and `col2:` rows are the column questions and their second look. The `judge.ask` generations underneath are the single model calls with their latency. The scores along the top (`p_working`, `correct`, `live_outcome`) are what we filtered on to find the wrong moments, and the tags record that it ran with version 5 of the `gate-question` prompt in the final run.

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

All of it lives in our Langfuse project: the traces, both datasets, every experiment run and each version of the gate prompt.

<div align="center">
<a href="https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d"><img src="docs/showcase/langfuse-project.jpg" alt="Our Langfuse project home: 10.95K traces, datasets of 429 moments and 110 scenarios, 12 experiment runs, gate prompt v1 to v6. Click to open it in Langfuse." width="860"></a>
<br><sub>Click to open <a href="https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d">the project in Langfuse</a>. Langfuse asks for a login with access to the project; the trace above opens for everyone.</sub>
</div>

The full log of every loop, with what Langfuse showed, the idea, the change and the before and after, is in [encore/docs/improvement_log.md](encore/docs/improvement_log.md).

## What is in this repository

| Folder | What it is |
|---|---|
| [`encore/`](encore) | The decision core: state, judge, pooling, policy, executor with read-back, evaluation, Langfuse loop, videos |
| [`fast forward/`](fast%20forward) | Fast Forward, the native macOS orb that shows the offer and drives the browser |
| [`data/sop-matcher/`](data/sop-matcher) | Cedarbridge, the practice ERP with a shared inbox, reconciliation, payables and refunds |
| [`data/synthetic_data/`](data/synthetic_data) | 110 labelled email scenarios with expected process and confidence tier |
| [`final/`](final) | The merged build: the Marble Corp. workspace with the Fast Forward flows |
| [`webapp-mockup/`](webapp-mockup) | A catalog site for the second task (quote a review in a product description) |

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

[Elsa Fernanda](https://github.com/els-if-else) · [Ruiyao Jiang](https://github.com/Xtraordinaire9911) · [Sam Miao](https://github.com/miao-ymg) · [Elhassan Ould El Moustapha](https://github.com/elhould) · [Di Wu](https://github.com/MaxEntGirl)

Built at the CSEE x OpenAI Hackathon in Munich for Marble's track "Autocomplete the task, not just the sentence", with observability and evaluation in [Langfuse](https://langfuse.com).
