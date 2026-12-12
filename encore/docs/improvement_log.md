# How the companion got better: the improvement log

Each entry is one turn of the loop: Langfuse shows a failure, we form an idea, change one thing, and measure it against the state before on every split we have. The judge is the OpenAI stand-in (`gpt-6-luna`, answers read from token log-probabilities). "Tune" is 13 desk cases (119 moments) that thresholds are fitted on, "dev" is the 8 old held-out cases (73 moments), which we have read while writing fixes, and "fresh" is 24 cases (237 moments) written later in a new style. A sealed test set that we have never seen will judge the final state.

How to read the counts: "right / wrong / missed of N" are handovers over the cases that should hand over. A wrong offer costs three times what a right one saves, so one wrong offer matters more than one miss.

## The loops at a glance

| loop | what changed | seen in | handovers right / wrong / missed: tune, dev, fresh |
|---|---|---|---|
| 1 | gate wording v5 | Langfuse, v1 traces | tune 9/0/1, dev 6/0/0 before and after; gate right on dev 0.88 → 1.00 |
| 2 | scenarios scored on the live path | scenario report | Elsa's scenarios 10/11 → 7/11 (an honest drop) |
| 3 | "none of these columns" | scenario results | 3 wrong field fills → 0 on Elsa's statements |
| 4 | no column questions on a file with no table | rewrite run | 2 crashes → 0 |
| 5 | second look at a sure column | Langfuse, run L0 | fresh 15/1/2 → 16/0/2 |
| 6 | clawback and dispute descriptions | Langfuse, run L0 | dev wrong-process moments 1 → 0; p(right) after "Log dispute" 0.87 → 0.997 |
| 7 | gate wording v6 | Langfuse, run L3 | no gain, gate worse on tune: not used |
| 8 | gate threshold refit on tune over four runs | Langfuse, run L3 | tune 9/0/1 → 10/0/0, fresh 16/0/2 → 18/0/0, dev 6/0/0; rejected by the sealed test |
| sealed | final check on 20 unseen cases | sealed set, run once | before 8/7/0 of 13; loops 5 and 6 at gate 0.9: 10/5/0; plus loop 8 (gate 0.6): 9/7/0 |

From the start of tonight (L0) to the final state (L5): tune 9/0/1 → 10/0/0, dev 6/0/0 → 6/0/0, fresh 15/1/2 → 18/0/0, with 0 → 0, 0 → 1 and 0 → 5 questions to the clerk. Work handed over on fresh went from 76 % to 91 %. A repeat of the final state (L5b) gave fresh 18/0/0 and dev 6/0/0 again, and tune 9/0/1: the last tune case, Thornbury, sits right at the gate's bar.

## Loop 1. The gate answered the wrong question (wording v5)

**What Langfuse showed.** Filter the Tracing table on tag `wording:v1` and score `correct = false`: 32 of 192 moments, and 31 of them have the right process on top at 1.00 with the gate saying no. Trace `326dabf6caf0e7e2a924ad35ca96da67` is the one to show: Thornbury's details sheet is open, the process answer is `carrier_onboarding` at 1.00, and the gate says yes with 0.03.

**How the idea formed.** Reading those traces side by side, every no came while the clerk had only opened the email or the file. The wording said "answer no while they are only looking", so the model was answering "has the clerk started?" and not "is it clear which process?".

**Steps.** Name the yes case explicitly; say it does not matter whether the clerk has started; keep the no cases (no email, nothing to do, several processes still possible).

**Change.** `WORKING_WORDINGS["v5"]` in `encore/matcher.py` (commit `8d4c129`; the Langfuse comparison that led to it is `38a57f1` and `18a052a`). It is now version 5 of the Langfuse prompt `gate-question`, labelled `production`.

**Before and after.** Gate right on tune 0.81 to 0.97 (119 moments), on dev 0.88 to 1.00 (73). Gate calibration error on tune 0.24 to 0.03. Wrong moments in Langfuse 32 to 5. Handovers unchanged: 9/0/1 of 10 on tune, 6/0/0 of 6 on dev.

