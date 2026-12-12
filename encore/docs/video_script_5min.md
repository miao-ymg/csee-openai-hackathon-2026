# Five-minute video: what is on screen and what to say

The cut is `out/video5/final.mp4` (5:15), built from `docs/video_shots_5min.json`. It follows the whiteboard plan in five parts: the problem, the job by hand, Encore on Cedarbridge, how it decides when to step in, and how it gets better.

Times are from `uv run python scripts/make_video.py --shots docs/video_shots_5min.json --plan`. If a shot changes length, rerun `--plan` and move the line, not the words. The budget is about 130 words a minute (2.2 a second); the voice-over below is about 730 words for 5:15, so it can be read at an easy pace.

Where the numbers come from:

- Parts 1 to 4: accuracy, calibration and handovers are from `docs/story.md` or `docs/experiments.md`. The by-hand counts (65 clicks, 435 keystrokes, 2 min 35 s) and the run (64 clicks and fields, 21 s, 12 lines read back) are what the recorded takes wrote in their timelines (`out/cedarbridge/manual.json`, `out/cedarbridge/cedarbridge_handover.json`).
- Part 5: loops 1 to 3 are also in `docs/story.md`; loops 5 and 6 are from `docs/improvement_log.md` (runs L0 to L3 of tonight).

Say "OpenAI model" for the judge. It is not Jev. Every Cedarbridge take in parts 3 and 4 was judged by the OpenAI model; the clerk's clicks are scripted, the decisions are the model's.

## 1. The problem (0:00 to 0:35)

| Time | Shot | On screen |
|---|---|---|
| 0:00 | `title` | Title card: "Encore. Autocomplete the task, not just the sentence." |
| 0:04 | `p_six` | The six processes of the finance desk, one per line |
| 0:14 | `p_same` | "The same email can start different work": the "October documents" email and three different jobs appearing one by one |
| 0:25 | `p_brief` | What Encore does: which process, is it clear yet, one plan with Tab and Esc |

> **0:00** This is Encore, from team Con-Fusion, for the Marble track.
>
> **0:04** An insurance broker's finance desk runs six processes that look alike. Each one starts with an email from a carrier, usually with a file attached.
>
> **0:14** An email called "October documents" could mean a statement to reconcile, an invoice to pay, or a newsletter. The subject doesn't say which. The attachment does.
>
> **0:25** Encore watches the last minute of work. It asks which process this is and whether that's clear yet. Then it offers one plan for the rest.

## 2. The job by hand (0:35 to 1:12)

| Time | Shot | On screen |
|---|---|---|
| 0:35 | `m_intro` | The four steps of a reconciliation |
| 0:41 | `manual` | The by-hand take at 5.6× speed, no companion. The panel on the right counts the clerk's time, clicks, keystrokes and lines typed |

> **0:35** First, the job by hand, in Cedarbridge, our team's ERP.
>
> **0:41** The clerk opens the email, reads the PDF, opens the reconciliation, and types every policy line. Twelve lines, five cells each. Our scripted clerk types steadily and never stops to check anything. It still takes two and a half minutes: sixty-five clicks and four hundred and thirty-five keystrokes. For one statement.

## 3. With Encore (1:12 to 2:32)

| Time | Shot | On screen |
|---|---|---|
| 1:12 | `d_intro` | "The same statement, with Encore running on an OpenAI model" |
| 1:18 | `inbox` | The statement email opens; the panel says Quiet while it judges, then Quiet because the PDF is not open |
| 1:25 | `plan` | The PDF opens; the plan card appears with five steps, the columns it read and the sum check |
| 1:38 | `run` | Tab; the agent's cursor opens the statement and types the twelve rows (1.5× speed) |
| 1:52 | `done` | Saved, reloaded, read back: "12 policy lines match the source cell for cell" |
| 2:01 | `compare` | By hand against Encore, in two lines |
| 2:08 | `ask` | A renewal notice: one question instead of a plan |
| 2:15 | `quiet` | A marketing brochure: no card at any point |
| 2:25 | `stop` | Esc in the middle of the rows; the card says how far it got |

> **1:12** Now with Encore. The clicks are scripted. Every decision is the model's.
>
> **1:18** The email alone isn't enough here. This process needs the attachment, so Encore stays quiet.
>
> **1:25** The clerk opens the PDF. Encore reads the columns, checks the rows against the PDF's total, and shows one plan: open, type the rows, save, read back.
>
> **1:38** One press of Tab hands over sixty-four clicks and fields. The agent uses a real pointer and keyboard on Cedarbridge's own screens. Every value comes from the PDF, none from the model.
>
> **1:52** After saving, it reloads the page and reads the statement back. Twelve lines, matching the PDF cell for cell.
>
> **2:01** By hand, two and a half minutes. With Encore, one key and twenty-one seconds of agent work.
>
> **2:08** A renewal notice for one policy looks a bit like a statement. Encore asks one question instead of guessing.
>
> **2:15** A marketing brochure from the same carrier. There's nothing to hand over, so nothing appears.
>
> **2:25** And the clerk stays in charge. Esc stops the agent mid-row. Nothing is saved, and the card says what's left.

