# The Langfuse video (70 s) and how we used Langfuse

Video: `out/langfuse_video/final.mp4`, 1920x1080, 70.5 s, silent with on-screen captions. Built by `python3 scripts/make_langfuse_video.py` from five real screenshots of our Langfuse project in `out/langfuse_shots/` (taken on 12 Dec 2026, 22:08). `--with-calibration` adds a closing slide that is still a placeholder for the calibration result on Elsa's 110 scenarios. `--clip` builds the 9 s insert used in the 5-minute video.

It is built for the two things Langfuse judges. **Fit to the problem:** our companion has to decide when to step in, so what matters is whether its probabilities are honest, and every trace carries them. **Real improvement:** each fix started from failures read in Langfuse, became a prompt version or an experiment run, and was kept or rejected on the numbers. The shots follow Langfuse's own loop: trace, score, look at the data, experiment, datasets, evaluate.

## Timed script

The voice-over is optional. The captions carry the same text, so the video works silent.

| time | shot | on screen | voice-over |
|---|---|---|---|
| 0:00 to 0:06 | slide | "Our companion has to decide when to step in." Then: its confidence has to be honest, and Langfuse is where we watched it, found the failures and measured every fix. | Encore watches a finance clerk and offers to finish the task. The hard part is when to step in, so its confidence has to be honest. |
| 0:06 to 0:13 | `01_home.jpg` | Dashboard, 10.95K traces and 46.4K observations boxed, then a zoom onto the trace names: eval.moment, experiment-item-run, scenario, judge.ask, desk.moment | Every judged click is a trace: eleven thousand today. |
| 0:13 to 0:27 | `02_trace_v1_failure.jpg` | Trace `326dabf6...`. The input is boxed: last minute of clicks, open email, attachment columns. Zoom to the score tags: `p_working 0.03`, `p_true_process 1.00`, `correct False`. Then the two `judge.ask` generations, 1.33 s and 1.98 s | A trace holds what the model saw. Its scores say it all: the right process at 1.00, but the gate says "not clear" at 0.03, so the plan was never offered. |
| 0:27 to 0:34 | slide | "Filtered to correct = false: 32 of 192 moments wrong." 31 look like that trace. Our improvement agent pulls the wrong moments through the Langfuse API and sorts them by cause. The gate was answering "has the clerk started?" | We filtered on that score: 32 wrong moments, 31 of them the same mistake. Our agent reads them through the API and sorts them by cause. |
| 0:34 to 0:43 | `03_prompt_versions.jpg` | Prompt `gate-question`, v5 boxed with its `production` label, "Written from the Langfuse traces of v1". Then v6 boxed: "no gain, not used" | The fix is a prompt version, v5, labelled production, so the matcher picks it up at run time. A later v6 lost and stays unlabelled. |
| 0:43 to 0:49 | `04_dataset_items.jpg` | Dataset `desk-moments`, expected output boxed | Every moment is a dataset item with its expected answer: 429 of them. |
| 0:49 to 1:01 | `05_experiments_compare.jpg` | The 12 experiment runs and the `correct` chart across them, then L4-gate-v6-rejected and L5-gate-refit-0.6 boxed as rejected | Every change is an experiment run on the same items, side by side. Two that looked good were rejected. |
| 1:01 to 1:10 | slide | Wrong moments 32 → 5. Fresh cases 15/1/2 → 18/0/0. Sealed cases, never traced, 8 right 7 wrong → 10 right 5 wrong. | Langfuse found the failures, and a sealed set we never looked at judged the fixes. |

All numbers are from `docs/langfuse_findings.md` (32 → 5 wrong moments, v1 to v5), `docs/improvement_log.md` (fresh 15/1/2 at L0 to 18/0/0 at L5; the sealed table) and the Langfuse screenshots themselves.

## How we used each Langfuse feature

**Tracing, with sessions and tags.** One trace per judged moment (`eval.moment` from `encore match`, `desk.moment` and `desk.handover` from the live desk, `scenario` for Elsa's scenarios, `cedarbridge.moment` for the email UI). Its input is exactly the state the judge sees, and its output is the probabilities. The session is the case, so one case's clicks read in order. Tags carry the judge, the split (tune, heldout, fresh), `wording:vN`, `run:<loop tag>` and `ablation` (`encore/matcheval.py`, `encore/tracing.py`). *For:* seeing what the model saw at the moment it was wrong. *Goal served:* timing and trust, because a wrong decision can be traced to the evidence on screen. *Effect:* about 11,000 traces. Every fix in the improvement log starts from a trace id.

**Generations with model, usage and latency.** Each model call is a `judge.ask` generation under its moment, with the model name, token usage and the prompt version it used (`tracing.py`, "Linked Generations" on the prompt page). Cost is priced only for Jev, so for the OpenAI stand-in Langfuse shows tokens, not dollars. *For:* the cost of a fix. *Effect:* we could say the second look at columns costs one more call, about 1.4 s, made only when a plan is about to appear (median 1.43 s per call, 2.9 s per moment).

**Scores.** Every eval trace gets `correct`, `expected`, `believed`, `p_working`, `p_true_process`, `process_correct`, `working_correct`, plus the live replay's `live_outcome`, `live_reason` and `live_right` (`matcheval.py`). They are boolean, numeric and categorical. *For:* filtering to failures, which is Langfuse's "catch failures at scale". *Effect:* the filter `correct = false` on wording v1 gave the 32 wrong moments that led to loop 1.

**The API, so an agent can inspect it.** `scripts/langfuse_findings.py` pulls the traces, observations and scores back through the Langfuse API (not our local files), groups the wrong moments by cause (wrong process, gate yes too early, gate no although clear) and replays them through the live policy. Its totals match our local evaluation exactly. Our improvement agent ran it before each loop to pick the next failure cluster. *Effect:* loops 1, 5 and 6 each started from its report, with trace ids.

**Datasets.** `desk-moments`, 429 items (tune 119, dev 73, fresh 237), one per moment, with the expected process and whether the evidence is clear (`scripts/langfuse_dataset.py`). The 20 sealed cases were kept out of Langfuse on purpose. *For:* the same items under every variant. *Effect:* every comparison below is on identical items.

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
