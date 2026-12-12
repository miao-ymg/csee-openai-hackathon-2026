# What Langfuse showed us about the yes/no gate

Run on 2026-12-12 with the OpenAI stand-in judge (`gpt-6-luna`, answers read from token log-probabilities), because there was no Jev key. 192 recorded desk moments (every click of 21 scripted cases: 13 tune, 8 held-out), judged once per wording of the gate question. Every number below was measured; where something could not be measured, it says so.

How to reproduce:

```sh
ENCORE_WORKING_WORDING=v1 uv run encore match --judge openai --fit     # and v2, v3, v4: one eval.moment trace per moment
uv run python scripts/langfuse_dataset.py --runs v1 v2 v3 v4           # dataset desk-moments + one experiment run per wording
uv run python scripts/langfuse_findings.py v1 --json                   # wrong moments by cause, pulled from the Langfuse API
```

## 1. The problem we used Langfuse for

Encore asks two questions at every click: "which documented process is this?" (a choice over the corpus) and "is it clear yet?" (the yes/no gate, `WORKING_WORDINGS` in `encore/matcher.py`). A plan is offered only when both clear their thresholds. A wrong offer costs three times what a right one saves, so the gate decides whether the product is useful (offers early) or annoying (offers wrong).

Each `eval.moment` trace carries what was on screen as input, the probabilities as output, the tags `openai`, `tune`/`heldout`, `wording:vN`, and the scores `correct`, `expected`, `believed`, `p_working`, `working_correct`, `process_correct`, `p_true_process`. The dataset `desk-moments` holds the same 192 moments with the expected answer, and each wording is an experiment run on it (`openai-v1` ... `openai-v4`), so the four wordings can be compared row by row in the UI.

How the runs are linked: in SDK 5.3 a trace joins an experiment only through attributes that `run_experiment` sets with private helpers, and there is no public "link this trace to that item" call any more. Rather than reach into private code from `matcheval.py`, `scripts/langfuse_dataset.py` runs `dataset.run_experiment(run_name="openai-vN")` with a task that makes no model call: it returns what the judge said in the `eval.moment` trace of that moment and wording (read from the Langfuse API) and keeps that trace's id as `source_trace_id`, and three evaluators score it (`correct`, `working_correct`, `process_correct`, same rules as `matcheval.py`). So each experiment row is a replay of a real call, and leads back to it. `matcheval.py` is unchanged.

`scripts/langfuse_findings.py` reads all of this back through the Langfuse API (observations v2 and scores v3), not from our local files. Its totals agree exactly with the local evaluation (`out/match_openai_vN.json`): for v1, gate right on 80.7 % of tune moments and 87.7 % of held-out moments, gate Brier 0.322 and 0.164, process top-1 100 % and 98.5 %.

## 2. The v1 failures

v1 is wrong on 32 of 192 moments (23 of 119 tune, 9 of 73 held-out). By cause:

| cause | v1 moments |
|---|---|
| wrong process on top | 1 |
| gate said yes too early (or on an email that needs no process) | **0** |
| gate said no although the evidence was clear | 31 |
| column mistakes | 0 (of 295 tune and 200 held-out column questions) |

So the matcher never believed the wrong thing too early. What it does is stay quiet when it should already speak. 24 of the 32 come after the moment where the handover would already have been offered (the person is filling in Sheets, the ERP, or replying), so they cost nothing in the product. The 8 that come before the offer are the ones that matter.

The three that tell the story (trace ids are Langfuse trace ids; paste one into the search box of the Tracing table):