## 4. When to step in (2:32 to 3:41)

| Time | Shot | On screen |
|---|---|---|
| 2:32 | `q_three` | The three questions: which process, is it clear yet (the gate at 90%), which column holds which value |
| 2:46 | `q_belief` | The statement email again, with the panel "What Encore believes": process over 99% but Quiet while the PDF is closed, then Plan offered |
| 3:03 | `q_ask` | The renewal notice with the panel: 3% under way, far below the gate, Quiet; then 78% reconciliation and Asks one question |
| 3:17 | `q_clicks` | From `belief_over_clicks.png`, the eight held-back desk cases: process and gate over clicks |
| 3:27 | `q_fresh` | `headline_splits.png`: tune, held-out and fresh, keyword baseline against the model |

> **2:32** At every click it answers three questions, each as a probability: which process, is it clear yet, and which column holds which value. All clear, it offers a plan. A near miss, it asks. Otherwise, quiet.
>
> **2:46** Here's the panel on the statement email. From the email alone it's sure of the process, but the values it needs are in the PDF, so it waits. The PDF opens, and it offers.
>
> **3:03** On the renewal notice it's far below the gate at first. With the notice open it leans towards reconciliation, but one policy isn't a statement, so it asks.
>
> **3:17** On our desk cases it usually knows the right process by the first or second click, and the gate rises with it.
>
> **3:27** Then we wrote twenty-four new cases and scored them once, with frozen settings. Keywords dropped from ninety-six to sixty-nine percent on the process. The model stayed at a hundred, and handed over fifteen of eighteen.

## 5. Getting better (3:41 to 5:15)

| Time | Shot | On screen |
|---|---|---|
| 3:41 | `l_loop` | The loop: traces, the failure, the fix, the measured change |
| 3:48 | `langfuse` | 9 s of our real Langfuse project (`out/langfuse_video/insert_5min.mp4`): the Thornbury trace with `p_working 0.03`, `p_true_process 1.00`, `correct False` boxed, then the 12 experiment runs on `desk-moments` with the `correct` chart |
| 3:57 | `l_gate` | Loop 1, the gate question, with `wording_v1_to_v5.png` |
| 4:10 | `l_live` | Loops 2 and 3: scored the way it runs, 7 of 11, really 4 of 11; then "none of these columns" |
| 4:23 | `l_second` | Loop 5: the gross or net column, a second look; new cases 15 right and 1 wrong became 16 right and 0 wrong |
| 4:36 | `l_dispute` | Loop 6: the "Log dispute" click; right process after it 0.87 on average before, 0.997 after |
| 4:47 | `l_sealed` | The sealed test: before 8 right and 7 wrong of 13; after 10 right and 5 wrong; the lower gate rejected |
| 5:02 | `l_next` | What we test next |
| 5:10 | `end` | End card: "It speaks when the process is clear. Tab hands it over. Esc stops it." |

> **3:41** To get better, we trace every model call in Langfuse, read the failures, change one thing, and measure again.
>
> **3:48** Here is one wrong moment in Langfuse: the right process at 1.00, but the gate at 0.03, so nothing was offered. And here every change is an experiment run on the same 429 moments, side by side.
>
> **3:57** Those traces showed the gate answering "has the clerk started?" instead of "is it clear which process?". The rewritten wording cut calibration error from 0.24 to 0.03.
>
> **4:10** Scored the way the live companion runs, our outside scenarios fell to four of eleven, because names went into the wrong field. Now a column question can answer "none of these".
>
> **4:23** Our one wrong offer was 99.9 percent sure of gross earnings when the answer was net. Now it takes a second look with that column hidden.
>
> **4:36** A cancellation is logged with the Log dispute button, and that misled it. One sentence in the process descriptions fixed those moments.
>
> **4:47** Then the real test: twenty harder cases set aside before tonight. Eight right and seven wrong before the fixes, ten and five after. A lower threshold made it worse, so we kept ours.
>
> **5:02** Next: read a covering letter as a letter, and a real Jev run on the same sealed cases.
>
> **5:10** Encore. It speaks when it's clear. Tab hands it over, Esc stops it.

## Rebuilding

```sh
uv run python scripts/record_manual.py                                   # only if the by-hand take must be redone
python3 scripts/make_langfuse_video.py --clip                            # the 9 s Langfuse insert, from out/langfuse_shots
uv run python scripts/make_video.py --shots docs/video_shots_5min.json --frames --insert langfuse=out/langfuse_video/insert_5min.mp4
```

Without `--insert` the Langfuse slot stays a placeholder slide. With it, the clip is scaled into the frame under the title "Langfuse: every moment is a trace, every fix an experiment run"; a clip longer than 10 s is sped up to fit, a shorter one plays at its own length, so the times above move by the difference. The part 5 slides are written by hand from loops 1, 2, 3, 5 and 6 of `docs/improvement_log.md` (the `fixes` shot in the shot list); `--from-log` builds rough slides straight from the log instead.