**Cost.** None. Same number of calls, median 2.9 s per moment.

**What it does not fix.** Thornbury on tune is still missed. Dev was read while v5 was written, so dev is not a clean test of it. Only 12 of 192 moments are "not yet clear", so the rate of early yeses is barely tested.

## Loop 2. Scoring the outside scenarios the way the live desk decides

**The problem, as seen.** On Elsa's 11 scenarios the scenario report (and its `scenario` traces in Langfuse) said v5 was right on 10 of 11, but that score stopped at the process verdict. The live companion goes on to ask the column questions and check the plan, and those steps never appeared in the score.

**How the idea formed.** A referee pointed out that a verdict is not an offer. If the score skips the checks the live desk runs, it measures a product we do not ship.

**Steps.** Run each scenario through the same steps as a live moment (verdict, column questions, column verdict, `settle`), keep the old verdict-only score next to it, and report both.

**Change.** `encore/scenarios.py`, live mode as default (commit `6e399f2`).

**Before and after.** 10 of 11 (verdict only) became 7 of 11 on the live path, for both v1 and v5, still with no wrong offer.

**Cost.** None at run time. It is a change to how we score, and it made our headline smaller.

**What it does not fix.** Three of the misses come from the plan side: Elsa's processes have no steps in our corpus, one PDF could not be opened, and one column question was a close call.

## Loop 3. A "none of these columns" answer

**The problem, as seen.** In the live-path scenario results, three right offers on commission PDFs (scenario_01, 05, 07) mapped the Agent field to the column "Policyholder Name". The column question had no way to say "this file has no agent column", so it picked the nearest one.

**How the idea formed.** A forced choice always names something. Give it an explicit way out, and turn that answer into a question for the clerk.

**Steps.** Add a "None of these columns" option to every column question; treat it like a close call; let the clerk answer.

**Change.** `encore/matcher.py`, `ABSENT` option and `ENCORE_COLUMN_ABSENT` (commit `6e399f2`).

**Before and after.** Scenarios, live path: 3 wrong fills to 0, at the price of 3 more questions (7 of 11 counted loosely became 4 of 11 counted strictly, but none of the 4 is a wrong fill). Desk tune: column top-1 1.000 to 0.989 (268 answers), one question more. Dev unchanged.

**Cost.** One extra option per column question, no extra call.

**What it does not fix.** The score on Elsa's statements stays low: they are now asked about instead of filled wrongly.

## Loop 4. A file with no table crashed the live path

**The problem, as seen.** Not in Langfuse: the rewrite runs are kept out of the team project. In the robustness run output, the reworded scenarios r08c (a brochure quoting an old commission row) and r09a (a renewal that mentions commissions), the keyword judge offered commission, and the live path then asked column questions about a PDF with no columns. The judge call errored with an empty option list.

**How the idea formed.** The column question assumes a table. A brochure or a letter has none, so there is nothing to ask.

**Steps.** Skip the column questions when the attachment has no columns; count a missing answer as unsure, so the desk stays quiet instead of crashing.

**Change.** `column_questions` in `encore/matcher.py` and `encore/cedarbridge.py` (commit `b1b6145`).

**Before and after.** Two moments that raised an error now end quiet. No other number moves.

**Cost.** None.

**What it does not fix.** The keyword judge still believes the brochure is a statement; only the later checks stop it.

## How the loop runs since tonight

Every loop below follows the same path, and all of it can be shown in Langfuse.

