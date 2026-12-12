# Is the task too easy?

The process question on our original cases is easy, but the task as a whole is not. The stub's 96% on held-out comes from moments where the attachment is already open, on cases written in the cue lists' own words; on the fresh cases it falls to 69%, and it hands over only 8 of 16 original work items.

![difficulty](../out/figures/difficulty.png)

Numbers from `scripts/difficulty.py` (saved outputs only).

## Where the stub is right

On held-out, 62 of the 68 scored moments come after the attachment opens, and the stub gets all 62. Its three misses are among the six email-only moments. Across tune and held-out it scores 62% with only the email on screen and 94% once the file is open; on fresh, 53% and 71%. The OpenAI judge scores 99% to 100% in every phase on both sets.

## Shared vocabulary

The original cases use 39 of the 52 cue words, the fresh ones 25. A right-process cue sits in the subject of 8 of 19 original cases (7 of 21 fresh) and in the headers of 16 of 19 (14 of 21). The email alone puts the right process ahead on cue count in 6 of 19 original cases but 2 of 21 fresh ones. Part of the gap is by design: the fresh generator checks hard cases against the cue list.

## What is hard

- The gate. The stub's "is this work" answer is right 50% to 59% of the time in every phase. The model's weakest phase is email-only (87% on fresh), and at its 0.9 threshold it scores 92.0% on fresh, below the 92.8% of always saying yes.
- Unseen headers. Known columns map at 99.5% to 100% for both judges, unseen ones at 69% (stub) and 90% (model) over 213 fresh columns. On the six fresh unseen-header cases the stub hands over correctly once, the model four times.
- Lookalike and vague subjects. The stub gets 1 of 5 lookalike and 0 of 2 vague cases; the model 4 of 5 and 1 of 2.
- Detours barely matter: 9 of 9 handovers for the model, 6 of 9 for the stub.
- Refusals. No desk case has one. In the rewrite set the stub gets 1 of 4, the model 4 of 4.
- Asking. In the two fresh cases with two candidate columns the model never asks and makes its only wrong fresh offer. The stub asks once.

So 96% shows that the columns give the process away once the file is open. It says nothing about deciding when to step in, reading refusals, mapping new headers or asking, and on those the stub is near chance.