1. **The one missed handover.** `onboarding-thornbury-hard`, click 2 ("Clicked Open thornbury_2026-11.csv"), tune. On screen: email "Documents for your attention" from Thornbury Marine Underwriters, body "Please find the file attached", and the CSV open with columns Code, Legal name, Licence no., Accounts email, Remit to. The process question put `carrier_onboarding` on top with 1.00. The gate said yes with only 0.03, and 0.00 and 0.07 on the next two clicks, so the plan was never offered (the 8 clicks and fields left of 10 stayed with the person). Trace `326dabf6caf0e7e2a924ad35ca96da67`, then `17dd99fb8eab3255552529fb35c1bd35`, `71f05f9cc7b58a4184b487cb65133666`.
2. **An offer two clicks late, on held-out data.** `clawback-tessaly-oct`, click 1 (the email is opened), held-out. On screen: subject "Cancellation notice for October 2026", the PDF named `tessaly_cancellations_oct.pdf` not yet opened. Process top: `commission_clawback` 1.00. Gate: 0.17, then 0.12 at click 3 with the PDF open. The plan came at click 4. Traces `f40e48b1f8f784bda867d109564ba9c7`, `b55a8049cf785e4f6b8abae701dfbd24`. The same pattern on `recon-northwind-oct` click 1 ("October commission statement", gate 0.35, trace `9454b8da2df31c3a8c1336549ce909e6`) and `inforeq-northwind-address` clicks 1 and 2 (gate 0.24 and 0.47).
3. **The only wrong process.** `clawback-tessaly-oct`, click 8 ("Clicked Reply"), held-out, after the person had logged the cancelled policies. Top: `commission_dispute` 0.72 instead of `commission_clawback`. The clawback process logs each policy in the Disputes log with a button called "Log dispute", so the last minute of actions reads like a dispute. Trace `911edde9ed3ad8a8d167d3a7b5ca7062`. The same drift, without flipping, on `cancellation-lookalike` clicks 6 to 9 (clawback down to 0.56 to 0.60, gate 0.06 to 0.10). Harmless today because it happens after the offer, but it is the one place where the process question is weak.

What they have in common: the gate answers "has the person started acting?" rather than "is it clear which process?". v1 says "Answer no while they are only looking through the inbox, reading something that needs no action". When the person has only opened the email or the attachment, the model reads that as "only reading" and says no, even when the content names exactly one process. Later, when the person is in Sheets or the ERP, the open email is no longer in front, and the gate drops again. The gate is never wrong in the other direction: on the 12 moments where the evidence was not yet enough (an inbox, a vague subject before the attachment, a newsletter), v1 said yes with at most 0.07.

## 3. What was meant to fix it, and what it did

The other three wordings were written before these traces existed. Each was run on the same 192 moments. The winner is chosen on the tune split only (handover utility first, then process log loss), as in `scripts/with_key.sh`; held-out numbers are reported as they came.

| wording | split | handover right / wrong / missed (of should) | work handed over | process top-1 | process Brier | gate right | gate Brier | utility |
|---|---|---|---|---|---|---|---|---|
| **v1** | tune | 9 / 0 / 1 (10) | 83 % | 1.00 | 0.010 | 0.81 | 0.322 | **8.29** |
| v2 | tune | 8 / 0 / 2 (10) | 73 % | 0.99 | 0.019 | 0.61 | 0.525 | 7.34 |
| v3 | tune | 4 / 0 / 6 (10) | 20 % | 0.99 | 0.009 | 0.18 | 1.214 | 2.05 |
| v4 | tune | 4 / 0 / 6 (10) | 27 % | 0.99 | 0.011 | 0.19 | 1.314 | 2.69 |
| **v1** | held-out | 6 / 0 / 0 (6) | 91 % | 0.99 | 0.022 | 0.88 | 0.164 | 5.48 |
| v2 | held-out | 6 / 0 / 0 (6) | 77 % | 1.00 | 0.002 | 0.79 | 0.233 | 4.65 |
| v3 | held-out | 3 / 0 / 3 (6) | 38 % | 0.99 | 0.011 | 0.26 | 1.180 | 2.30 |
| v4 | held-out | 3 / 0 / 3 (6) | 38 % | 0.99 | 0.010 | 0.33 | 1.130 | 2.30 |

Gate right and gate Brier are the same in the Langfuse scores and in `out/match_openai_vN.json`; the process numbers in this table are after the refit of the pooling weights, the ones in the traces before it, so they differ in the third decimal.

**Winner on tune: v1.** It stays the wording (`eval/working_wording_openai.txt`). The measured change between v1 and the winner on held-out moments is therefore zero: none of the rewrites fixed the failures above. All three made the gate stricter, not looser, and the eval caught it before it shipped:

- v2 ("Judging only from the open email, the open attachment and the last actions") hands over the same 6 held-out cases but later (after 3.5 clicks instead of 2.5), so 77 % of the work instead of 91 %, and it loses `cancellation-lookalike` on tune.
- v3 ("beyond reasonable doubt") and v4 (the bare question) say no almost always: gate right on 18 to 33 % of moments, half the held-out handovers missed.
- Across all four wordings the gate never said yes too early (0 false yeses on the 12 not-yet-clear moments, every wording). Every error is a no that should have been a yes.

Something we found while reading the v4 traces: v4 was meant to come with descriptions of the two answers (`WORKING_OUTCOMES`), but the OpenAI judge builds its prompt from the question text and the letters Y/N only (`OpenAIJudge._one` in `encore/judge.py`), so the descriptions never reach the model. With this judge, v4 was tested as the bare one-line question. That is a fair test of the bare question, not of v4 as designed.