1. The gate wording and the second-look wording are Langfuse prompts (`gate-question` v1 to v6, `column-second-look` v1 to v3). The version labelled `production` is what the matcher fetches; the local text is only a fallback. Each `eval.moment` trace carries the tag `prompt:gate-question:<version>`, and each judge call made with a managed prompt is linked to that version, so the Prompts page lists the runs that used it.
2. Each run is tagged with `ENCORE_RUN_TAG` (L0, L1, ...). `scripts/langfuse_findings.py v5 --run L2 --since <start>` pulls that run back from the Langfuse API, groups the wrong moments by cause and replays the traced answers through the live policy to list wrong offers.
3. `scripts/langfuse_dataset.py --run-tag L2 --name L2-second-look-v2` writes the run as an experiment on the dataset `desk-moments` (now 429 items, the fresh cases included), with the scores `correct`, `working_correct`, `process_correct` and `live_ok`. The dataset page then shows the runs side by side.
4. `scripts/loop_compare.py L0 L1 L2` gives the before and after table from the stored match files, on all three splits, with the frozen settings `eval/fitted_desk_openai_v5.json` (gate 0.9, include 0.9).

Run L0 is the state at the start of tonight (commit `7944e2f`), measured once more so that every later run is compared with a run of the same day. Single runs are noisy: between L0 and the later runs, the number of tune moments with the wrong process on top moved from 3 to 0 with no change to the process question at all. A difference of one moment or one case is inside that noise. One more caveat: during L0 the network dropped for a moment, so Langfuse has 425 of its 429 moments; the local match file has all of them, and the tables below come from the local files.

## Loop 5. Two columns could hold the commission (second look at a sure column)

**What Langfuse showed.** Run L0, findings section "live: wrong offer": every one of the 10 moment-level wrong offers is the same fresh case, `fresh-ambig-recon-hollins-two-commissions`. The offer moment is trace `4633e4d39b1637fe32806171bf1a44b9` (click 2, the CSV just opened). Open it and the output shows `col:commission_reconciliation:commission` at 1.00 for "Gross earnings", while the file also has "Net earnings" and the label is Net. The process and the gate are both right. The plan would have typed gross amounts into the tracker.

**How the idea formed.** The column question can only say which column is most likely, never that two are plausible, and the model's probabilities are no help: 0.9995 on the wrong one. So we asked the model a different question: with the chosen column taken away, is there another one you would accept just as readily? If yes, the value has two homes and the clerk should choose. The idea came from the fresh traces. The stricter wording in step 4 came from the false flags of the first wording, which sat on all three splits.

**Steps.**
1. After the column questions, take every value the judge would fill in (sure at the include threshold, not "none of these").
2. Ask the same question again with that column left out, keeping "None of these columns".
3. If the answer is another real column at the same include threshold (0.9), turn the value into a question for the clerk. No new threshold is fitted.
4. First wording (`column-second-look` v1) flagged premiums as commissions and a remit-to address as a carrier name. Second wording (v2) says only a column with the same kind of value counts. A third (v3, "an amount already paid is not an amount to return") was tried on the 34 flagged moments, helped little and lost a real ambiguity, so it is not used.

**Change.** `second_look_questions`, `judge_columns` and the check in `column_verdict` in `encore/matcher.py`, used by the eval, the desk companion, `/match` and the scenarios (commit `8d0bd0d`). Langfuse prompt `column-second-look`, production = version 2.

**Before and after** (handovers right / wrong / missed of those that should, questions asked):

| split | L0, no second look | L1, second look v1 | L2, second look v2 |
|---|---|---|---|
| tune (13 cases) | 9 / 0 / 1 of 10, 0 asks | 9 / 0 / 1, 2 asks | 9 / 0 / 1, 0 asks |
| dev (8 cases) | 6 / 0 / 0 of 6, 0 asks | 6 / 0 / 0, 1 ask | 6 / 0 / 0, 1 ask |
| fresh (24 cases) | 15 / 1 / 2 of 18, 0 asks | 16 / 0 / 2, 2 asks | 16 / 0 / 2, 3 asks |
| work handed over, fresh | 76 % | 82 % | 82 % |

Moment by moment, replayed from the Langfuse traces, wrong offers on fresh go from 10 (L0) to 7 (L1) to 0 (L2). The screenshot for after: the same Hollins moment in L2, trace `797662fbb82a8f9b47ccfeb16016af85`, where `col:...:commission` still says Gross at 0.98 and the new `col2:...:commission` says Net earnings at 1.00, so the card asks the clerk. Elsa's 11 scenarios stay at 4 of 11 on the live path and the 40 rewrites at 13 of 40, with no wrong offer before or after.

