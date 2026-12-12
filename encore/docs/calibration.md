# Is the confidence honest? Elsa's 110 scenarios

## Setup

Elsa wrote 110 labelled scenarios (`data/synthetic_data`): an email, usually with a PDF, the process she expects and the confidence tier she expects. 79 are tier high (45 commission reconciliation, 17 vendor invoice, 17 customer refund), 15 ambiguous and 16 none. Dimension A is the clear case for each of the three processes (51), B is reconciliation with messy layouts, typos, no attachment or scanned PDFs (28), and C holds the ambiguous and none cases (31). None of our tuning ever saw them.

Each method was run once with frozen settings. Nothing was refitted, reworded or re-thresholded.

**Encore (log-prob).** `encore.scenarios --judge openai`, gpt-6-luna, gate wording v5, `eval/fitted_desk_openai_v5.json` (gate 0.9, include 0.9; same thresholds as `fitted_desk_openai.json`). It picks from 8 processes: our six plus her vendor invoice and refund processes built from her SOP files. Its probabilities come from token log-probabilities. We score P(top process), the gate P(clear which process), and their product, which we call the act confidence.

**Encore keyword baseline.** Same pipeline with `--judge stub`.

**Team matcher, verbal.** `data/sop-matcher/agent/matcher.py` unchanged: the model writes its own 0 to 100 confidence. We ran it with its default gpt-4.1 and, to separate the model from the method, with gpt-6-luna. gpt-6-luna refuses `temperature=0`, so that run drops that one argument and keeps everything else. It picks from her three processes only.

**Cedarbridge rules.** `offline.py` with `matcher.decide`: confidence 85 whenever a rule fires, otherwise no match.

For every method the claim is "acting on process X is right, with confidence c", and it counts as right when X is the expected process. A method that names no process claims 0. All 79 scenarios with a process are tier high, so "should act" and "a right process exists" are the same set. CIs are 95% bootstrap intervals over scenarios (2000 resamples). Runs: `out/scenarios_openai_v5_elsa110.json`, `out/scenarios_stub_v5_elsa110.json`, `out/team_verbal_gpt-4.1_elsa110.json`, `out/team_verbal_gpt-6-luna_elsa110.json`, `out/team_rules_elsa110.json`. Analysis: `python3 scripts/calibration_elsa.py` (writes `out/calibration_elsa110.{json,txt}` and the figures). The Encore run is traced in Langfuse with tag `split:elsa110`. The 110 scenarios are the Langfuse dataset `elsa-scenarios`, with one replayed experiment run per method (`scripts/langfuse_elsa.py`).

## Results

| method | top-1 on 79 | ECE | Brier | log loss | AUROC high vs rest |
|---|---|---|---|---|---|
| Encore, log-prob (act confidence) | 79/79 | 0.08 [0.05, 0.14] | 0.08 [0.04, 0.13] | 0.33 [0.16, 0.56] | 0.94 [0.88, 0.98] |
| Encore gate alone vs tier high | | 0.09 [0.06, 0.15] | 0.09 [0.04, 0.14] | 0.38 [0.17, 0.62] | 0.92 [0.85, 0.98] |
| Encore keyword baseline | 78/79 | 0.20 [0.15, 0.26] | 0.15 [0.11, 0.19] | 0.44 [0.35, 0.53] | 0.90 [0.83, 0.95] |
| Team matcher, verbal, gpt-4.1 | 79/79 | 0.05 [0.02, 0.09] | 0.04 [0.01, 0.07] | 0.13 [0.06, 0.22] | 0.99 [0.96, 1.00] |
| Team matcher, verbal, gpt-6-luna | 79/79 | 0.01 [0.01, 0.03] | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.06] | 1.00 [1.00, 1.00] |
| Cedarbridge rules, constant 85 | 72/79 | 0.07 [0.04, 0.10] | 0.03 [0.02, 0.06] | 0.16 [0.11, 0.22] | 0.91 [0.84, 0.96] |
| constant 0.72 (the base rate) | | 0.00 [0.00, 0.10] | 0.20 [0.17, 0.24] | 0.59 [0.52, 0.67] | 0.50 |
| constant 0.85 | | 0.13 [0.05, 0.21] | 0.22 [0.16, 0.28] | 0.65 [0.51, 0.79] | 0.50 |

Always answering commission reconciliation gets 45/79 top-1. Always staying quiet gets 31/110 outcomes right.

Outcome against tier (offer / ask / quiet), all 110:

