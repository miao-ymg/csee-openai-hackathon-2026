# The Langfuse video (69 s) and how we used Langfuse

Video: `out/langfuse_video/final.mp4`, 1920x1080, 69.0 s, silent with on-screen captions. Built by `python3 scripts/make_langfuse_video.py` from three real screenshots of our Langfuse project in `out/langfuse_shots/` (taken on 12 Dec 2026, 22:08) and seven seconds of a recorded run of the companion (`out/cedarbridge/cedarbridge_handover.mp4`). The first cut, which walked through Langfuse feature by feature, is kept as `out/langfuse_video/final_v1.mp4` (`--v1` rebuilds it). `--clip` builds the 9 s insert that the 5-minute video uses.

This cut is one story, told in the first person, after Hassan's note that the first cut was a dry list of figures and yellow boxes. The story is the one Langfuse judges on: we had a problem in our agent that we did not know about, Langfuse showed it to us, the traces told us what to change, and the numbers moved. One idea per screen, one highlight per screenshot, no jargon on screen.

## Timed script

The voice-over is optional and short on purpose. The captions carry the story, so the video works silent.

| time | screen | what is on it | voice-over |
|---|---|---|---|
| 0:00 to 0:04 | dark slide | "Our companion named the right process **99 times in 100.** So we thought it was fine." | Right process, ninety-nine times in a hundred. We thought it was fine. |
| 0:04 to 0:07 | dark slide | "It was not. Sometimes it sat silent while the clerk did the work by hand." | But sometimes it sat silent while the clerk did the work. |
| 0:07 to 0:21 | `02_trace_v1_failure.jpg`, one slow push-in, one spotlight on the score tags | Caption 1: "So we opened Langfuse and went through the moments it got wrong, one trace at a time." Caption 2, as the spotlight lands on `p_working 0.03` … `p_true_process 1.00`: "Each one told the same story. The right process, sure at 1.00. 'Clear enough to step in?' 0.03." Caption 3: "31 of the 32 wrong moments looked exactly like this. It knew the process. It just never said so." | We opened Langfuse and read the wrong moments. Same story each time: the right process at one point zero, but "clear enough to step in" at zero point zero three. Thirty-one of thirty-two. It knew. It never said so. |
| 0:21 to 0:28 | dark slide, the question swap | "Reading those traces side by side, the cause was our own question." WHAT WE ASKED THE MODEL: "Has the person started?" gets struck through. "In that trace the clerk had only opened the file. So the model waited." WHAT WE NEEDED TO KNOW: "Is it clear which process this is?" | The cause was our own question. We asked "has the person started?" when we meant "is it clear which process this is?" |
| 0:28 to 0:37 | `03_prompt_versions.jpg`, push-in, spotlight on version 5 and its `production` label | "So we rewrote the question, straight from those traces. Version 5." Then: "The companion fetches whichever version carries the production label, so a new wording ships without touching code." | We rewrote it from those traces: version five. The companion fetches whichever version has the production label, so a new wording ships without a code change. |
| 0:37 to 0:43 | dark slide, the number counts down | "Wrong moments: 32 → 5. The same 192 moments, with the new question." Small: "5 are still wrong, the email you just saw among them. They are in Langfuse too. That is the next loop." | Wrong moments: thirty-two down to five. The five that are left are our next loop. |
| 0:43 to 0:50 | recorded run of the companion on Cedarbridge, slow push toward the card | The clerk opens the attachment preview; 3.4 s later the plan card is on screen. "Today: the statement opens, and three seconds later the whole plan is on screen." | Today the statement opens, and three seconds later the whole plan is on screen. |
| 0:50 to 0:54 | dark slide | "Then Langfuse caught something worse. **99.9% sure** of the wrong column: gross, when the answer was net." | Then Langfuse caught it 99.9 percent sure of the wrong column. |
| 0:54 to 0:59 | dark slide, two rows, one at a time | "Now it takes a second look before it offers." Wrong offers on 24 new cases: 1 → 0. Wrong offers on 20 sealed cases: 7 → 5 (second look plus clearer process descriptions, scored once). | Now it takes a second look. Wrong offers: one to zero on new cases, seven to five on sealed ones. |
| 0:59 to 1:04 | `05_experiments_compare.jpg`, push-in, spotlight on the runs L4-gate-v6-rejected and L5-gate-refit-0.6 | "It also told us what not to ship. Two changes that looked better were rejected by evaluation." | It also told us what not to ship: two changes rejected. |
| 1:04 to 1:09 | dark slide | "We had problems we did not know about. Langfuse showed us where. Every fix is measured." | Problems we did not know about. Langfuse showed us where. Every fix is measured. |

### What the video is careful about

- "99 times in 100": under the first wording, one of the 192 judged moments had the wrong process on top (`docs/langfuse_findings.md`, section 2).
- 31 of the 32 wrong moments had the right process and a gate that said no. 24 of the 32 came after the plan had already been offered, so they cost nothing in the product; 8 came before. That is why the screen says "sometimes".
- The new wording moved wrong moments from 32 to 5 and gate calibration error on the tuning cases from 0.24 to 0.03. It did not change the handover counts on the tuning and dev cases (9 right, 0 wrong, 1 missed, and 6, 0, 0, before and after). The video claims the first, not the second.
- The trace on screen (Thornbury, `326dabf6…`) is one of the 5 that are still wrong after the rewrite. The count slide says so.
- The recorded run is today's companion on Cedarbridge (scenario_04, OpenAI judge, wording v5): the attachment preview is clicked at 7.7 s and the plan appears at 11.1 s. It is not a before and after of one case.
- "1 → 0" is the fresh set after the second look (15 right, 1 wrong, 2 missed to 16, 0, 2). "7 → 5" is the sealed set at the same gate, before the loop and with the second look and the clearer clawback and dispute descriptions. One run each.
- The two rejected changes are gate wording v6 (no gain in the experiment runs) and the gate threshold refit to 0.6, which the sealed cases rejected. The sealed cases are not in Langfuse.