**Cost.** One more judge call, run after the column questions, only when there is an attachment with values to fill. On the live desk that is the moment a card is about to appear, about 1.4 s more there. In the eval, where every moment with a file gets it, the median moment went from 2.7 s to 4.2 s. Questions: on L2, three more on fresh and one on dev. Of those, Hollins (gross or net) is the one we wanted, Kestrel ("to return, pro rata" or "in full") is a fair question, and Tessaly on dev and Bramblecote on fresh ("Commission paid" next to "Commission to return" or "Return due") are questions a clerk would find unnecessary.

**What it does not fix.** It only catches a near-synonym that the model itself recognises once the first choice is gone. The Cedarbridge companion has its own column mapping and does not use the second look. The two misses on fresh are untouched.

## Loop 6. Logging a cancellation with the "Log dispute" button made it look like a dispute

**What Langfuse showed.** Run L0, findings section "wrong process": all 4 wrong-process moments have `commission_dispute` on top while the truth is `commission_clawback`, and all come after the clerk clicked "Log dispute". Three are on tune (`cancellation-lookalike` clicks 7, 9 and 10, traces `a5c2a1cabf80301ab84a462bc838d716`, `699355972da6922649478ce8b5c413aa`, `cd4581aee0d608bad76b5fec177fa06c`) and one on dev (`clawback-tessaly-oct` click 8, trace `dd78adf15e2e15181d0e375b5d33e7cb`, dispute at 0.65). The email on screen is a cancellation notice the whole time.

**How the idea formed.** The clawback process logs its rows in the Disputes log, through the same form and the same button as a real dispute. The process descriptions never said so, so the clerk's last minute of clicks read like a dispute. The fix belongs in the corpus, not in the gate. It was already suggested in `docs/langfuse_findings.md` from the v1 traces.

**Steps.** Say in the clawback description that it uses the Disputes log and the "Log dispute" button, and what tells it apart (the Issue text "Cancelled policy, commission to return" and the cancellation notice). Say in the dispute description that rows logged as cancellations belong to the other process.

**Change.** The `when` text of `corpus/commission_clawback.json` and `corpus/commission_dispute.json` (commit `5a3809c`).

**Before and after.** On the 38 clawback moments that come after a "Log dispute" click (all splits), the mean probability of the right process was 0.87, 0.91 and 0.92 in runs L0 to L2, with a low of 0.13 to 0.22 and one to four moments below 0.5. In L3 it is 0.997, with a low of 0.89 and none below 0.5. The same Tessaly moment in L3 is trace `6c6339d0e80a8e3101f1d2187e9e6bbb`, clawback at 1.00. In the findings for L3, dev has no wrong moment at all for the first time (73 of 73). The 44 dispute moments after the same click stay at 1.00. Process top-1 on dev goes from 0.985 to 1.000 (68 moments); tune stays at 1.000 (112). Handovers do not change on any split (9/0/1, 6/0/0, 16/0/2), because the drift came after the offer.

**Cost.** None: two longer descriptions, no extra call.

**What it does not fix.** Today the drift came after the card had been offered, so it cost nothing in handovers. It matters if a clerk opens the companion halfway through a cancellation. The same kind of drift could come from any other shared screen.

## Loop 7. A gate wording for vague subjects (v6): tried, measured, not used

**What Langfuse showed.** After loops 5 and 6, run L3's findings list 14 wrong moments, and 12 of them have the same cause, "gate no, clear": the right process on top at 1.00 and the gate below 0.5. The ones that cost a handover sit on three cases where the file is open and plain but the subject is vague or names other paperwork: `onboarding-thornbury-hard` on tune ("Documents for your attention", gate 0.32 to 0.46, L0 trace `301ea1d770808b8a2f819e5987445a1c`), `fresh-onboarding-quarrington-vague-unseen` ("Documents attached", gate 0.13, L0 trace `7f7416d91668d3726d2399699baf6334`) and `fresh-invoice-corriemoor-commission-subject` ("November commission paperwork" over an invoice list, gate 0.57 to 0.87). Those three are all the missed handovers left. The other gate misses are on short information requests that are never handed over anyway.

