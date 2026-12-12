# Encore

The decision core of team Con-Fusion's task autocomplete companion, built for the Marble Cognition track of the CSEE x OpenAI Hackathon.

Encore watches the tab where someone is working. From the last minute of their actions and what is on screen, it works out which of the organisation's documented processes they have started and how sure it is. Once the evidence is enough, it shows the remaining steps as one plan. After one approval it carries all of them out with mouse and keyboard input in the page while the person watches, and it checks every step against what the page says.

It answers two questions the challenge asks: when is there enough confidence to match the work in progress to a known process, and how should the person hand that work over.

## The demo: a commission statement on a finance desk

A finance clerk at an insurance broker gets about fifty commission statements a month, each carrier in its own format. The routine is always the same: open the email and the statement, enter the rows into the Commission tracker, export the month as CSV, import it into the ERP, reply to the carrier, archive. Other emails in the same inbox look alike and start different processes: premium invoices to pay, cancellation notices, disputes, a new carrier's details, a question that only needs an answer.

`desk/` is a small mock of that desk (Mail, Sheets, ERP in one page) with invented data. In the main case the email says only "October documents, please find the monthly file attached".

1. **Inbox, then the email.** Nothing is shown. The email could belong to several processes, and the companion knows that it does not know.
2. **The clerk opens the attachment.** Its columns say what it is. As soon as the match clears the offer rule below, the plan appears as a side panel: the five steps left, which columns were read as which value, a check that the rows add up to the attachment's own total, the reply it will send, and which steps leave the desk.
3. **Tab.** One approval hands over the whole plan: 51 clicks and fields in the main case. The agent's cursor does the work in the page, the panel ticks the steps off, and each step counts as done only when the page confirms it ("Imported 6 rows · total commission 1,866.29").
4. **Esc** at any moment stops it where it is; the panel turns to "Stopped" and says how far the interrupted step got and what is left. If the clerk carries on by hand instead of handing over, the plan withdraws on the first keystroke and does not come back for that email.

The same vague subject with an invoice attached gets a different plan (schedule the payments in the ERP). A newsletter gets nothing.

```sh
uv run encore desk --case recon-vague-pdf          # do it yourself, in a browser window
uv run python scripts/record_desk.py               # record the four demo scenes
```

## How it matches

Code: [encore/matcher.py](encore/matcher.py), [encore/sop.py](encore/sop.py), [corpus/](corpus/).

