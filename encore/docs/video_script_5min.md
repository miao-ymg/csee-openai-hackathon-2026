# Five-minute video: what is on screen and what to say

The cut is `out/video5/final.mp4` (5:14), built from `docs/video_shots_5min.json`. It follows the whiteboard plan in five parts: the problem, the job by hand, Encore on the team's ERP, how it decides when to step in, and how it gets better.

Times are from `uv run python scripts/make_video.py --shots docs/video_shots_5min.json --plan`. If a shot changes length, rerun `--plan` and move the line, not the words. The budget is about 130 words a minute (2.2 a second); the voice-over below is about 730 words for 5:14, so it can be read at an easy pace.

Where the numbers come from:

- Parts 1 to 4: accuracy, calibration and handovers are from `docs/story.md` or `docs/experiments.md`. The by-hand counts (45 clicks, 275 keystrokes, 2 min 1 s) and the run (44 clicks and fields, 32 s, 8 lines read back) are what the recorded takes wrote in their timelines (`out/cedarbridge_new/manual.json`, `out/cedarbridge_new/cedarbridge_simple.json`). All takes were re-recorded on the newest workspace, `final/sop-matcher` (the Marble Corp. ERP look), with `ENCORE_CEDARBRIDGE_DIR` pointing at it.
- Part 5: loops 1 to 3 are also in `docs/story.md`; loops 5 and 6 are from `docs/improvement_log.md` (runs L0 to L3 of tonight).

Say "OpenAI model" for the judge. It is not Jev. Every take in parts 3 and 4 was judged by the OpenAI model; the clerk's clicks are scripted, the decisions are the model's.

## 1. The problem (0:00 to 0:34)

| Time | Shot | On screen |
|---|---|---|
| 0:00 | `title` | Title card: "Encore. Autocomplete the task, not just the sentence." |
| 0:04 | `p_six` | The six processes of the finance desk, one per line |
| 0:13 | `p_same` | "The same email can start different work": the "October documents" email and three different jobs appearing one by one |
| 0:24 | `p_brief` | What Encore does: which process, is it clear yet, one plan with Tab and Esc |

> **0:00** This is Encore, from team Con-Fusion, for the Marble track.
>
> **0:04** An insurance broker's finance desk runs six processes that look alike. Each one starts with an email from a carrier, usually with a file attached.
>
> **0:13** An email called "October documents" could mean a statement to reconcile, an invoice to pay, or a newsletter. The subject doesn't say which. The attachment does.
>
> **0:24** Encore watches the last minute of work. It asks which process this is and whether that's clear yet. Then it offers one plan for the rest.

## 2. The job by hand (0:34 to 1:09)

| Time | Shot | On screen |
|---|---|---|
| 0:34 | `m_intro` | The four steps of a reconciliation |
| 0:40 | `manual` | "comission report attached (sorry for delay)" done by hand on the new workspace, at about 4.5× speed with the speed shown, no companion. The panel on the right counts the clerk's time, clicks, keystrokes and lines typed, at their true values |

> **0:34** First, the job by hand, in our team's ERP.
>
> **0:40** A carrier sends a late commission report. The clerk opens the email, reads the PDF, opens the reconciliation, and types every policy line. Eight lines, five cells each. Our scripted clerk types steadily and never stops to check anything. It still takes two minutes: forty-five clicks and two hundred and seventy-five keystrokes. For one statement.

## 3. With Encore (1:09 to 2:33)

| Time | Shot | On screen |
|---|---|---|
| 1:09 | `d_intro` | "The same email again, with Encore running on an OpenAI model" |
| 1:15 | `inbox` | The same late commission report opens; the panel on the right says Quiet while it judges, then Quiet because the PDF is not open |
| 1:25 | `plan` | The PDF opens; the plan card appears with five steps, the columns it read and the sum check |
| 1:40 | `run` | Tab; the agent's cursor opens the statement and types the eight rows (2.3× speed) |
| 1:54 | `done` | Saved, reloaded, read back: "8 policy lines match the source cell for cell, commission 1,008.32" |
| 2:02 | `compare` | By hand against Encore, in two lines |
| 2:09 | `ask` | A renewal notice: one question instead of a plan |
| 2:16 | `quiet` | A marketing brochure: no card at any point |
| 2:25 | `stop` | Esc in the middle of the rows; the card says how far it got |

`inbox` to `done` are one slot: `--insert agent_simple=<clip.mp4>` plays a recording of the native orb on the same email in their place. `ask` is the slot `--insert agent_ask=<clip.mp4>`, meant for the orb on "November closeout — two items ready". Without the flags our own takes play. Our companion stays quiet on the two-item email (the process is clear to it but the gate is not), so our own question take is still the renewal notice.

> **1:09** Now the same email with Encore. The clicks are scripted. Every decision is the model's.
>
> **1:15** The email alone isn't enough here. This process needs the attachment, so Encore stays quiet.
>
> **1:25** The clerk opens the PDF. Encore reads the columns, checks the rows against the PDF's total, and shows one plan: open, type the rows, save, read back.
>
> **1:40** One press of Tab hands over forty-four clicks and fields. The agent uses a real pointer and keyboard on the ERP's own screens. Every value comes from the PDF, none from the model.
>
> **1:54** After saving, it reloads the page and reads the statement back. Eight lines, matching the PDF cell for cell.
>
> **2:02** By hand, two minutes. With Encore, one key and thirty-two seconds of agent work.
>
> **2:09** A renewal notice for one policy looks a bit like a statement. Encore asks one question instead of guessing.
>
> **2:16** A marketing brochure from the same carrier. There's nothing to hand over, so nothing appears.
>
> **2:25** And the clerk stays in charge. Esc stops the agent mid-row. Nothing is saved, and the card says what's left.