**How the idea formed.** v5 tells the model to say yes when "the subject, the text or the attachment's columns" point to one process. When subject and columns disagree, it seemed to hedge. So we added one sentence: once the attachment is open, its columns decide.

**Steps.** Write v6 as v5 plus that sentence; register it as version 6 of `gate-question` without the production label; run it on all splits with frozen settings; keep it only if it wins on tune.

**Change.** `WORKING_WORDINGS["v6"]` in `encore/matcher.py`, Langfuse `gate-question` version 6. Run L4 with `ENCORE_WORKING_WORDING=v6`.

**Before and after** (L3 with v5 against L4 with v6):

| split | handovers, v5 | handovers, v6 | gate right at 0.9, v5 | gate right at 0.9, v6 |
|---|---|---|---|---|
| tune (119 moments) | 9 / 0 / 1 | 9 / 0 / 1 | 0.94 | 0.81 |
| dev (73) | 6 / 0 / 0 | 6 / 0 / 0 | 0.96 | 0.95 |
| fresh (237) | 16 / 0 / 2 | 16 / 0 / 2 | 0.89 | 0.87 |

Thornbury is still missed. On fresh, Corriemoor is now caught but Gullstone is lost. On tune, clear moments with the gate under 0.9 went from 7 to 23: the extra sentence made the model hedge everywhere, Thornbury included (0.85 on four clicks in a row).

**Decision.** It loses on tune, so v5 keeps the production label and v6 stays in the list as a measured failure, like v2 to v4. Nothing in the default path changed.

**Cost.** One run.

**What it does not fix.** The three misses. They led to loop 8.

## Loop 8. The gate threshold was a tie break; refit it on tune over four runs

**What Langfuse showed.** The same 12 "gate no, clear" moments as in loop 7, but read differently. On the three missed cases the gate is not near zero; it sits in the middle. In L3, Corriemoor's gate is 0.57 to 0.87 on every click after the invoice list opens (L0 traces of the same case show the same band), Quarrington reaches 0.81, and on tune Thornbury's gate at click 3 was 0.61, 0.79, 0.61 and 0.45 in the four runs. The bar is 0.9.

**How the idea formed.** The 0.9 came from one fit on one run in which every setting of the grid gave the same tune utility, so the strictest one won by the tie rule (`docs/experiments.md`, section 3). One run cannot pin a threshold when a single tune case decides it. We now had four runs of the same wording, so we could fit on all of them at once, still on tune only.

**Steps.**
1. Replay every stored tune moment of runs L0 to L3 through the policy for each setting of the usual grid (gate and include from 0.5 to 0.9).
2. Sum the tune utility over the four runs and keep the best, ties to the stricter setting, as in `matcheval.fit`. Pooling weights are not refit.
3. Freeze the result in a new settings file, then make one new run with it on every split.

**Change.** `eval/fitted_desk_openai_v5_refit.json`: gate 0.6, include 0.9, pooling as before (commit `82d9795`). The old `eval/fitted_desk_openai.json` is untouched, so the live demo keeps its settings until someone switches.

**Before and after.** The fit: summed tune utility 32.9 at gate 0.9 against 35.3 at gate 0.6 (0.5 ties with 0.6 and loses the tie). Replaying the four stored runs at gate 0.6 already gave fresh 18/0/0 in the three runs with the second look, and tune 10/0/0 in three of four. The new run with frozen settings (L5) against L3:

| split | L3, gate 0.9 | L5, gate 0.6 | gate right at its threshold, L3 → L5 |
|---|---|---|---|
| tune (13 cases, 119 moments) | 9 / 0 / 1 of 10, 83 % of the work | 10 / 0 / 0, 91 % | 0.94 → 0.97 |
| dev (8 cases, 73 moments) | 6 / 0 / 0 of 6, 91 % | 6 / 0 / 0, 91 % | 0.96 → 1.00 |
| fresh (24 cases, 237 moments) | 16 / 0 / 2 of 18, 82 % | 18 / 0 / 0, 91 % | 0.89 → 0.96 |

