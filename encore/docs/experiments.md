# Experiments: how accurate and how well calibrated are the matcher's probabilities?

Everything here is computed from stored evaluation files; the script makes no model calls. The fresh split, the evidence ablation and the column variant were judged separately with frozen v5 settings. The script is `scripts/experiments.py`, and `python3 scripts/experiments.py` reproduces every figure and `out/figures/summary.json` in about 35 seconds. It needs a Python with matplotlib and pydantic, and the uv environment has no matplotlib.

The script reads:

- `eval/traces.jsonl`, for labels and page context;
- `desk/data/*.json`, for the expected rows and column mapping that the handover replay checks against;
- `out/match_{stub,openai_v1..v5}.json`;
- `out/match_{stub_fresh,openai_fresh_v1,openai_fresh_v5}.json`;
- `out/match_openai_hide-*.json` and `out/match_openai_absent.json`;
- `out/scenarios_{stub,openai_v1,openai_v5,openai_v5_absent}.json`.

`out/` is in `.gitignore`. The figures below only show up in the repository if `out/figures/` is force-added.

## Headline: 24 fresh cases, never tuned on

![headline](../out/figures/headline_splits.png)

This figure asks whether the results hold on material nobody tuned on or looked at. The fresh split has 24 new desk cases written in a new style, with detours, lookalike subjects, threads and unseen headers: 237 moments, 220 of them scored for process, 18 cases that should hand over. They were scored with frozen settings. Intervals are 95 % bootstraps over cases (2000 resamples), and Wilson intervals for handover counts.

| fresh (24 cases) | keyword baseline | OpenAI v1 | OpenAI v5 |
|---|---|---|---|
| process top-1 (220 moments) | 0.69 [0.49, 0.87] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| handovers right / wrong / missed, of 18 | 7 / 0 / 11 | 16 / 1 / 1 | 15 / 1 / 2 |
| right of should, Wilson 95 % | 0.39 [0.20, 0.61] | 0.89 [0.67, 0.97] | 0.83 [0.61, 0.94] |
| work handed over | 0.36 [0.16, 0.58] | 0.76 [0.61, 0.88] | 0.76 [0.59, 0.91] |
| gate accuracy at operating threshold ("always yes" 0.93) | 0.50 [0.30, 0.69] | 0.62 [0.51, 0.73] | 0.92 [0.82, 0.98] |
| gate ECE | 0.407 | 0.312 | 0.032 |