## 4. Wording v5, proposed from these failures (now the default)

The failures say the gate must stop asking whether the person has started, and the eval says the model leans hard towards "no", so the wording should name the yes case explicitly. Suggested text for `WORKING_WORDINGS["v5"]` in `encore/matcher.py`:

> "Look at the open email and, if one is open, the open attachment. Do they identify exactly one of the organisation's documented processes as the work this email needs? It does not matter whether the person has started yet, has only opened the email or the attachment, or is already in Sheets or the ERP doing the work. Answer yes when the subject, the text or the attachment's columns point to one process. Answer no only if no email is open, the email asks for nothing (for example a newsletter), or what is visible still fits several processes, for example a vague subject with the attachment not opened yet."

What it should change, measurably: the 8 pre-offer misses (thornbury clicks 2 to 4, tessaly clicks 1 and 3, recon-northwind click 1, inforeq-northwind clicks 1 and 2; the last case is too short to need a handover), so tune missed 1 → 0 and held-out offers earlier than click 2.5, while keeping 0 wrong offers. Run it with `ENCORE_WORKING_WORDING=v5 uv run encore match --judge openai --fit`, then `uv run python scripts/langfuse_dataset.py --runs v5` to add `openai-v5` next to the others in the dataset view. The risk to watch is the other column: only 12 of the 192 moments are "not yet clear", so the eval can show a false yes but cannot bound how often one happens. A few more cases with vague subjects would make that measurable.

For the drift in failure 3, the fix is in the corpus, not the gate: the clawback process's `when` text could say that it logs into the Disputes log with the "Log dispute" button, so that button stops pointing at `commission_dispute`.

## 5. Cost and latency per moment

From the traces of all four runs (768 moments, about 358 `judge.ask` generations per run):

| wording | median per moment | p95 | max | median per model call |
|---|---|---|---|---|
| v1 | 2.88 s | 4.36 s | 7.21 s | 1.44 s |
| v2 | 2.81 s | 4.58 s | 6.47 s | 1.42 s |
| v3 | 2.88 s | 4.42 s | 7.00 s | 1.46 s |
| v4 | 2.90 s | 4.38 s | 5.64 s | 1.45 s |

A moment is one `eval.moment` span: the match call, then the column calls for the attachment if one is open, so about 1.9 model calls per moment. The questions inside one call run in parallel.

**Cost: not measurable from these traces.** The OpenAI judge does not keep the token usage of its calls (`last_usage` is set only by the Jev judge), so the `judge.ask` generations have no usage and Langfuse shows no cost. Setting `self.last_usage = response.usage` in `OpenAIJudge` (summed over the parallel questions) would fill it in.

## 6. Result: v5 measured, and now the default

We added the v5 wording from section 4 unchanged and ran it once over the same 192 moments (`openai-v5` in the dataset view, next to v1 to v4). Settings were fitted on the tune split only, as before.

| wording | split | right/wrong/missed | gate right | gate Brier | process top-1 | offered after click |
|---|---|---|---|---|---|---|
| v1 | tune | 9/0/1 of 10 | 0.81 | 0.322 | 1.00 | 2.2 |
| v5 | tune | 9/0/1 of 10 | 0.97 | 0.027 | 1.00 | 2.0 |
| v1 | held-out | 6/0/0 of 6 | 0.88 | 0.164 | 0.99 | 2.5 |
| v5 | held-out | 6/0/0 of 6 | 1.00 | 0.010 | 0.99 | 2.0 |

On Elsa's ten scenarios, which were never used for tuning, v1 got 6 of 10 (four statements missed because the gate said no) and v5 gets 10 of 10, with no wrong offer, the renewal notice still held back as unclear and the two "none" emails still quiet.

So the loop did what it is for: the traces showed the gate answering the wrong question, the rewrite named the yes case, and the held-out gate error dropped from 12% to 0% without a single early yes. The one remaining tune miss is still `onboarding-thornbury-hard`, and the caveat from section 4 stands: only 12 of 192 moments are "not yet clear", so a looser gate's early-yes rate is barely tested.

Pulled back through the Langfuse API, the count of wrong moments drops from 32 under v1 to 5 under v5: four tune moments where the gate still said no on a clear email (Ironbridge record check click 1, Thornbury clicks 1 to 3) and one held-out moment with the wrong process (Tessaly click 7, trace `fc201d96e6115be413e229f8f5d1be3d`, the "Log dispute" drift from failure 3, which the corpus fix would address). Latency is unchanged: median 2.9 s per moment, 1.43 s per model call.