## 4. When to step in (2:33 to 3:39)

| Time | Shot | On screen |
|---|---|---|
| 2:33 | `q_three` | The three questions: which process, is it clear yet (the gate at 90%), which column holds which value |
| 2:46 | `q_belief` | A second statement email (twelve lines), with the panel "What Encore believes": process over 99% but Quiet while the PDF is closed, then Plan offered |
| 3:03 | `q_ask` | The renewal notice with the panel: far below the gate, Quiet; then reconciliation at about 55% and Asks one question |
| 3:16 | `q_clicks` | From `belief_over_clicks.png`, the eight held-back desk cases: process and gate over clicks |
| 3:26 | `q_fresh` | `headline_splits.png`: tune, held-out and fresh, keyword baseline against the model |

> **2:33** At every click it answers three questions, each as a probability: which process, is it clear yet, and which column holds which value. All clear, it offers a plan. A near miss, it asks. Otherwise, quiet.
>
> **2:46** Here's the panel on another statement email. From the email alone it's sure of the process, but the values it needs are in the PDF, so it waits. The PDF opens, and it offers.
>
> **3:03** On the renewal notice it's far below the gate at first. With the notice open, reconciliation is only its best guess, and one policy isn't a statement, so it asks.
>
> **3:16** On our desk cases it usually knows the right process by the first or second click, and the gate rises with it.
>
> **3:26** Then we wrote twenty-four new cases and scored them once, with frozen settings. Keywords dropped from ninety-six to sixty-nine percent on the process. The model stayed at a hundred, and handed over fifteen of eighteen.

## 5. Getting better (3:39 to 5:14)

| Time | Shot | On screen |
|---|---|---|
| 3:39 | `l_loop` | The loop: traces, the failure, the fix, the measured change |
| 3:46 | `langfuse` | 9 s of our real Langfuse project (`out/langfuse_video/insert_5min.mp4`): the Thornbury trace with `p_working 0.03`, `p_true_process 1.00`, `correct False` boxed, then the 12 experiment runs on `desk-moments` with the `correct` chart |
| 3:55 | `l_gate` | Loop 1, the gate question, with `wording_v1_to_v5.png` |
| 4:08 | `l_live` | Loops 2 and 3: scored the way it runs, 7 of 11, really 4 of 11; then "none of these columns" |
| 4:21 | `l_second` | Loop 5: the gross or net column, a second look; new cases 15 right and 1 wrong became 16 right and 0 wrong |
| 4:34 | `l_dispute` | Loop 6: the "Log dispute" click; right process after it 0.87 on average before, 0.997 after |
| 4:45 | `l_sealed` | The sealed test: before 8 right and 7 wrong of 13; after 10 right and 5 wrong; the lower gate rejected |
| 5:00 | `l_next` | What we test next |
| 5:08 | `end` | End card: "It speaks when the process is clear. Tab hands it over. Esc stops it." |

> **3:39** To get better, we trace every model call in Langfuse, read the failures, change one thing, and measure again.
>
> **3:46** Here is one wrong moment in Langfuse: the right process at 1.00, but the gate at 0.03, so nothing was offered. And here every change is an experiment run on the same 429 moments, side by side.
>
> **3:55** Those traces showed the gate answering "has the clerk started?" instead of "is it clear which process?". The rewritten wording cut calibration error from 0.24 to 0.03.
>
> **4:08** Scored the way the live companion runs, our outside scenarios fell to four of eleven, because names went into the wrong field. Now a column question can answer "none of these".
>
> **4:21** Our one wrong offer was 99.9 percent sure of gross earnings when the answer was net. Now it takes a second look with that column hidden.
>
> **4:34** A cancellation is logged with the Log dispute button, and that misled it. One sentence in the process descriptions fixed those moments.
>
> **4:45** Then the real test: twenty harder cases set aside before tonight. Eight right and seven wrong before the fixes, ten and five after. A lower threshold made it worse, so we kept ours.
>
> **5:00** Next: read a covering letter as a letter, and a real Jev run on the same sealed cases.
>
> **5:08** Encore. It speaks when it's clear. Tab hands it over, Esc stops it.

## Rebuilding

```sh
uv run python scripts/record_manual.py                                   # only if the by-hand take must be redone
python3 scripts/make_langfuse_video.py --clip                            # the 9 s Langfuse insert, from out/langfuse_shots
uv run python scripts/make_video.py --shots docs/video_shots_5min.json --frames --insert langfuse=out/langfuse_video/insert_5min.mp4
# with recordings of the native orb from a Mac in place of our own agent takes:
#   ... --insert agent_simple=<orb on the late commission report.mp4> --insert agent_ask=<orb on November closeout.mp4>
# to record the takes again on the newest workspace:
#   export ENCORE_CEDARBRIDGE_DIR=$PWD/../final/sop-matcher
#   uv run python scripts/record_manual.py --out out/cedarbridge_new
#   uv run python scripts/record_cedarbridge.py --judge openai --scene simple --out out/cedarbridge_new   # also ask, quiet, stop, handover
```

Without `--insert` the Langfuse slot stays a placeholder slide. With it, the clip is scaled into the frame under the title "Langfuse: every moment is a trace, every fix an experiment run"; a clip longer than 10 s is sped up to fit, a shorter one plays at its own length, so the times above move by the difference. The part 5 slides are written by hand from loops 1, 2, 3, 5 and 6 of `docs/improvement_log.md` (the `fixes` shot in the shot list); `--from-log` builds rough slides straight from the log instead.