- **The corpus is given.** `corpus/*.json` holds one file per documented process: when it applies, how often it was carried out, which values it needs from the work item, and its steps as plain UI actions. Adding a process is adding a file; nothing in the code names a process.
- **What the judge sees** is small on purpose: the open email, the open attachment (header lines, columns, first rows, total line) and the person's actions of the last minute.
- **Two questions per moment**, both answered as probabilities. The judge is built for [Jev](https://docs.typesafe.ai), TypeSafe AI's decision model. We had no Jev key this week, so every model number below comes from an OpenAI model (`gpt-6-luna`) whose answers are read from token log-probabilities; it stands in until there is a Jev key. "Which process is this?" is a choice over the corpus, pooled with the run counts as a prior: `p ∝ prior^a · judge^b`. "Do the open email and attachment identify exactly one documented process?" is a yes/no (gate wording v5), because a forced choice cannot say "none of these".
- **Then the columns.** For the matched process, one choice per value it needs: which column of this attachment holds it. Headers that past runs have seen give the prior; a header never seen before is the model's call, and a close call becomes one question to the person ("Which column is the commission?"). The column question can also answer "none of these columns"; then the person is asked instead of a guess being typed.
- **Everything else is code.** Dates, amounts, the sum check against the attachment's total line, how far the person already is, and the remaining steps are computed, not asked. The model never writes a value.
- **Known weaknesses of the model are handled in code.** It leans toward the first option listed, so each choice is asked twice with the order reversed and averaged.

## When it offers

A plan is offered only when all of this holds, with thresholds fitted on labelled traces:

- the yes/no clears `gate`, the top process clears `include` and leads the runner-up by a margin;
- every value the process needs was read from the attachment with confidence, or the person answered the one or two close calls (more than two and it stays quiet);
- every value a step will type (the month, the carrier, the rows) can be read off the screen; otherwise it stays quiet rather than type a blank;
- the remaining plan is worth an interruption: at least five clicks or fields. A process with two steps left is not offered at all.

Offering earlier hands over more of the work but risks offering the wrong process. The evaluation measures exactly that trade-off.

## Evaluation

```sh
uv run encore match --judge openai --build --fit                           # tune and dev
uv run encore match --judge openai --split fresh                           # fresh, frozen settings
python3 scripts/experiments.py                                             # figures and out/figures/summary.json
```

`--build` has a scripted clerk carry out every case in `desk/data/` on the real page, recorded through the same capture and state builder as the live loop. Each click is one judged moment. The report gives top-1, Brier score and log loss for the process question, the yes/no gate and the column questions, and per trace at which click the plan would have been offered, whether it was the right process with the right rows, how many questions it took and what share of the work it took over.

There are three splits:

- **tune**: 13 cases, 119 moments. The thresholds are fitted here and nowhere else.
- **dev**: 8 cases, 73 moments. These used to be called held-out. We read their failures while writing gate wording v5, so they no longer count as a clean test.
- **fresh**: 24 cases, 237 moments, written after v5 with new carriers, look-alike subjects, distractor emails and detours. They were scored once with settings frozen beforehand. This is the headline.

The same companion also runs, unchanged, on the team's Cedarbridge ERP with Elsa's scenarios; see [On the team's Cedarbridge ERP](#on-the-teams-cedarbridge-erp) below.

Full write-up: [docs/experiments.md](docs/experiments.md), [docs/robustness.md](docs/robustness.md), [docs/langfuse_findings.md](docs/langfuse_findings.md) and the short version in [docs/story.md](docs/story.md).

### Fresh cases: the headline

![Three splits](out/figures/headline_splits.png)

On the fresh cases the keyword baseline falls from 0.96 process top-1 on dev to 0.69, and hands over 7 of the 18 cases that should be handed over. The OpenAI judge stays at 1.00 and hands over 15 of 18 with wording v5 (Wilson 95% interval 0.61 to 0.94), 16 of 18 with v1. Its one wrong offer has the right process: on a statement with both gross and net earnings it read the commission from the gross column with p = 0.9995 when the answer was net. It should have asked. Three repeat runs of v5 on fresh gave 15, 16 and 15 right, each with the same one wrong offer. v1 and v5 cannot be told apart on handovers; v5 is better on the gate.

<!-- results:start -->
Handovers. When thresholds are fitted, a wrong offer costs as much as three right ones save.

| Judge | Split | Should hand over | Right | Wrong | Missed | Rightly quiet | Questions | Work handed over | Clicks and fields per handover |
|---|---|---|---|---|---|---|---|---|---|
| keyword baseline (no model) | fresh | 18 of 24 | 7 | 0 | 11 | 6 | 1 | 36% | 33.9 |
| OpenAI judge, gate wording v1 | fresh | 18 of 24 | 16 | 1 | 1 | 6 | 0 | 76% | 25.3 |
| OpenAI judge, gate wording v5 | fresh | 18 of 24 | 15 | 1 | 2 | 6 | 2 | 76% | 27.9 |
| keyword baseline (no model) | tune | 10 of 13 | 4 | 0 | 6 | 3 | 0 | 38% | 36.5 |
| keyword baseline (no model) | dev | 6 of 8 | 4 | 0 | 2 | 2 | 1 | 61% | 31.8 |
| OpenAI judge, gate wording v5 | tune | 10 of 13 | 9 | 0 | 1 | 3 | 0 | 83% | 29.2 |
| OpenAI judge, gate wording v5 | dev | 6 of 8 | 6 | 0 | 0 | 2 | 0 | 91% | 28.5 |

Probabilities, per judged moment. "Clear" is the yes/no gate (does what is on screen point to exactly one process?), scored at p ≥ 0.5.

| Judge | Split | Process top-1 | Process Brier | Clear | Column | Column, header never seen |
|---|---|---|---|---|---|---|
| keyword baseline (no model) | fresh | 0.69 | 0.454 | 0.50 | 0.99 | 0.69 |
| OpenAI judge, gate wording v1 | fresh | 1.00 | 0.002 | 0.70 | 0.99 | 0.90 |
| OpenAI judge, gate wording v5 | fresh | 1.00 | 0.001 | 0.97 | 0.99 | 0.90 |
| keyword baseline (no model) | tune | 0.89 | 0.196 | 0.50 | 1.00 | 0.67 |
| keyword baseline (no model) | dev | 0.96 | 0.142 | 0.73 | 1.00 | 0.69 |
| OpenAI judge, gate wording v5 | tune | 1.00 | 0.008 | 0.97 | 1.00 | 1.00 |
| OpenAI judge, gate wording v5 | dev | 0.99 | 0.023 | 1.00 | 1.00 | 1.00 |
<!-- results:end -->

### The sealed test

After all of the above, a separate writer made 20 harder cases (keyword traps, near-synonym columns, withdrawn emails, covering letters opened first, clerks who wander) before tonight's improvement loop started. Nobody ran the model on them until the loop was finished, and their traces never went to Langfuse. Each configuration was scored once; 13 of the 20 should be handed over.

| sealed | right / wrong / missed | rightly quiet of 7 | questions | process top-1 |
|---|---|---|---|---|
| keyword baseline | 3 / 8 / 6 | 3 | 4 | 0.57 |
| OpenAI judge before the loop (gate 0.9) | 8 / 7 / 0 | 5 | 0 | 0.92 |
| after loops 5 and 6, gate 0.9 (final) | 10 / 5 / 0 | 5 | 5 | 0.97 |
| plus the gate refit to 0.6 (rejected) | 9 / 7 / 0 | 4 | 6 | 0.97 |

The second look at columns and the clearer clawback and dispute descriptions carry over to unseen cases; the lower gate fitted on the easy tune cases does not, so the final configuration keeps 0.9. Five wrong offers remain, mostly a covering letter opened before the real file. The full history is in [docs/improvement_log.md](docs/improvement_log.md).

### Are the probabilities honest?

![Reliability](out/figures/reliability.png)

With wording v5 the gate's stated confidence sits close to how often it is right: expected calibration error 0.030 on tune, 0.015 on dev and 0.032 on fresh. With v1 it is 0.240, 0.149 and 0.312, and the baseline is worse still. Both are under-confident: they say no on moments that are already clear. Process answers sit almost all in the top bin, so their curve rests on few points.

### Is the confidence honest on cases someone else wrote?

![Confidence per tier](out/figures/calibration_tiers.png)

Elsa wrote 110 labelled scenarios on her own, each tagged with the confidence a person would expect: high (79), ambiguous (15) or none (16). We scored them once with frozen settings. Encore names the right process in 79 of 79, its confidence ranks the high cases above the rest with AUROC 0.94 (95% interval 0.88 to 0.98) and calibration error 0.08, and acting on that confidence alone gives the right outcome in 96 of 110, including silence on all 16 "none" cases. The keyword baseline gets ECE 0.20 and AUROC 0.90.

Two results do not flatter us. The team's own matcher, which asks the model to write a confidence number, did as well or better here (ECE 0.01, AUROC 1.00), though it picks among her 3 processes, not our 8, and its prompt was written alongside her data. So we ran the fair test: same model, same state, our six look-alike processes, the same fresh and sealed moments, and only the source of the confidence changed. Log-probabilities and a written number came out level (sealed: top-1 117 and 118 of 121, ECE 0.02 and 0.02, AUROC 0.99 for both). We cannot claim log-probabilities are more honest than a written number; what we can claim is that the confidence, either way, is close to how often it is right. And the full desk path at first made no offers on her scenarios at all. We split her set in two (odd numbers to fix on, even numbers held back), found the causes on the first half, and scored the second half once:

![Live path on Elsa's scenarios](out/figures/calibration_livepath_fix.png)

| held-back half, 39 high cases and 16 "none" | right offers | wrong offers | asks | quiet on high | quiet on "none" |
|---|---|---|---|---|---|
| before | 0 | 0 | 16 | 23 | 16 of 16 |
| after | 32 | 0 | 1 | 6 | 16 of 16 |

The cause was not the confidence and not her column names. Every question was about the agent column, which none of her files has, so the companion kept asking for a value that does not exist; that field is now optional and left empty when the judge is sure it is absent. Her invoice and refund processes also had no steps on our desk, and a table pasted into the email body was not read. Scanned PDFs still get no offer, which is right. The same code on our own cases: fresh 15 right, 1 wrong, 2 missed became 16, 0, 2, and sealed stayed at 10 right, 5 wrong. Details in [docs/calibration.md](docs/calibration.md).

### Reworded emails

![Robustness](out/figures/robustness.png)

We rewrote Elsa's 11 Cedarbridge scenarios into 40 versions by hand (paraphrases, number formats, typos, forwards, refusals). At the verdict step, where the process is chosen, the OpenAI judge got 34 of 40 right against 28 of 40 for the team's hand-written Cedarbridge rules. It read all 4 refusals such as "we will not issue a refund" correctly; the rules got 0 of 4 and offered to act on three of them. The full live path made no offer on any of these emails, so this compares the choice of process, not handovers.

### "None of these columns"

![None of these columns](out/figures/column_absent_tradeoff.png)

Scoring Elsa's scenarios through the full live path showed that three offers would have typed the policyholder's name into the Agent field. The column question now has a "none of these columns" answer. On the scenarios that turned 3 wrong fills into 0, at the cost of 3 more questions to the clerk (strict score 4 of 11 before and after, once those fills count as wrong). On our own desk it costs one extra question on tune and nothing on dev.

### Caveats

- The scripted clerk fixes the timing. It opens the email, then the attachment, and a plan cannot appear before the attachment is open, so "offered at click 2" and the share of work handed over are partly a property of the script. Hiding the clerk's clicks from the model changed nothing. Smart timing from behaviour is not shown yet.
- One wrong offer on fresh (gross vs net earnings, above), and one gate false yes at 1.00 on a look-alike subject that only the closed attachment stopped.
- At its operating threshold of 0.9 the v5 gate is only level with a rule that always says yes (0.92 against 0.93 on fresh). Its edge is saying no on the moments that are not clear: 16 of 17 on fresh.
- The numbers are small: 18 handovers due on fresh, 6 on dev. Intervals are 95% bootstraps over cases or Wilson intervals, and 6 of 6 is compatible with a true rate as low as 61%.
- Each wording was run once on tune and dev; differences of one moment are noise.

## The same core on a second task

The first workflow we built is WONDERBREAD task 544: quote what customers liked in a product's short description, on the team's catalog mockup. There the judgement is which parts of which reviews are worth quoting, one probability per excerpt, with an offer, one question about a close call, or silence. It runs on the mockup page unchanged and has its own evaluation (`uv run encore eval --build --fit --ablate`, 23 cases, 252 labelled rows). Code: [encore/wf544.py](encore/wf544.py), [encore/companion.py](encore/companion.py), [encore/policy.py](encore/policy.py).

`uv run encore serve` exposes that judge and policy on `127.0.0.1:8770` for other companions; see [docs/contracts.md](docs/contracts.md), section 7.

## On the team's Cedarbridge ERP

Cedarbridge (`../data/sop-matcher/`, by MaxEntGirl) is the team's practice ERP: a shared inbox with Elsa's ten synthetic emails next to Commission Reconciliation, Accounts Payable and Refund Requests. The same companion runs on it without any change to Cedarbridge.

```sh
uv run encore cedarbridge --judge openai                         # a browser window on Cedarbridge, companion attached
uv run python scripts/record_cedarbridge.py --judge openai       # record the scenes into out/cedarbridge/
uv run python scripts/record_cedarbridge.py --sweep --judge openai   # all ten emails, one line each
uv run python scripts/make_video.py --shots docs/video_shots_cedarbridge.json
```

- **Server.** Cedarbridge's own request handler and seeding are imported from `local_demo.py` and started in process. Its PDF reader (pypdf) is not in our environment, so our standard library reader stands in for it.
- **Page reader.** `encore/web/adapters/cedarbridge.js` reports what is on screen: the open email, whether its attachment preview is expanded, the statement and its Policy Lines. `encore/cedarbridge.py` turns that into our page context and reads the columns and rows of the PDF the preview links to, or of a table pasted into the email body. Input from the agent is flagged and never counts as the clerk's. Cedarbridge's own offline suggestion under an email is hidden while Encore is attached.
- **Matching.** The same questions over our six processes plus Elsa's vendor invoice and refund processes, with the fitted desk settings. The column mapping adds two rules in code: a column whose values do not look like the value (amount, percentage, policy number, name) is ruled out, and a column serves one value only. Premium and rate may be absent. A document about exactly one policy with one amount and no list of policies gets one question, as Elsa's commission process asks for that near miss. A recognised invoice or refund stays quiet, because Cedarbridge has no steps of ours for them.
- **Handover.** Tab opens the statement with **Open reconciliation**, goes to **Policy Lines**, types every row with the keyboard (blank where the source gives no premium or rate), presses **Save statement**, reloads and checks the revision, every cell and the status (Needs review when values are missing). Esc stops it where it is; nothing is saved before **Save statement**.

<!-- cedarbridge:start -->
Each email opened as a clerk would (open it, expand the attachment preview), handed over whenever there was an offer (`record_cedarbridge.py --sweep`). Model runs use the v5 gate wording.

| Email | Keyword baseline (no model) | OpenAI judge |
|---|---|---|
| 01 commission statement, PDF | offer, saved and read back | offer, saved and read back |
| 02 vendor invoice | quiet (unsure which process) | quiet (recognised, no plan here) |
| 03 refund request | quiet (not under way) | quiet (recognised, no plan here) |
| 04 commission summary, PDF | offer, saved and read back | offer, saved and read back |
| 05 uneven PDF, typos | offer, saved and read back | offer, saved and read back |
| 06 rows in the body, no premium or rate | quiet (not under way) | offer, saved with blanks, Needs review read back |
| 07 ledger export, other column names | offer, saved and read back | offer, saved and read back |
| 08 marketing brochure | quiet | quiet |
| 09 renewal notice, one policy | ask | ask |
| 10 HR reminder | quiet | quiet |
| 11 closeout with a statement and an invoice | ask (two processes) | quiet (gate: fits several processes) |
<!-- cedarbridge:end -->

## Traces

With Langfuse keys in `.env`, every judged moment and every handover run is sent as a trace: what was on screen, the probabilities, the decision and its reason, latency and cost of each model call, and evaluation outcomes as scores. See [docs/langfuse.md](docs/langfuse.md).

## Layout

| Path | What |
|---|---|
| `corpus/` | The documented processes, one JSON file each |
| `desk/` | Mock finance desk (Mail, Sheets, ERP) and its labelled cases |
| `encore/sop.py` | Process format, values read in code, the remaining plan |
| `encore/matcher.py` | Questions for the judge and the offer rule |
| `encore/handover.py` | Live loop on the desk: match, plan card, run, verify |
| `encore/deskrun.py` | Carries out process steps (scripted clerk and agent) |
| `encore/matcheval.py` | Traces, scoring, fitting |
| `encore/judge.py` | Jev, OpenAI and offline judges; pooling; order averaging |
| `encore/executor.py` | Mouse and keyboard, pointer travel, reach checks |
| `encore/browser.py`, `encore/web/` | Browser launch, event capture, the card |
| `encore/tracing.py` | Optional Langfuse traces |
| `encore/cedarbridge.py`, `encore/web/adapters/cedarbridge.js` | The companion on the team's Cedarbridge ERP |
| `encore/wf544.py`, `companion.py`, `policy.py`, `evalset.py`, `serve.py` | Task 544 |
| `cases/`, `workflows/544.json`, `devsite/` | Task 544 data |
| `scripts/` | Demo recorders, the README results filler, data generators (`scripts/gen/`) |
| `docs/` | Interfaces, demo script, Langfuse notes |

## Run

```sh
uv sync
uv run playwright install chromium
cp .env.example .env          # TYPESAFE_API_KEY (and optionally OPENAI_API_KEY, Langfuse keys)
uv run pytest
uv run encore match --build --fit                  # desk: matching and handover
uv run encore desk --case recon-vague-pdf          # desk: live
uv run encore eval --build --fit --ablate          # task 544: excerpt decisions
uv run encore run --case wb-544-selene-hoodie --root .. --site /webapp-mockup/index.html --adapter webapp_mockup
```

Without a key, `--judge stub` runs everything on a keyword baseline. It is the "no model" row of the tables, not a result.

## Credits

The interaction loop follows the [Marble Make It Hackathon starter](https://github.com/marble-company/make-it-hackathon): inspect, ask, confirm scope, resume, verify. Task 544, its reviews and the counts behind its prior come from [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) and WebArena. The finance desk, its carriers, people and numbers are invented.
