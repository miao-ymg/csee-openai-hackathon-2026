# Five-minute video: what is on screen and what to say

The cut is `out/video5/final.mp4` (5:08), built from `docs/video_shots_5min.json`. It follows the whiteboard plan in five parts: the problem, the job by hand, Encore on Cedarbridge, how it decides when to step in, and how it gets better.

Times are from `uv run python scripts/make_video.py --shots docs/video_shots_5min.json --plan`. If a shot changes length, rerun `--plan` and move the line, not the words. The budget is about 130 words a minute (2.2 a second). The voice-over below is about 700 words, close to 135 a minute, so read it at an easy pace and let the shorter lines breathe.

Where the numbers come from: everything about accuracy, calibration and handovers is from `docs/story.md` or `docs/experiments.md`. The by-hand counts (65 clicks, 435 keystrokes, 2 min 35 s) and the run (64 clicks and fields, 21 s, 12 lines read back) are what the recorded takes wrote in their timelines (`out/cedarbridge/manual.json`, `out/cedarbridge/cedarbridge_handover.json`). Say "OpenAI model" for the judge. It is not Jev.

Every Cedarbridge take in parts 3 and 4 was judged by the OpenAI model. The clerk's clicks are scripted; the decisions are the model's.

## 1. The problem (0:00 to 0:40)

| Time | Shot | On screen |
|---|---|---|
| 0:00 | `title` | Title card: "Encore. Autocomplete the task, not just the sentence." |
| 0:04 | `p_six` | The six processes of the finance desk, one per line |
| 0:15 | `p_same` | "The same email can start different work": the "October documents" email and three different jobs appearing one by one |
| 0:28 | `p_brief` | The three things Encore does: which process, is it clear yet, one plan with Tab and Esc |

> **0:00** This is Encore, from team Con-Fusion, for the Marble track.
>
> **0:04** An insurance broker's finance desk runs six processes that look alike. Each one starts with an email from a carrier, usually with a file attached.
>
> **0:15** An email called "October documents" could mean a statement to reconcile, an invoice to pay, or a newsletter to ignore. The subject doesn't say which. The attachment usually does.
>
> **0:28** Encore watches the last minute of work. It asks which process this is, and whether that's clear yet. When it is, it offers one plan for everything that's left.

## 2. The job by hand (0:40 to 1:17)

| Time | Shot | On screen |
|---|---|---|
| 0:40 | `m_intro` | The four steps of a reconciliation |
| 0:46 | `manual` | The by-hand take at 5.6× speed, no companion. The panel on the right counts clicks, keystrokes, lines typed and the clerk's time |

> **0:40** First, the job by hand, in Cedarbridge, our team's ERP.
>
> **0:46** The clerk opens the email, reads the PDF, opens the reconciliation, and types every policy line. Twelve lines, five cells each. Our scripted clerk types steadily and never stops to check anything. It still takes two and a half minutes: sixty-five clicks and four hundred and thirty-five keystrokes. For one statement.

## 3. With Encore (1:17 to 2:39)

| Time | Shot | On screen |
|---|---|---|
| 1:17 | `d_intro` | "The same statement, with Encore running on an OpenAI model" |
| 1:24 | `inbox` | The statement email opens; the panel says Quiet, the PDF is not open yet |
| 1:31 | `plan` | The PDF opens; the plan card appears with five steps, the columns it read and the sum check |
| 1:44 | `run` | Tab; the agent's cursor opens the statement and types the twelve rows (1.5× speed) |
| 1:58 | `done` | Saved, reloaded, read back: "12 policy lines match the source cell for cell" |
| 2:07 | `compare` | By hand against Encore, side by side in two lines |
| 2:15 | `ask` | A renewal notice: one question instead of a plan |
| 2:22 | `quiet` | A marketing brochure: no card at any point |
| 2:32 | `stop` | Esc in the middle of the rows; the card says how far it got |

> **1:17** Now the same statement with Encore. The clerk's clicks are scripted. Every decision is the model's.
>
> **1:24** The email alone isn't enough here. This process needs the attachment, so Encore stays quiet.
>
> **1:31** The clerk opens the PDF. Encore reads the columns, checks the rows against the PDF's total, and shows one plan: open, type the rows, save, read back.
>
> **1:44** One press of Tab hands over sixty-four clicks and fields. The agent uses a real pointer and keyboard on Cedarbridge's own screens. Every value comes from the PDF, none from the model.
>
> **1:58** After saving, it reloads the page and reads the statement back. Twelve lines, matching the PDF cell for cell.
>
> **2:07** By hand, two and a half minutes of typing. With Encore, one key, then twenty-one seconds of agent work, checked.
>
> **2:15** A renewal notice for one policy looks a bit like a statement. Encore asks one question instead of guessing.
>
> **2:22** A marketing brochure from the same carrier. There's nothing to hand over, so nothing appears.
>
> **2:32** And the clerk stays in charge. Esc stops the agent mid-row. Nothing is saved, and the card says what's left.

