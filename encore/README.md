# Encore

The decision core of team Con-Fusion's task autocomplete companion, built for the Marble Cognition track of the CSEE x OpenAI Hackathon.

Encore watches the browser tab where someone is working. It recognises a repeated task in progress, weighs the evidence on screen, and offers to finish the job with real mouse and keyboard input. When part of the answer is a close call it asks about exactly that part. When it has nothing useful to add it says nothing.

## What it does

The demo task is WONDERBREAD task 544: "Update the description of Selena Yoga Hoodie to highlight the real user positive reviews by quoting the comments." A person opens the product and reads its reviews. Encore then:

1. **Inspects** what is visible: the request, the product, the approved reviews the person has scrolled to.
2. Decides, excerpt by excerpt, what is worth quoting. If every excerpt is a clear yes or a clear no, it **offers** the set, with the review each quote came from. If one excerpt is a close call it **asks** about that one. If the product name does not quite match the request it asks that first. If nothing fits, or it is not sure the person is on this task, it stays quiet.
3. On **Tab** it moves its own cursor to Short Description and types the quotes after the existing copy. Nothing is saved.
4. On **Enter** it clicks Save and **reads the field back** to check the saved text.
5. **Esc** at any point stops it and silences it for that case. If the person starts typing the description by hand, the offer is withdrawn.

## How it decides

Every decision is a probability, and the offer rule is fitted on labelled examples.

- **Options are listed in code.** Reviews are cut into excerpts (by sentence, then at "but" and at a comma that joins two statements), because customers often praise and complain in one sentence. The model never writes a quote, so a quote is always the customer's exact words.
- **[Jev](https://docs.typesafe.ai)** (TypeSafe AI's decision model) returns, in one request per moment: the probability that the person is doing this task, that this is the product the request names, and, for each excerpt, that quoting it would highlight positive feedback about the product.
- **Past runs supply a prior** for what the person will do next: counts from the recorded demonstrations are pooled with the model as `p ∝ prior^a · judge^b`.
- **Known weaknesses of the model are handled in code.** It leans toward the first option listed, so each choice is asked twice with the order reversed and averaged. It is poor at "none of these", so that is never asked: each excerpt gets its own yes/no.
- **The policy** has three fitted thresholds. An excerpt above `include` is quoted, one below `exclude` is left out, and anything in between is a close call that the person is asked about. Both gates must clear `gate`. The thresholds are fitted on the tuning split, where a wrong offer costs three right ones and a question costs a quarter of one.
- The card shows evidence and counts, never a percentage.

Code: [encore/judge.py](encore/judge.py), [encore/policy.py](encore/policy.py), [encore/wf544.py](encore/wf544.py).

## Evaluation

`uv run encore eval --judge jev --build --fit --ablate` expands every case pack in `cases/` into the moments at which the companion consults the judge, and reports:

- accuracy, Brier score, log loss and calibration error per question type;
- what the policy would have done at each moment where an offer was possible: right offers (the whole set of quotes right), wrong offers, questions asked, moments missed;
- an ablation table: without the prior from past runs, without order averaging, without the visible request, without the person's recent actions.

Held-out cases are reported separately and are never used for fitting. One of them, `wb-544-selene-hoodie`, is the original task: its reviews and the five excerpts the dataset's own check requires.

To see how a case pack is cut into excerpts and labelled:

```sh
uv run python -c "
from encore import evalset, wf544
for c in evalset.load_cases():
    print(c.case_id)
    for u in wf544.quote_units([r.model_dump() for r in c.reviews if r.product_id == c.product.id]):
        print('  ', u['id'], evalset._unit_label(c, u['quote']), '|', u['quote'])"
```

## Use it from another companion

`uv run encore serve` exposes the same judge and policy on `127.0.0.1:8770`. Send what is on screen to `POST /decide` and get back `offer`, `ask` or `quiet` with the exact quotes. See [docs/contracts.md](docs/contracts.md), section 7.

## Layout

| Path | What |
|---|---|
| `encore/judge.py` | Jev, OpenAI and offline judges; pooling; order averaging |
| `encore/policy.py` | Offer / ask / quiet rule |
| `encore/wf544.py` | Excerpts and the questions asked for task 544 |
| `encore/companion.py` | Live loop: events in, cards out |
| `encore/executor.py` | Mouse and keyboard; save needs the person's confirmation |
| `encore/browser.py`, `encore/web/` | Browser launch, event capture, fallback card, page adapters |
| `encore/serve.py` | Local decision endpoint |
| `encore/evalset.py` | Labelled decision points and scoring |
| `workflows/544.json` | Checkpoints and counts from the human demonstrations |
| `cases/` | Case packs: fictional ones plus the original task |
| `devsite/` | Small catalog site that loads any case pack |
| `docs/contracts.md` | Interfaces between the parts |

## Run

```sh
uv sync
uv run playwright install chromium
cp .env.example .env          # TYPESAFE_API_KEY, OPENAI_API_KEY, ENCORE_JUDGE=jev
uv run pytest
uv run encore eval --build --fit --ablate
uv run encore run --case seed-544-selene-hoodie
uv run encore run --case wb-544-selene-hoodie --root .. --site /webapp-mockup/index.html --adapter webapp_mockup
uv run encore stats           # what it decided and how fast
```

## Credits

The interaction loop follows the [Marble Make It Hackathon starter](https://github.com/marble-company/make-it-hackathon): inspect, ask, confirm scope, resume, verify. The task, its reviews and the counts behind the prior come from [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) and WebArena. All other case data is fictional.