| method | high (79) | ambiguous (15) | none (16) | offers right | right outcome |
|---|---|---|---|---|---|
| Encore, confidence rule alone (verdict) | 69 / 0 / 10 | 4 / 0 / 11 | 0 / 0 / 16 | 69/73 | 96/110 |
| Encore, live desk path (headline mode) | 0 / 35 / 44 | 0 / 1 / 14 | 0 / 0 / 16 | 0/0 | 31/110 |
| Encore, live path, minimal steps for her processes | 26 / 35 / 18 | 2 / 1 / 12 | 0 / 0 / 16 | 26/28 | 55/110 |
| Team matcher, verbal, gpt-4.1 | 79 / 0 / 0 | 6 / 0 / 9 | 0 / 0 / 16 | 79/85 | 104/110 |
| Team matcher, verbal, gpt-6-luna | 79 / 0 / 0 | 1 / 0 / 14 | 0 / 0 / 16 | 79/80 | 109/110 |
| Cedarbridge rules | 72 / 0 / 7 | 3 / 0 / 12 | 0 / 0 / 16 | 72/75 | 100/110 |

"Right outcome" means the right offer on a high case and no offer on the others. Asking on an ambiguous case counts as right.

![reliability](../out/figures/calibration_reliability.png)

![confidence per tier](../out/figures/calibration_tiers.png)

![risk and coverage](../out/figures/calibration_risk_coverage.png)

![by dimension](../out/figures/calibration_dimensions.png)

## What it means

Encore's confidence holds up on data it never saw. When its act confidence is above 0.9 it is right on 69 of 73 (95%), and its confidence puts high cases above the rest with AUROC 0.94. That is well clear of the keyword baseline (ECE 0.20) and of any constant. It is not better than the team matcher's self-reported number here, though. On this set the verbal confidence is as good or better on every metric, and with gpt-6-luna it is close to perfect. So we cannot claim from these scenarios that log-probabilities beat a number the model writes down. The verbal number works because the task is easy for that matcher. With gpt-6-luna it never says anything between 0.78 and 0.94, and it gets nearly every case right, so a switch between 0 and 0.95 is all it needs. The data cannot tell honest uncertainty from a confident switch, because there are almost no hard cases left.

The constant 85 of the rules is right 72 of 75 times when it fires, so on this set it is a fair number for that event. It carries no ranking at all, though. It can only take the values 85 and 0, so a threshold cannot trade coverage for accuracy (the purple line in the risk plot).

## Where Encore's confidence is off

P(top process) alone is not a confidence that anything should happen. It is a forced choice, and it says 0.97 on average even for the none and ambiguous cases (ECE 0.25 over all 110). That is by design, since the gate is what says "none". It does mean P(top) must never be shown to anyone on its own.

The log-probabilities saturate. 65 of the 110 scenarios get an act confidence of 1.000, so the threshold cannot rank inside that group. That is why Encore's risk curve starts at 59% coverage.

The gate is too sure on 4 ambiguous cases, and it offers them: 93 (return acknowledgement, no refund asked), 95 (premium report without commission data), 107 (payment dispute) and 109 (premium adjustment). Two of them sit at 1.00. In 109 the top answer is our own commission clawback process, which Elsa's three-process world does not have, so that one is arguably a label question rather than an error.

The gate is too unsure on refunds: 8 of the 17 refund cases fall below 0.9, some as low as 0.04. The judge is told it works at "the finance desk of an insurance broker", and a consumer asking for money back on a blender does not fit that desk. This is a domain mismatch in our state description, not something we can fix on this data without tuning on it.

The live desk path makes no offers at all here, even though the confidence picks the right process in 69 cases. Every one of those is stopped by a later check, not by the confidence. On 35 reconciliations it asks which column holds a value, because her column names are new to it. 8 reconciliations have no readable attachment (body-only or scanned). Her invoice and refund processes have no steps, so "too little left to hand over" blocks them. With one stand-in step per SOP sentence, 26 of 28 offers are right.

## Caveats

The team matcher has an easier and closer-fitting job. It chooses between Elsa's three processes, while Encore chooses between eight, six of them ours. Its prompt and corpus were written in the same push as her first scenarios, and its prompt names the policy-renewal trap that several C scenarios use. This set is a clean test for Encore, but not quite for the team matcher.

Elsa's tier ambiguous means "ask which process". No method ever asks that on this set. The team matcher and the rules go quiet, and Encore's single ask on an ambiguous case is a column question. We counted quiet as acceptable on ambiguous cases. Under the strict reading every method misses all 15.

The gpt-6-luna run of the team matcher drops `temperature=0` because the model refuses it, so that run is sampled. Each method ran once, and the bootstrap only covers scenario sampling, not run-to-run noise.