Thornbury, Quarrington and Corriemoor are all handed over in L5 (offer traces `4753d6cdd150ec756a608bb1a9b0f9b9` with gate 0.79, `4d4e60ab5be294f617a9725ec4666636` with 0.81 and `4e7968b15c8f78bc158fa54aa9db64af` with 0.69). In Langfuse, L5's findings show no wrong moment on dev and no wrong offer anywhere. Corriemoor gets its card the moment the invoice list opens. A repeat of the final state (L5b) gave the same on dev (6/0/0) and fresh (18/0/0, three questions), but missed Thornbury on tune again (9/0/1, its gate stayed under 0.6 on the clicks that count). Thornbury sits right at the bar, so the tune gain is one case that comes and goes; the fresh gain held in both runs. Elsa's 11 scenarios stay at 4 of 11 and the 40 rewrites at 13 of 40, with no wrong offer; the refund email now passes the gate and stops only because her process has no steps.

**Cost.** No extra calls. Two more questions on fresh (five in all, every one about the right process), and offers come a little earlier (after 3.1 clicks on fresh instead of 3.25).

**What it does not fix.** A lower bar means the gate guards less on its own. The two early yeses on fresh (Corriemoor at click 1 with the commission subject, gate 0.96 to 1.00; Gullstone at click 1, gate 0.68 to 0.84 across runs) are now both above the bar, and only the "attachment not open" check stops them. The fit rests on one tune case, Thornbury, seen in four runs. The sealed set will say whether 0.6 holds.

## Considered tonight, not done

- **Trust a header we have seen before and skip its second look.** That would remove the two needless questions of loop 5 (Tessaly's "Commission to return" and Bramblecote's "Return due" are both headers from past runs) at no risk to Hollins. We did not do it: a wrong offer costs thirty questions, and a file that carries a familiar header next to a near-synonym ("Commission" and "Net commission") would slip through again.
- **Elsa's processes on the live path, and statements typed into the email body.** Both need new steps in the corpus and a way to read rows from text. Not cheap enough for tonight.
- **A guard against the early yes on a lookalike subject** (Corriemoor click 1). The "attachment not open" check already stops it for every process that needs a file, and loop 8 makes us lean on that check more. Worth a test case in the next fresh set.


## The sealed test: what held up on cases nobody had seen

Before the loops started, a separate writer made 20 harder cases (keyword traps, near-synonym columns, withdrawn emails, covering letters opened first, clerks who wander) and recorded them with the keyword baseline only. No one ran the model on them until the loops were finished, and their traces never went to Langfuse. Each configuration was then scored once.

| sealed, 20 cases, 13 should hand over | right / wrong / missed | rightly quiet of 7 | questions | process top-1 |
|---|---|---|---|---|
| keyword baseline | 3 / 8 / 6 | 3 | 4 | 0.57 |
| model before tonight's loops (gate 0.9) | 8 / 7 / 0 | 5 | 0 | 0.92 |
| loops 5 and 6, gate 0.9 | 10 / 5 / 0 | 5 | 5 | 0.97 |
| loops 5 and 6 plus loop 8, gate 0.6 | 9 / 7 / 0 | 4 | 6 | 0.97 |

What it says: the second look and the corpus descriptions carry over to unseen cases (two wrong offers fewer, process top-1 0.92 to 0.97). The lower gate from loop 8 does not: fitted on easy tune cases, it let an offer through on a "please disregard" email. So the final configuration keeps the gate at 0.9 (`eval/fitted_desk_openai.json`), which is also what the live demo uses. One run per configuration, so a difference of one case is within noise.

Still wrong on sealed: three cases where the clerk opens a covering letter before the real file and the model offers on the letter, a question asked inside a statement thread, and "already settled". These were found on the sealed set, so any fix for them needs new cases to be judged on.
