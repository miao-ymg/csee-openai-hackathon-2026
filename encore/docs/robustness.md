# Robustness: the same emails, reworded

We took Elsa's 11 scenarios (`data/synthetic_data`) and wrote 40 rewrites by hand, 3 to 5 per
scenario. Each rewrite keeps the original attachment and has a gold label (offer with a named process,
ask, or quiet) with a one-line reason. Four rewrites are refusals or withdrawals, and they change the
right answer. We then ran three deciders on the originals and on the rewrites. The auditor's five
earlier probes are scored as a separate group.

- **Cedarbridge offline rules**: `offline.assess` and then `matcher.decide`, called the way
  `run_eval.py --offline` calls them (pypdf text of the attachment).
- **Encore + OpenAI judge**: the live desk path from `encore/scenarios.py`, in its default `live`
  mode with her steps set to `none`. Wording v5, frozen settings `eval/fitted_desk_openai_v5.json`
  (gate 0.9, include 0.9). These settings were fitted on our own desk traces only.
- **Encore + keyword stub**: the same path with `make_judge("stub")` and `eval/fitted_desk_stub.json`.

We also score the same Encore judge answers one step earlier, at `matcher.match_verdict` (the
"verdict only" rows, which is `scenarios.py --mode verdict`). These are not separate runs. They show
what the judge recognised before the live desk checks (column questions, attachment open, values,
enough actions left) decided whether to show a card.

![robustness](../out/figures/robustness.png)

## Headline

A decision counts as right only when both the decision and the process are right. Brackets give the
Wilson 95% interval.

| Decider | Originals (11) | Rewrites (40) | False offers (of 40) | Missed offers (of 23) | Auditor probes (5) |
|---|---|---|---|---|---|
| Cedarbridge offline rules | 11/11 (0.74-1.00) | 28/40 = 0.70 (0.55-0.82) | 6 | 6 | 0/5 |
| Encore + OpenAI, live path | 3/11 (0.10-0.57) | 13/40 = 0.33 (0.20-0.48) | 0 | 23 | 2/5 |
| Encore + keyword stub, live path | 3/11 (0.10-0.57) | 13/40 = 0.33 (0.20-0.48) | 0 | 23 | 2/5 |
| Encore + OpenAI, verdict only | 9/11 (0.52-0.95) | 34/40 = 0.85 (0.71-0.93) | 1 | 1 | 3/5 |
| Encore + stub, verdict only | 7/11 (0.35-0.85) | 21/40 = 0.53 (0.38-0.67) | 6 | 10 | 2/5 |

Of the 40 rewrites, 23 should get an offer, 4 should get an ask and 13 should stay quiet.

Accuracy per kind of rewrite (right / n):

| Kind | n | Cedarbridge | OpenAI live | Stub live | OpenAI verdict | Stub verdict |
|---|---|---|---|---|---|---|
| paraphrase | 7 | 6 | 1 | 1 | 5 | 4 |
| number format | 5 | 2 | 1 | 1 | 3 | 1 |
| missing ID | 3 | 2 | 0 | 0 | 2 | 0 |
| negation / refusal | 4 | **0** | 3 | 3 | 4 | 1 |
| look-alike keywords | 6 | 5 | 4 | 4 | 6 | 3 |
| forwarded | 4 | 4 | 1 | 1 | 4 | 4 |
| typos | 3 | 1 | 0 | 0 | 2 | 1 |
| terse / formal | 8 | 8 | 3 | 3 | 8 | 7 |

What this shows:

1. **Cedarbridge breaks on refusals and on number formats.** It gets every original right, but it
   gets all four refusals or withdrawals wrong. On three of them it offers the process that was
   refused, and those are 3 of its 6 false offers. The other 3 false offers are one-process offers
   on two-item emails where the person should choose. It went quiet on whole-dollar and
   decimal-comma amounts. Of the 36 rewrites that keep their label and whose source
   it got right, 8 flipped to wrong.