There are only 31 cases that should not be acted on, and most bins of the reliability diagram hold fewer than 5 scenarios. Nearly all of the ECE comes from the two ends.

## Log-probabilities against a written number, with everything else held fixed

The comparison above is confounded: the team matcher picks from 3 processes and Encore from 8, and its prompt was written alongside Elsa's data. So we ran Encore's own process question a second time and changed only how the confidence is read out. Same model (gpt-6-luna), same state, same six look-alike finance processes, same recorded moments, same order reversal, same pooling with the frozen settings (`eval/fitted_desk_openai_v5.json`). `judge.VerbalJudge` uses the log-prob judge's prompt, except the model answers "letter, space, confidence 0 to 100". The number goes to the answered option and the rest is shared evenly. The log-probability side is the saved run on the same moments: fresh from `match_openai_fresh_v5.json` and sealed from `match_openai_sealed_after_gate09.json`, copied to `out/logprob_*.json`. Its answer before pooling is recovered exactly by undoing the pooling (re-pooling it reproduces the saved P(top) to 2e-16). Langfuse tracing was off. Each moment was asked once. Two of the 812 written answers (406 moments, two orders each) could not be parsed and count as a flat answer. Scored moments are those with a process and clear evidence. Intervals come from a bootstrap over cases. Code: `scripts/verbal_vs_logprob.py` for the run and `scripts/calibration_verbal.py` for the analysis. Output: `out/verbal_vs_logprob_{fresh,sealed}.json` and `out/calibration_verbal.txt`.

| split, level | method | top-1 | ECE | Brier | AUROC right vs wrong | share at P >= 0.999 |
|---|---|---|---|---|---|---|
| fresh, before pooling | log-prob | 220/220 | 0.01 [0.00, 0.03] | 0.00 | n/a (no errors) | 90% [80, 97] |
| fresh, before pooling | written | 220/220 | 0.01 [0.01, 0.02] | 0.00 | n/a | 37% [27, 46] |
| fresh, after pooling | log-prob | 220/220 | 0.00 | 0.00 | n/a | 92% |
| fresh, after pooling | written | 220/220 | 0.00 | 0.00 | n/a | 98% |
| sealed, before pooling | log-prob | 118/121 | 0.01 [0.01, 0.05] | 0.01 | 0.99 [0.96, 1.00] | 84% [71, 95] |
| sealed, before pooling | written | 119/121 | 0.03 [0.01, 0.05] | 0.01 | 1.00 [1.00, 1.00] | 18% [8, 31] |
| sealed, after pooling | log-prob | 117/121 | 0.02 [0.01, 0.05] | 0.02 | 0.99 [0.95, 1.00] | 88% |
| sealed, after pooling | written | 118/121 | 0.02 [0.00, 0.06] | 0.02 | 0.99 [0.97, 1.00] | 94% |

Next we kept the frozen gate (the saved log-prob gate for both methods) and the include threshold of 0.9, and let only P(top process) change. On fresh, log-prob makes 200 offers with 1 for the wrong process, and the written number makes 202 offers, also with 1 wrong. On sealed, log-prob makes 115 offers (9 wrong process, 3 where no process applies) and the written number makes 116 (8 wrong, 3). Both reach a right offer in the same cases (20 on fresh, 13 on sealed).

![log-prob vs written number](../out/figures/calibration_verbal_vs_logprob.png)

On a fair footing the two are indistinguishable. Accuracy, calibration error, Brier, AUROC and the offers all agree within a moment or two, and every interval overlaps. The process question is too easy for either method on these splits. Fresh has no process errors at all, and sealed has 2 to 4, so a calibration difference could not show up even if one existed. The one clear difference is saturation. The bare log-probabilities sit at 0.999 or above on 84 to 90% of moments, while the written number does so on only 18 to 37%. So the written number keeps more room to rank moments. That advantage disappears once the desk pools with the prior (the judged answer is squared), which pushes the written number to 94 to 98% saturation, more than the log-probabilities. We therefore cannot claim log-probabilities are more honest than a written number for this question. What we can claim is that the log-probability confidence is well calibrated where it has been tested. The only real calibration problems we found are on Elsa's set: the gate's domain mismatch on refunds and the forced-choice P(top), not the process confidence itself.

## Fixing the live path on Elsa's scenarios

Her data had been seen by then, so we split it before changing anything. Odd scenario numbers are dev and even numbers are test (`eval/elsa_split.json`, committed first). We diagnosed and fixed on dev only and scored test once with the final code. The split came out lopsided: all 15 ambiguous cases are odd and all 16 none cases are even, so dev has no none cases and test has no ambiguous ones.