## 4. When to step in (2:39 to 3:49)

| Time | Shot | On screen |
|---|---|---|
| 2:39 | `q_three` | The three questions: which process, is it clear yet (the gate at 90 %), which column holds which value |
| 2:54 | `q_belief` | The statement email again, with the panel "What Encore believes": process over 99 % but Quiet while the PDF is closed, then Plan offered |
| 3:11 | `q_ask` | The renewal notice with the panel: 3 % under way, far below the gate, Quiet; then 78 % reconciliation and Asks one question |
| 3:25 | `q_clicks` | `belief_over_clicks.png`, the eight held-back desk cases: process and gate over clicks |
| 3:35 | `q_fresh` | `headline_splits.png`: tune, held-out and fresh, keyword baseline against the model |

> **2:39** At every click it answers three questions, each as a probability: which process, is it clear yet, and which column holds which value. All clear, it offers a plan. A near miss, it asks. Otherwise, quiet.
>
> **2:54** Here's the panel on the statement email. From the email alone it's sure of the process, but the values it needs are in the PDF, so it waits. The PDF opens, and it offers.
>
> **3:11** On the renewal notice it's far below the gate at first. With the notice open it leans towards reconciliation, but one policy isn't a statement, so it asks.
>
> **3:25** On our desk cases it usually knows the right process by the first or second click, and the gate rises with it.
>
> **3:35** Then we wrote twenty-four new cases and scored them once, with frozen settings. Keywords dropped from ninety-six to sixty-nine percent on the process. The model stayed at a hundred, and handed over fifteen of eighteen.

## 5. Getting better (3:49 to 5:08)

| Time | Shot | On screen |
|---|---|---|
| 3:49 | `l_loop` | The loop: traces, the failure, the fix, the measured change |
| 3:57 | `langfuse` | **Placeholder, 8 s.** Langfuse, traces filtered to wrong moments. The user's own screen recording goes here |
| 4:05 | `l_gate` | Loop 1, the gate question, with `wording_v1_to_v5.png` |
| 4:21 | `l_live` | Loop 2, scoring the scenarios the way the companion runs: 7 of 11, then 4 of 11 |
| 4:37 | `l_absent` | Loop 3, "none of these columns", with `column_absent_tradeoff.png` |
| 4:49 | `l_next` | What we fix next |
| 5:03 | `end` | End card: "It speaks when the process is clear. Tab hands it over. Esc stops it." |

> **3:49** How does it get better? Every model call is traced in Langfuse. We read the failures, change one thing, and measure again.
>
> **3:57** These are the traces filtered to wrong moments. Each one shows what was on screen, what the model said, and whether it was right.
>
> **4:05** The traces showed the gate answering "has the clerk started?" instead of "is it clear which process?". Three rewrites made it worse. A fifth, written from those failures, cut calibration error on the tuning cases from 0.24 to 0.03.
>
> **4:21** A strict referee then said our scenario score skipped the checks the live companion runs. Scored the way it runs, it was seven of eleven. Four, once we saw three offers put the policyholder's name in the Agent field.
>
> **4:37** So the column question can now answer "none of these columns". Those three wrong fills became questions for the clerk, for one extra question on our own desk.
>
> **4:49** Next, it should ask whenever two columns mean nearly the same thing, like gross and net earnings. That caused our one wrong offer on the new cases. We also want to test clerks who wander off the script.
>
> **5:03** Encore. It speaks when it's clear. Tab hands it over, Esc stops it.

## Rebuilding

```sh
uv run python scripts/record_manual.py                                   # only if the by-hand take must be redone
uv run python scripts/make_video.py --shots docs/video_shots_5min.json --frames --insert langfuse=<clip.mp4>
```

Without `--insert` the Langfuse slot stays a placeholder slide. With it, the clip is scaled into the frame under the title "Langfuse: traces filtered to wrong moments"; a clip longer than 12 s is sped up to fit, a shorter one plays at its own length, so the times above move by the difference. The part 5 slides are written by hand from loops 1 to 3 of `docs/improvement_log.md`; `--from-log` builds rough slides straight from the log instead.