2. **The Encore live path makes no offer on any of the 56 emails, with either judge.** This is not a
   wording effect: it also offers nothing on the originals. Every right answer it gets is a "quiet".
   The live and stub rows are identical for this reason. The desk checks after the judge stop every
   offer:
   - commission statements with a PDF get a column question card (`close_call_column`), which names
     the right process (12 rewrites, 4 originals);
   - Elsa's invoice and refund processes have no steps in our corpus, so they stop at
     `too_little_left`;
   - the commission process needs an attachment, so commission figures written in the email body stop
     at `attachment_not_open`.
3. **The OpenAI judge itself is the most robust component we measured.** At the verdict, it has 34/40
   right, 1 false offer and 1 missed offer, and it is right on all 4 refusals and all 6 look-alikes.
   Of its 6 errors, 4 are emails where the right answer is "ask", and the verdict cannot ask by
   construction. On the 36 rewrites whose gold is offer or quiet, it has 34 right. Its interval
   (0.71-0.93) overlaps Cedarbridge's (0.55-0.82), so on 40 items this is a lead, not a proven gap.
4. **The keyword stub is fooled by keywords, as you would expect.** At the verdict it would offer
   commission reconciliation on a withdrawn statement, on a "copy for your records" email, on a
   brochure that quotes an old statement, and on a renewal that says commissions are not shown. On
   the live path the later checks stop all of these, so its zero false offers are partly luck.

## Most instructive failures

### Cedarbridge offline rules

1. **r01d, withdrawn statement.** "Please disregard the attached November statement ... Do not post
   these amounts." Cedarbridge offers commission reconciliation, because the rule only looks for policy
   rows and the word "commission". Nothing in it reads a negation.
2. **r03c, refund refused.** An internal note says "we will not issue a refund. No action needed."
   Cedarbridge offers a refund, because the word "refund" and an order number are both present. The
   auditor's probe a5 fails the same way.
3. **r06a / r06b, whole dollars and decimal commas.** The same five commission rows written as `$112`
   or `112,40 $` get "quiet". The policy-row pattern requires a `.dd` decimal. The `USD 1,112.40` form
   (r06c) passes.
4. **r03a, a refund request without the word "refund".** "Could you please put the $86.39 back on my
   card?" gets "quiet". With "refund" spelled `refnd` (r03d, typos), it is also quiet.
5. **r11b and r11d, the two-item email.** With whole dollars, the commission rows vanish and
   Cedarbridge offers the invoice alone. With `invoce`, it offers commission alone. Either way it
   commits to one item where the person was asked to choose.

### Encore + OpenAI judge

1. **Commission statements with a PDF (r01a-c, r04a-c, r05a-c, r07a-c and 4 originals).** The judge
   puts commission reconciliation on top at p = 1.00 and the verdict is "offer". Then a column
   question about which column holds a field lands below the 0.9 include threshold, so the card asks
   instead of offering. This is unstable without any rewording: in the recorded run
   (`out/scenarios_openai_v5.txt`), scenarios 01, 05 and 07 were offers. In this run, on identical
   inputs, they were asks.
2. **Invoices (r02a-d, scenario_02).** The process is recognised at p = 1.00 every time, but the live
   path stays quiet with `too_little_left`. Elsa's invoice process has no steps, so Encore cannot count
   five actions to hand over. This is a corpus gap, not a reading error.
3. **Refund wording moves the gate (r03a, scenario_03).** The process is refund at p = 1.00, but
   the "is the person working on one process" gate gives 0.55 when the email avoids the word
   "refund" (r03a) and 0.47 on the original. Both are under 0.9, so the result is quiet. The missing-ID
   and typo versions pass the gate (1.00) and then stop at `too_little_left`. This is the clearest case
   of the judge itself being sensitive to wording.
4. **r11c: the invoice is done and only commission is left.** The verdict gets this right (offer
   commission, gate 1.00). The live path then goes quiet with `attachment_not_open`, because the
   figures are inline. The two-item rewrites (r11a, r11b, r11d, r11e) are all quiet where an ask
   was wanted.
5. **r09d, its one false offer at the verdict.** A renewal notice that states "the updated premium is
   USD 1,486 per year" is judged to be one of our processes (`information_request`, p = 0.93). The
   live path stopped it at `too_little_left`.

### Encore + keyword stub

