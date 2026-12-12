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
- **Two questions per moment**, both answered as probabilities by [Jev](https://docs.typesafe.ai), TypeSafe AI's decision model. "Which process is this?" is a choice over the corpus, pooled with the run counts as a prior: `p ∝ prior^a · judge^b`. "Has the person started a process, and is it already clear which one?" is a yes/no, because a forced choice cannot say "none of these".
- **Then the columns.** For the matched process, one choice per value it needs: which column of this attachment holds it. Headers that past runs have seen give the prior; a header never seen before is the model's call, and a close call becomes one question to the person ("Which column is the commission?").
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
uv run encore match --judge jev --build --fit
```

`--build` has a scripted clerk carry out every case in `desk/data/` on the real page, recorded through the same capture and state builder as the live loop. Each click is one judged moment. The report gives:

- for the probabilities: top-1, Brier score and log loss of the process question, the yes/no, and the column questions (columns with a header never seen before are reported separately);
- for the handover: per trace, at which action the plan would have been offered, whether it was the right process with the right rows, how many questions it took, and what share of the work it took over. Wrong offers cost three right ones when the thresholds are fitted.

Cases are split into tune and held out; fitting uses the tune split only.

<!-- results:start -->
21 cases, 192 judged moments (one per click of the scripted clerk). Held-out split, settings fitted on the tune split only.

| Judge | Process top-1 | Brier | Under way and clear | Column | Column, header never seen |
|---|---|---|---|---|---|
| keyword baseline (no model) | 0.96 | 0.142 | 0.73 | 1.00 | 0.69 |
| OpenAI fallback | 0.99 | 0.023 | 1.00 | 1.00 | 1.00 |

| Judge | Split | Should hand over | Right | Wrong | Missed | Rightly quiet | Questions | Work handed over | Clicks and fields per handover | Offered after click no. |
|---|---|---|---|---|---|---|---|---|---|---|
| keyword baseline (no model) | tune | 10 of 13 | 4 | 0 | 6 | 3 | 0 | 38% | 36.5 | 2.0 |
| keyword baseline (no model) | heldout | 6 of 8 | 4 | 0 | 2 | 2 | 1 | 61% | 31.8 | 2.0 |
| OpenAI fallback | tune | 10 of 13 | 9 | 0 | 1 | 3 | 0 | 83% | 29.2 | 2.0 |
| OpenAI fallback | heldout | 6 of 8 | 6 | 0 | 0 | 2 | 0 | 91% | 28.5 | 2.0 |

What each source of evidence is worth (OpenAI fallback, held out, no extra judge calls):

| Evidence used | Process top-1 | Column | Column, header never seen | Right | Wrong | Missed |
|---|---|---|---|---|---|---|
| past runs only (no judge) | 0.44 | 1.00 | 0.69 | 0 | 0 | 6 |
| judge only (no past runs) | 0.99 | 1.00 | 1.00 | 6 | 0 | 0 |
| judge and past runs, fitted | 0.99 | 1.00 | 1.00 | 6 | 0 | 0 |

The Jev run is pending a key. The keyword baseline counts cue words and knows nothing about columns, so it is the floor a model has to beat, not a result.
<!-- results:end -->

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