- **The baseline was riding our own templates.** Its process top-1 falls from 0.96 (held-out) to 0.69 on fresh. The model stays at 1.00 on fresh.
- **v1 and v5 cannot be told apart on handovers.** The paired bootstrap of v5 minus v1 is -0.06 [-0.19, 0.00] for handovers right and +0.01 [-0.12, 0.10] for work handed over.
- **v5 is better on the gate.** Gate accuracy at threshold is +0.30 [0.20, 0.40] over v1, and v5 stays calibrated on fresh (ECE 0.032 against v1's 0.312). Even so, it is still level with "always yes" (0.92 against 0.93).
- **Both wordings make the same wrong offer:** fresh-ambig-recon-hollins-two-commissions. The process is right, but the commission column is read as "Gross earnings" with p = 0.9995 when the answer is "Net earnings". That is an overconfident column answer.
- **Misses.** v5 misses fresh-onboarding-quarrington-vague-unseen, as v1 does, and also fresh-invoice-corriemoor-commission-subject.
- **The gate's first false yes.** At click 1 of fresh-invoice-corriemoor-commission-subject (subject "November commission paperwork", true process premium invoice), v5 gives gate 1.00 and puts `commission_reconciliation` on top at 1.00. Only "attachment not open" stopped a wrong offer. That moment is labelled not clear, so it does not count against the 1.00 process top-1. Fresh has 17 not-clear moments. v5's specificity is 16/17 at 0.9 and 15/17 at 0.5; the other false yes is gullstone click 1, at 0.73.

The robustness of the verdict stage to reworded scenario emails is covered separately by another agent, in [robustness.md](robustness.md) and `out/figures/robustness.png`. There, the OpenAI judge scores 34/40 on reworded emails against 28/40 for the Cedarbridge rules, and 4/4 on refusals against 0/4. It is not redone here.

## Data and what it can support

- **The desk.** There are 21 scripted cases and 192 judged moments (one per click): 13 tune cases with 119 moments, and 8 held-out cases with 73 moments. The 24 fresh cases (237 moments) are scored only through their own match files. Sections 1 to 9 are about the original 21 cases unless they say "fresh".
- **The process question** is scored only on moments where the evidence is clear and the case needs a process. That gives 112 tune moments and 68 held-out moments. The 68 held-out moments come from only 7 emails: recon-vague-pdf 16, recon-quillon-unseen 14, invoice-marlowe-oct 11, clawback-tessaly-oct 9, dispute-calderfinch-hard 8, onboarding-lanternfield 7, inforeq-northwind-address 3. Moments within one case are strongly correlated, so every interval below resamples cases, not moments.
- **The gate** has only 12 "not yet clear" moments in all (7 tune, 5 held-out). Each is click 0 of a hard case or a click on a "none" email. The rule "clear unless the case is none, or it is click 0 of a hard case" reproduces the label on all 192 of 192 moments.
- **Handovers.** 6 held-out cases should hand over, and 10 tune cases.
- **Held-out is not clean for wordings.** The held-out split and the outside scenarios were looked at while wording v5 was written. When wordings are compared below, held-out is called **dev**. v5 was not chosen by the tune-only selection rule. That rule picked v1 among v1 to v4, and v5 was added afterwards from reading the failures.
- **Single runs.** Each wording was run once. The process question is word-for-word identical in all five runs, yet held-out process top-1 moves between 0.985 and 1.000 (one moment of 68), and tune between 0.991 and 1.000. Treat differences of that size as noise.
- **Stored data.** The match files keep only `p_true`, `top`, `p_top` and `p_working` per moment. They do not keep the full process distribution, the raw judge output or the column answers.

## 1. Reliability (calibration)

![reliability](../out/figures/reliability.png)

This figure asks whether a stated probability matches how often the system is right. For the gate, wording v5 is close to the diagonal, with ECE 0.030 on tune (n=119) and 0.015 on held-out (n=73). v1 has ECE 0.240 and 0.149, and the keyword baseline 0.391 and 0.279. Both are under-confident: they say "no" with low probability on moments that are clear. The process answers are almost all in the top bin (v5 ECE 0.016 tune, 0.015 held-out), so the middle of that curve rests on a handful of moments. The one held-out process error is overconfident: at clawback-tessaly-oct click 8, v5 puts 0.88 on `commission_dispute`. The gate's ECE mostly measures how well the model finds the many clear moments; the 12 negatives barely enter it. On the 24 fresh cases (right column), v5's gate stays calibrated at ECE 0.032, while v1 gets worse (0.312) and so does the baseline (0.407). Fresh process ECE is 0.004 for both OpenAI wordings and 0.167 for the baseline.

## 2. Belief over clicks (timing)

![belief over clicks](../out/figures/belief_over_clicks.png)

This figure asks when the system knows which process is under way, and when it speaks. In most cases P(true process) is near 1 from click 1 or 2. With v5, the gate rises with it, and every one of the 15 offers comes after click 2. v1 offered later in three cases: clawback-tessaly-oct at click 4, dispute-greyfriars-oct at 4 and invoice-marlowe-oct at 3. Click 2 is fixed by the script: the scripted clerk opens the email, then the attachment, and the plan cannot be offered before the attachment is open. So "offered after click 2" and the share of work handed over are partly a property of the script, not of the model. The one miss in both wordings is onboarding-thornbury-hard. Its gate is 0.48, 0.17 and 0.47 on clicks 2 to 4 and reaches 1.0 only at click 5, when 4 actions are left. That is too few to be worth a card.

## 3. Threshold sweep (safety margin)

![gate sweep](../out/figures/threshold_sweep_gate.png)
![include sweep](../out/figures/threshold_sweep_include.png)
![threshold surface](../out/figures/threshold_surface_v5.png)

This experiment asks how close the chosen thresholds sit to a cliff. Every moment was re-decided with the code's own replay (`matcheval.handover_metrics`, so `match_verdict`, `column_verdict` and `settle`) on decisions rebuilt from the stored probabilities. The rebuild reproduces the stored per-case outcome in 21 of 21 cases for each of v1 to v5. It also matches the code's own fit sweep on tune.

**No gate threshold from 0.05 to 0.999, and no include threshold from 0.3 to 0.999, produces a single wrong offer for v1 or v5.** For v5, all 25 settings of the fit grid tie on tune utility (8.29). The fitted (0.9, 0.9) is simply the strictest of the tied settings, not an optimum. On held-out, v5 is flat over the whole grid: 6 of 6 handed over at 91 % everywhere. Gates below 0.5, which lie outside the fit grid, would also catch the Thornbury miss on tune. v1 has a real edge: above gate 0.75 it starts losing work.

**Caveats.**

- A flat surface with no wrong offers means this data cannot show where wrong offers begin. It does not show that they never happen.
- Column answers were not stored. The replay uses the true column with probability 1, which the stored column scores support for OpenAI: top-1 1.00 and Brier below 1e-20 on both splits.
- The baseline is not replayed, because its column answers were not all right.

## 4. Ablation of the evidence sources (past runs vs judge)

![ablation](../out/figures/ablation.png)

This experiment asks what each source of evidence is worth. It uses the `ablation` block of the match files, with no extra calls. "Past runs only" picks the most frequent process every time, so its process top-1 (0.28 tune, 0.44 held-out) is simply the share of reconciliation moments. It is a majority-class baseline and never hands over. For OpenAI v5, "judge only" and "both" give identical numbers: 1.00 and 0.99 top-1, with 9/0/1 and 6/0/0 right/wrong/missed. Adding the run counts changes nothing measurable here. For the baseline, the fitted "both" is a=0, b=2, which uses no past runs and only squares the judge. That sharpening alone takes it from 0 to 4 of 6 held-out handovers, because more answers clear include 0.9.

## 5. Evidence ablation: hiding parts of the screen

![evidence ablation](../out/figures/evidence_ablation.png)

This experiment asks which part of the screen the model actually uses. It was one OpenAI v5 run per condition with frozen settings, the same 192 moments, and labels unchanged. **The attachment carries the signal.** Hiding it drops tune process top-1 from 1.00 to 0.84 and gate accuracy from 0.97 to 0.72; on held-out, from 0.99 to 0.99 and from 1.00 to 0.79. **The clerk's recent clicks add nothing.** Hiding them leaves every number within the noise floor, because the scripted clerk takes no detours and the clicks only repeat what is on screen. Hiding the email body changes almost nothing: tune 10/0/0 against 9/0/1, which is the Thornbury case flipping and inside single-run noise. With the attachment hidden, handovers are 0 by design, because `settle` refuses to offer while no attachment is open. That bar is marked "not possible by design", not counted as misses.

## 6. Wording comparison, v1 to v5

![wordings](../out/figures/wording_v1_to_v5.png)

This experiment asks whether the gate wording matters and whether v5 is better. Gate Brier falls from 0.322 (v1) to 0.027 (v5) on tune, and from 0.164 to 0.010 on dev. Gate accuracy at p ≥ 0.5 rises from 0.81 to 0.97 (tune) and from 0.88 to 1.00 (dev). v3 and v4 are much worse than either, at 0.18 to 0.33. Handover counts and work handed over are the same for v1 and v5 on both splits: 9/0/1 at 83 % on tune and 6/0/0 at 91 % on dev. v5 offers earlier, but that does not change the share once the attachment is open. The orange band is the run-to-run spread of the identical process question. The process differences between wordings sit inside it. The gate differences are far outside it.

## 7. The gate at its operating threshold, against trivial baselines

![gate operating point](../out/figures/gate_operating_point.png)

This experiment asks whether the gate beats rules that need no model, at the threshold it actually runs at. At gate 0.9, v5 scores:

| split | v5 at 0.9 | "always yes" |
|---|---|---|
| tune | 0.93 [0.87, 0.97] | 0.94 [0.88, 0.97] |
| held-out | 0.96 [0.89, 0.99] | 0.93 [0.85, 0.97] |

The intervals overlap, so v5 is level with "always yes". The two-line label rule scores 1.00 everywhere, because it is how the labels were made. The gate's only edge over "always yes" is specificity: 12 of 12 not-clear moments said no (Wilson 95 % lower bound 0.76; 0.57 on the 5 held-out ones), against 0 of 12 for "always yes". On fresh it is 0.92 [0.88, 0.95] against 0.93 [0.89, 0.96], with specificity 16/17 [0.73, 0.99]. The one miss is the false yes described in the headline. Sensitivity at 0.9 is 0.93 (tune) and 0.96 (held-out), below the 0.96 and 1.00 at p ≥ 0.5. The 11 clear moments the strict threshold loses are:

- 6 on the three information-request cases, which are too short to hand over anyway;
- 4 on onboarding-thornbury-hard, the one real miss;
- 1 at click 1 of cancellation-lookalike, before the attachment is open.

So the strictness costs exactly one handover.

## 8. Intervals: how sure are we?

![bootstrap](../out/figures/bootstrap_heldout.png)

This section asks how wide the uncertainty is with 8 held-out cases. Intervals come from 2000 bootstrap resamples of cases, not moments, with seed 20261212. Wilson intervals are given for case counts, because a perfect score makes the bootstrap interval collapse to zero width.

| held-out (dev), 8 cases | baseline | OpenAI v1 | OpenAI v5 |
|---|---|---|---|
| handover decision correct (cases), Wilson 95 % | 6/8, [0.41, 0.93] | 8/8, [0.68, 1.00] | 8/8, [0.68, 1.00] |
| handovers right of those that should happen | 4/6, [0.30, 0.90] | 6/6, [0.61, 1.00] | 6/6, [0.61, 1.00] |
| work handed over, bootstrap 95 % | 0.61 [0.23, 0.93] | 0.91 [0.86, 0.95] | 0.91 [0.86, 0.95] |
| process top-1 (moments), bootstrap | 0.96 [0.81, 1.00] | 0.99 [0.95, 1.00] | 0.99 [0.95, 1.00] |
| gate accuracy at 0.5 (moments), bootstrap | 0.73 [0.34, 1.00] | 0.88 [0.69, 0.98] | 1.00 [1.00, 1.00] |

The paired bootstrap of v5 minus v1 gate accuracy is +0.12 [0.02, 0.31] on dev, +0.16 [0.05, 0.30] on tune and +0.15 [0.06, 0.25] on all 21 cases. It is the one v1 to v5 difference whose interval excludes zero. The paired difference in work handed over and in process top-1 is exactly 0.

**How wide this is.** 6 of 6 right is compatible with a true rate as low as 61 %, and 8 of 8 with one as low as 68 %. Eight held-out cases cannot tell v1 from v5 on handovers at all. They can only show that both beat the keyword baseline on work handed over, and even there the baseline's interval reaches 0.93.

**Outside scenarios.** These are 11 scenarios written by a teammate, never tuned on, with Wilson 95 % intervals. There are no wrong offers for any judge in any mode.

| mode | baseline | OpenAI v1 | OpenAI v5 |
|---|---|---|---|
| verdict only (match decision) | 8/11 [0.43, 0.90] | 8/11 [0.43, 0.90] | 10/11 [0.62, 0.98] |
| live path, her processes without steps | 4/11 [0.15, 0.65] | 7/11 [0.35, 0.85] | 7/11 [0.35, 0.85] |
| live path, minimal steps | 4/11 [0.15, 0.65] | 8/11 [0.43, 0.90] | 8/11 [0.43, 0.90] |

**The intervals of v1 and v5 overlap in every mode.** v5's live 7/11 also counts three offers that filled the agent with the policyholder's name; section 9 has the details. On the verdict, v5 gets 10 against v1's 8, but the intervals overlap heavily. On the live path the two are equal. Three of v5's four live-path misses come from the plan side, not the matcher:

- "too little left" when no steps are known (scenario_02);
- an attachment the desk could not open (scenario_06);
- a close-call column question (scenario_04).

The fourth is the gate at 0.53 on scenario_03. The README's earlier "v1 6 of 10" was on a previous 10-scenario set and is not recomputable from the current files.

**Run-to-run noise on one scenario.** An earlier v5 scenario file, which I read before it was regenerated at 19:30, had p(gate) 0.97 on scenario_03 (refund). The current file has 0.53 for the same scenario, wording and settings. That is a single observation, but it shows the gate probability of one model call can move by 0.4 between runs.

## 9. A "none of these columns" answer for the column question

![column absent trade-off](../out/figures/column_absent_tradeoff.png)

This experiment asks what happens if the column question may answer "this file has no such column" (`ENCORE_COLUMN_ABSENT`, now the default). The results come from `out/match_openai_absent.json` (desk, frozen v5 settings) and `out/scenarios_openai_v5_absent.json` (11 scenarios, live path without steps). A wrong field fill is counted when an offered plan maps the Agent field to a column whose header names the insured customer: Policyholder Name, Name or Insured name. That is a reading of the header text. The scenario PDFs were not opened.

| live path, 11 scenarios | right offers | wrong field fills | asks | strict score |
|---|---|---|---|---|
| v5, the column must be one of the file's | 3 | 3 (scenario_01, 05, 07) | 1 | 7/11 |
| v5 + "none of these columns" | 0 | 0 | 4 (scenario_01, 04, 05, 07) | 4/11 |

Before the change, all three right offers on commission PDFs filled the agent with the policyholder's name. So the earlier 7/11 overstated the live result. Counting those fills as wrong, the score was already 4/11 before the change, and the trade is 3 wrong fills against 3 extra questions. On the desk the cost is small:

- tune column top-1 goes from 1.000 to 0.989 (268 column answers);
- tune gets 1 ask more than before (1 against 0);
- held-out does not change (column top-1 1.000, no asks);
- handovers are the same (9/0/1 tune, 6/0/0 held-out, work handed over 83 % and 91 %).

The trade rests on 4 scenarios of a single run, so it shows the mechanism, not a rate.

## 10. Not computable from the stored data

- **Order averaging.** Only the order-averaged judge output reaches the match files. The two option orders were never stored separately, so the effect of averaging cannot be measured without new calls.
- **Prior weight vs judge weight surface.** `repool` needs the raw judge distribution and the prior for every option. The match files keep only the pooled `p_true` and `p_top`. Only the three points of the ablation block exist, and the fitted point for OpenAI is a=1, b=2.
- **Process Brier recomputed.** This needs the full distribution, so the stored values are reported instead.
- **Threshold sweep for the baseline.** Its column answers were not stored and are not all right (0.67 to 0.69 on unseen headers).

## What is worrying

1. **The safety claim breaks on fresh material.** On the original 21 cases no threshold setting produces a wrong offer and the gate never says yes early. On the 24 fresh cases, both wordings make one wrong offer, from an overconfident column answer (Gross vs Net earnings, p = 0.9995). The v5 gate also says yes at 1.00 on a lookalike subject while the process answer is confidently wrong (fresh-invoice-corriemoor click 1). The flat threshold surface on the old cases told us nothing about this.
2. **The v5 gate no longer guards against process drift.** At clawback-tessaly-oct click 8, v5 gives gate 1.0 while the process answer is wrong at 0.88. v1's gate was 0.13 at that moment. The case had already been offered at click 2, so the replay counts nothing. In a run where that moment came first, include 0.9 would be the only guard left, with a margin of 0.02.
3. **The v5 gate said yes on an email that needs nothing.** On outside scenario_09, expected "none", v5's gate is 1.00. Only the include threshold held it back (top process `premium_invoice` at 0.76). scenario_10, also "none", has gate 0.63. Inside the original 21 desk cases the gate never said yes early, but outside them, in the scenarios and in the fresh cases, it already has.
4. **The fitted thresholds are tie-breaks, not optima.** The tune surface is flat, so "fitted on tune" carries no information about where the threshold should be.
5. **Held-out is small and was seen.** 8 cases (7 emails with a process) and 11 scenarios were seen while v5 was written. Every held-out handover number has a Wilson lower bound in the 60s.