1. **r08c and r09a make the live path crash.** In r08c a brochure email quotes an old commission
   row. In r09a a renewal mentions commissions. The stub's verdict offers commission on both. The
   live path then asks the column questions about a PDF that has no table (the brochure, the renewal
   notice), and `judge.top_and_margin` raises `IndexError` on the empty option list.
   `serve.match_moment` has the same lines, so the live desk would raise on these moments. Our
   script catches the error and scores it as quiet. This is a real bug, worth a guard: skip the column
   questions when the attachment has no columns.
2. **r01d and r06d, withdrawn or already posted.** The verdict offers commission. The live path is
   quiet only because of `cannot_read_attachment` (the stub cannot answer column questions) or
   `attachment_not_open`. It is right for the wrong reason.
3. **Auditor a4 (and r09a), a renewal that mentions commissions.** The sentence "Agent commissions
   are not shown on this notice" is enough for the verdict to offer commission. On a4 there is no
   attachment, so the live path stops at `attachment_not_open`.
4. **r02d, a formal invoice.** The verdict offers our `premium_invoice` process instead of Elsa's
   `vendor_invoice_processing`. On the live path this becomes a column question card for the wrong
   process. The other invoice rewrites tie at p ~ 0.50 and stay quiet.
5. **Number formats (r06a-c).** The stub recognises commission (p = 0.88) but never clears the gate.
   On the live path, every one of the 23 emails that needed an offer got none.

## Caveats

- **We wrote the rewrites ourselves, and the gold labels are our judgement.** We wrote them before
  running any decider and did not change them after seeing results. Still, the people who built one
  of the deciders wrote them. These labels are the most open to argument:
  - r06d: "already posted, copy for your records". We say quiet.
  - r01d: a withdrawn statement. We say quiet.
  - r11c: the invoice is done, so we say offer commission.
  - r04c: a stray quoted invoice header. We say offer commission.
  - scenario_11 and the two-item rewrites: we say ask. This follows the manifest tier "ambiguous" and
    Cedarbridge's own `run_eval.py`. Encore's `scenarios.py` scores scenario_11 as "none", where quiet
    counts as right; under that rule the Encore live originals would be 4/11.
- **The samples are small.** Each kind has 3 to 8 items and the intervals are wide. Most differences
  between kinds are inside the noise. The rewrites are not independent either: 3 to 5 come from each
  of 11 sources.
- **The attachments are unchanged.** Most rewrites keep a PDF that still carries the IDs and the
  table, so the PDF rescues Cedarbridge on "missing ID". The auditor's attachment-free probes show the
  other side: Cedarbridge gets 0/5 on them.
- **Cedarbridge's rules were written with these 11 scenarios in view**, so 11/11 on the originals is a
  ceiling, not an estimate.
- **The OpenAI judge ran once.** It is not deterministic near the 0.9 thresholds: three originals
  changed from offer to ask between the recorded run and this one.
- **The verdict-only rows cannot produce an ask**, so the 4 ask rewrites (and scenario_11) count
  against them automatically.
- **Elsa's two processes run with no steps** (`--her-steps none`, the `scenarios.py` default). With
  `minimal` steps, the invoice offers would likely get through. We did not run that variant.
- **The working tree had uncommitted edits by other agents** to `encore/matcher.py` and
  `encore/scenarios.py` when we ran (HEAD `e9d430e`). The only behaviour change in matcher.py sits
  behind `ENCORE_COLUMN_ABSENT`, which was unset. Langfuse tracing was switched off for these runs.

## Files

- Script: `encore/scripts/robustness.py` (`build`, `cedarbridge`, `encore --judge openai|stub`,
  `report`), run with `uv run --with pypdf --with matplotlib python scripts/robustness.py ...` from
  `encore/`.
- The set: `encore/out/robustness/rewrites.json` (every email, its gold label and the reason), plus
  scenario folders in Elsa's format under `encore/out/robustness/data/`.
- Raw decisions: `encore/out/robustness/results_{cedarbridge,openai,stub}.json`. Scores:
  `summary.json`, `per_item.json`, `report.txt`.
- Figure: `encore/out/figures/robustness.png`.