All numbers are from `docs/langfuse_findings.md`, `docs/improvement_log.md` and the Langfuse screenshots themselves.

## How we used each Langfuse feature

**Tracing, with sessions and tags.** One trace per judged moment (`eval.moment` from `encore match`, `desk.moment` and `desk.handover` from the live desk, `scenario` for Elsa's scenarios, `cedarbridge.moment` for the email UI). Its input is exactly the state the judge sees, and its output is the probabilities. The session is the case, so one case's clicks read in order. Tags carry the judge, the split (tune, heldout, fresh), `wording:vN`, `run:<loop tag>` and `ablation` (`encore/matcheval.py`, `encore/tracing.py`). *For:* seeing what the model saw at the moment it was wrong. *Goal served:* timing and trust, because a wrong decision can be traced to the evidence on screen. *Effect:* about 11,000 traces. Every fix in the improvement log starts from a trace id.

**Generations with model, usage and latency.** Each model call is a `judge.ask` generation under its moment, with the model name, token usage and the prompt version it used (`tracing.py`, "Linked Generations" on the prompt page). Cost is priced only for Jev, so for the OpenAI stand-in Langfuse shows tokens, not dollars. *For:* the cost of a fix. *Effect:* we could say the second look at columns costs one more call, about 1.4 s, made only when a plan is about to appear (median 1.43 s per call, 2.9 s per moment).

**Scores.** Every eval trace gets `correct`, `expected`, `believed`, `p_working`, `p_true_process`, `process_correct`, `working_correct`, plus the live replay's `live_outcome`, `live_reason` and `live_right` (`matcheval.py`). They are boolean, numeric and categorical. *For:* filtering to failures, which is Langfuse's "catch failures at scale". *Effect:* the filter `correct = false` on wording v1 gave the 32 wrong moments that led to loop 1.

**The API, so an agent can inspect it.** `scripts/langfuse_findings.py` pulls the traces, observations and scores back through the Langfuse API (not our local files), groups the wrong moments by cause (wrong process, gate yes too early, gate no although clear) and replays them through the live policy. Its totals match our local evaluation exactly. Our improvement agent ran it before each loop to pick the next failure cluster. *Effect:* loops 1, 5 and 6 each started from its report, with trace ids.

**Datasets.** `desk-moments`, 429 items (tune 119, dev 73, fresh 237), one per moment, with the expected process and whether the evidence is clear (`scripts/langfuse_dataset.py`). The 20 sealed cases were kept out of Langfuse on purpose. Elsa's 110 independent scenarios are now a second dataset, `elsa-scenarios`, with one replayed run per method (`docs/calibration.md`). *For:* the same items under every variant. *Effect:* every comparison below is on identical items.

**Experiments.** 12 runs on `desk-moments`: openai-v1 to v5 (the gate wordings), then L0-baseline, L1 and L2 (second look), L3 (clawback and dispute descriptions), L4 (gate v6, rejected), L5 (gate refit 0.6) and L5b (final repeat). Runs replay the recorded judge answers, so they cost no model calls, and each row links back to the real trace. *For:* side-by-side comparison, plus `scripts/loop_compare.py` for handover counts per split. *Effect:* v2 to v4 were shown to be worse, v5 better, v6 no gain.

**Prompt management with labels.** The gate question is the prompt `gate-question`, versions v1 to v6. v5 carries `production`, and the matcher fetches the `production` label at run time, with the local text as fallback (`scripts/langfuse_prompts.py`, `encore/matcher.py`). The second look is `column-second-look` v2. *For:* changing behaviour without changing code, and knowing which version made each call. *Effect:* moving production to v5 cut gate calibration error from 0.24 to 0.03 on tune, and we could prove it was the prompt that changed.

**The dashboard.** The home view (traces, observations, trace names over time) is how we checked runs were landing and that ablation runs were not mixing into the findings. That is housekeeping, not a result.

**What we did not use.** LLM-as-a-judge evaluators: our ground truth is labelled, so exact-match scores are stricter and cheaper. Annotation queues and human review. Alerts, custom dashboards and user feedback, because there are no production users. Sealed-set traces, which are kept out of Langfuse on purpose so that nothing could be tuned on them.

## What Langfuse changed, in numbers

| | before | after | where it was seen |
|---|---|---|---|
| wrong moments, gate wording | 32 of 192 (v1) | 5 (v5) | scores filter, `langfuse_findings.py` |
| gate calibration error, tune | 0.24 | 0.03 | evaluation of the v1 and v5 runs |
| fresh cases, handovers right / wrong / missed | 15 / 1 / 2 (L0) | 18 / 0 / 0 (L5) | experiments L0 to L5b |
| sealed cases, right / wrong of 13 (never in Langfuse) | 8 / 7 | 10 / 5 | one scoring run each |
| changes rejected by evaluation | | gate v6, gate refit 0.6 | experiments L4, L5 and the sealed set |
