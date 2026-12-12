# Encore

Task autocomplete for knowledge work. Built for the Marble Cognition track of the CSEE x OpenAI Hackathon.

Encore sits in the browser tab where someone is working. It recognises a repeated task in progress, weighs the evidence on screen, and offers to finish the job with real mouse and keyboard input. When the next step is a close call it asks. When it has nothing useful to add it says nothing.

## What it does

The demo task comes from the WONDERBREAD dataset (task 544): a merchandising request asks for a customer review quote in a product's Short Description. A person opens the product and its reviews. Encore then:

1. **Inspects** what is visible: the request, the product, the approved reviews.
2. Decides whether it knows what comes next. If one review sentence is clearly the right quote, it **offers** it, with the review it came from. If two are close, or the product name does not quite match the request, it **asks**. If nothing fits, it stays quiet.
3. On **Tab** it moves its own cursor to Short Description and types the quote after the existing copy. Nothing is saved.
4. On **Enter** it clicks Save and **reads the field back** to check the saved text.
5. **Esc** at any point stops it and silences it for that case. If the person starts typing the description by hand, the offer is withdrawn.

## How it decides

Every decision is a probability distribution, and the offer rule is fitted on labelled examples.

- **Options are enumerated in code.** For 544 these are the sentences of the approved reviews of the product on screen. The model never writes the quote, so a quote is always an exact excerpt.
- **[Jev](https://docs.typesafe.ai)** (TypeSafe AI's decision model) returns a probability for each option, plus yes/no probabilities for three gates: is the person doing this task, is this the product the request names, does any review qualify. All questions for one moment go out in a single request.
- **Past runs supply a prior.** Counts of what people did at the same point in recorded demonstrations are pooled with the model: `p ∝ prior^a · judge^b`.
- **Known weaknesses of the model are handled in code.** It leans toward the first option listed, so each choice is asked twice with the order reversed and averaged. "None of these" is asked as a separate yes/no gate.
- **The policy** offers when every gate and the top option clear their thresholds and the top option leads the runner-up by a margin; asks when the evidence is there but the call is close; otherwise stays quiet. The two pooling weights and the three thresholds are fitted on the tuning split, where a wrong offer costs three right ones.
- The card shows evidence and counts, never a percentage.

Code: [encore/judge.py](encore/judge.py), [encore/policy.py](encore/policy.py), [encore/wf544.py](encore/wf544.py).

## Evaluation

`uv run encore eval --judge jev --build --fit --ablate` expands every case pack in `cases/` into the moments at which the companion consults the judge, and reports:

- top-1 accuracy, Brier score, log loss and a calibration table per question type;
- what the policy would have done at each moment where an offer was possible: right offers, wrong offers, questions asked, moments missed;
- an ablation table: without the prior from past runs, without order averaging, without the visible request, without the person's recent actions.

Held-out cases are reported separately and are never used for fitting.

## Layout

| Path | What |
|---|---|
| `encore/judge.py` | Jev, OpenAI and offline judges; pooling; order averaging |
| `encore/policy.py` | Offer / ask / quiet rule |
| `encore/wf544.py` | The questions asked for task 544 |
| `encore/companion.py` | Live loop: events in, cards out |
| `encore/executor.py` | Mouse and keyboard; save needs the person's confirmation |
| `encore/browser.py`, `encore/web/` | Browser launch, event capture, fallback card |
| `encore/evalset.py` | Labelled decision points and scoring |
| `workflows/544.json` | Checkpoints and counts from the human demonstrations |
| `cases/` | Case packs (fictional data) |
| `site/` | Simulated catalog site |
| `overlay/` | The card and cursor shown in the page |
| `docs/contracts.md` | Interfaces between the parts |

## Run

```sh
uv sync
uv run playwright install chromium
cp .env.example .env          # TYPESAFE_API_KEY, OPENAI_API_KEY, ENCORE_JUDGE=jev
uv run pytest
uv run encore eval --build --fit --ablate
uv run encore run --case seed-544-selene-hoodie
uv run encore stats           # what it decided and how fast
```

## Credits

Interaction loop and trace format follow the [Marble Make It Hackathon starter](https://github.com/marble-company/make-it-hackathon). The task and the human demonstrations behind the prior come from [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread). All case data in this repository is fictional.