**What was actually blocking offers (dev).** Her unfamiliar headers were not the problem. The column question already shows three sample values per column, and it mapped "Contract ID", "Written premium" and "Producer earnings" correctly every time. Every one of the 19 reconciliation asks on dev was about the agent, and none of her 110 statements has an agent column. The judge rightly said "none of these columns", and our process then asked the clerk. The other blockers were her invoice and refund processes having no steps (too little left to hand over), statements pasted into the email body (no attachment), and, once a body table was read, a month named without a year ("the November figures"), which our never-type-a-blank rule stops on.

**What changed.**

1. `corpus/commission_reconciliation.json`, `encore/sop.py` and `encore/matcher.py`. A row field can be marked optional, and only the agent is. When the judge is at least 0.9 sure the file has no such column, the field is left empty instead of asked. A field the judge is merely unsure about is still asked, and the second look is unchanged. Switch: `ENCORE_OPTIONAL_ABSENT`, on by default.
2. `encore/scenarios.py`. Her two processes now get one step per sentence of her own SOP file as the default path (`--her-steps minimal`). The old behaviour is `--her-steps none`.
3. `encore/scenarios.py`. When an email has no attachment, a table pasted into the body is read with the same table rule as a PDF (`body_table`, switch `ENCORE_BODY_TABLE`, on by default). Scanned or unreadable PDFs are not replaced and stay quiet.
4. `encore/sop.py`. A month named without a year takes the year of the email's date: the latest such month not after the date (`month_without_year`, switch `ENCORE_MONTH_FROM_DATE`, on by default). Only capitalised month names count, so "may" in a sentence is not read as May.

No threshold, wording or prompt changed. Settings are `eval/fitted_desk_openai_v5.json` for her scenarios and `eval/fitted_desk_openai.json` for the desk regression. Langfuse tracing was off.

Live path, offers right / wrong, asks and quiet by tier. "Before" is the saved elsa110 run.

| half | run | high (40 dev, 39 test) | ambiguous (15, dev only) | none (16, test only) | wrong fills |
|---|---|---|---|---|---|
| dev | before | 0 / 0, ask 19, quiet 21 | 0 / 0, ask 1, quiet 14 | | 0 |
| dev | after | 33 / 0, ask 0, quiet 7 | 0 / 1, ask 1, quiet 13 | | 0 |
| test | before | 0 / 0, ask 16, quiet 23 | | 0 / 0, quiet 16 | 0 |
| test | after (scored once) | **32 / 0, ask 1, quiet 6** | | **0 / 0, quiet 16** | **0** |

A fill counts as wrong when a value lands in a column that cannot hold it. That means any agent fill (no file has an agent column), a premium or commission column whose values are not money, a commission not below the premium on every row, or a policy number in a money column. With the old stand-in steps alone, the high tier got 12 (dev) and 14 (test) right offers, so most of the gain comes from the agent fix.

On test, 7 high cases are still not offered. 4 are gate misses: 3 refunds and the scanned scenario 64. That is the refund domain mismatch described above, which we did not touch. 1 is scenario 06, a body table with no premium column: it asks about the premium, which is the right call. 1 is the scanned scenario 78, which has no readable attachment. 1 is scenario 72, which stops on a missing value. The one wrong offer on dev is scenario 107, a payment dispute the gate is sure is a refund. It was already a wrong offer before the fixes.

Regression check on our own desk cases with the frozen settings, handovers right / wrong / missed:

| split | before (saved report) | after (all fixes on) |
|---|---|---|
| fresh (24 cases, 18 should hand over) | 15 / 1 / 2 | 16 / 0 / 2 |
| sealed (20 cases, 13 should hand over) | 10 / 5 / 0 | 10 / 5 / 0 |

No wrong offers were added, so the switches default to on. On fresh, the one case that was a wrong handover in the saved report and in all three earlier repeats (Hollins, two commission columns) is now right after one question. Those repeats gave 15/1/2, 16/1/1 and 15/1/2, so the right count moves by one between runs anyway. Each "after" figure is a single run. Outputs: `out/scenarios_openai_v5_elsa_{dev,test}_fix.json`, `out/scenarios_openai_v5_elsa_dev_fix1.json` (dev before the month fix), `out/match_openai_{fresh,sealed}_{optabsent,allfixes}.json`, `out/regress_*.txt` and `out/elsa_livepath.{json,txt}` (`scripts/elsa_livepath.py`). The test suite still has the failures it had before these changes: four scenario tests that expect 11 scenarios, and one Cedarbridge test. The new tests pass.

![live path before and after](../out/figures/calibration_livepath_fix.png)
