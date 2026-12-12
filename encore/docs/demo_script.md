# Demo video and deck: material from the decision core

Working notes for whoever cuts the video and builds the deck. Everything here can be produced from this folder. The product name in the narration is left as "the companion" so the team can put its own name in.

## Clips

Record them from `encore/`:

```sh
uv run python scripts/record_demo.py --scene all --judge jev     # the takes for the video
uv run python scripts/record_demo.py --scene all                 # rehearsal, fixed answers, no key needed
```

Each run writes `out/demo/<scene>.mp4` (1280x860) and prints a timestamp for every mode change, which is what the narration is timed against. Trim the still seconds before "page loaded" in each clip. A take made with the default `scripted` judge must not go into the submitted video: it says "REHEARSAL" in the terminal for that reason.

| Clip | Length | What it shows |
|---|---|---|
| `main.mp4` | about 25 s | Nothing at load. The person scrolls to the reviews, the card appears, one question, the agent types the quotes, Enter, saved and read back. |
| `typing.mp4` | about 15 s | The person starts typing the description by hand. The card leaves on the first key and does not come back. |
| `escape.mp4` | about 10 s | The person presses Esc. The card stays away for the rest of the case, even when they scroll again. |
| terminal | about 15 s | `uv run encore eval --build --fit --ablate`, scrolled to the two tables. |

## Shot list (about 2 minutes)

| Time | On screen | Say |
|---|---|---|
| 0:00 | The request text over the product page | "Every week someone in merchandising gets this request: put what customers liked into the product's short description. It is always the same steps. Open the product, read the reviews, pick the good parts, paste them, save." |
| 0:12 | `main.mp4` from page load, person scrolling | "The companion sits in the tab and has seen this task done before. While the person is only looking at the product it shows nothing. It has no evidence yet that this is the task, and nothing to offer." |
| 0:25 | The card appears as the reviews come into view | "The moment the reviews are on screen it has what it needs. It cut the reviews into excerpts and asked a decision model one question per excerpt: is this worth quoting? The model answers with a probability, not with text, so a quote can only ever be the customer's exact words." |
| 0:40 | The question card | "Most excerpts are a clear yes or a clear no. This one is a close call, so it asks about that one and nothing else. If it were unsure about more than two, it would have stayed quiet." |
| 0:52 | The agent's cursor types into the field | "After the answer it does the work with real mouse and keyboard input. It finds the field on the page as it is now, it does not replay coordinates." |
| 1:03 | The check card with before and after | "Nothing is saved yet. The card shows the exact text before and after." |
| 1:10 | Enter, Save bar, done card | "On Enter it scrolls to the Save button, saves, and reads the field back to check that what was saved is what was shown." |
| 1:20 | `typing.mp4` | "If the person starts typing the description themselves, the card is gone on the first key. They are doing it by hand, so it gets out of the way." |
| 1:30 | `escape.mp4` | "One Esc and it stays silent for this case." |
| 1:38 | Terminal: evaluation tables | "Every threshold in that behaviour is fitted, not picked. We labelled NN decision moments, held some out, and scored the model's probabilities and the offers they lead to. A wrong offer costs three right ones." |
| 1:52 | Ablation table | "Each row takes one thing away: the request, the person's recent actions, the prior from past runs, the calibration. The drop in each row is what that piece of context adds." Name the two biggest drops from the real table; do not describe a drop the table does not show. |
| 2:05 | The original task result | "On the original task from the dataset, which it never saw during fitting, the saved description contains every excerpt the dataset's own check asks for." Say this only if the Jev take confirms it. |

## What to claim, and what not to

Safe to say today, because it is tested:

- The whole loop runs on the team's mockup page without changing its files, on the original task 544 reviews.
- Every quote is an exact excerpt of an approved review of the product on screen.
- Nothing is saved before Enter, and the saved field is read back and compared.
- The card leaves on the first keystroke; one Esc silences the case.
- The evaluation set has 23 cases, 252 labelled rows and 23 moments where an offer is possible; 9 of those moments are held out.

Not yet true, do not say it until the numbers exist:

- Anything about Jev's accuracy, calibration or speed. Nothing has run against the real model.
- "The model beats the baseline." The baseline row is known (below); the model row is empty.

## Numbers

Keyword baseline, no model (`--judge stub`), from the current evaluation set:

| | Tune | Held out |
|---|---|---|
| Excerpts judged right | 72% of 69 | 63% of 41 |
| Moments where an offer is possible (should act) | 14 (11) | 9 (6) |
| Offers made | 0 | 0 |
| Moments with a question (questions asked) | 8 (11) | 3 (3) |
| Stayed quiet | 6 | 6 |
| Missed (should have acted, said nothing) | 3 | 3 |

The same table for Jev goes next to it once `uv run encore eval --judge jev --build --fit --ablate` has run. The ablation table from that run is the second figure for the deck.

## Deck: the slides this part can fill

1. **The task.** The request, the five steps a person repeats, and the one judgement in the middle: which parts of a review are worth quoting.
2. **When it speaks.** A timeline of one run: quiet at load, quiet while only the product is open, card when the reviews are on screen, gone on the first keystroke. One line each on Tab, Enter and Esc.
3. **How it decides.** Excerpts are listed in code. The model returns a probability per excerpt and two gates. Past runs give a prior for the next step. Three fitted thresholds turn probabilities into offer, ask or quiet.
4. **How we know.** The two tables above: baseline against Jev, tune against held out, plus the ablation rows.
5. **What it refuses to do.** It never writes a quote, never saves without Enter, never asks more than two questions, never comes back after Esc.
6. **How it fits the rest.** The same judge is one HTTP call away for any other companion (`encore serve`), and the loop runs on a page nobody had to change.
