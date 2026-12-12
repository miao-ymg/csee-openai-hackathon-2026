# Cedarbridge ERP — merged build

To use the native Fast Forward orb with the Cedarbridge data and offer details,
see the [native companion launcher](../data/sop-matcher/README.md#use-the-fast-forward-companion).
The commands below launch the standalone inline version.

This folder is the single, merged submission build, combining the three tracks the team
built in parallel during the hackathon:

- **The simulated software** is Cedarbridge ERP (`sop-matcher/`) — a local insurance-brokerage
  workspace (shared inbox, commission reconciliation, accounts payable, refund requests).
  Unchanged from the original track: offline-verified 10/10 on the labelled scenarios, with
  a deterministic no-API-key fallback (`agent/offline.py`) so the demo never depends on a
  live model call working on stage.
- **The decision logic** is a calibrated judge ported from Encore (`decision/`), trimmed to
  drop Encore's TypeSafe/"Jev" dependency (that key was never obtained) and its own
  desk/corpus coupling. What's kept: reading token log-probabilities for an actual probability
  distribution instead of trusting a single self-reported confidence integer, asking every
  choice question twice with the options reversed and averaging (models lean toward whichever
  option is listed first), and log-linear pooling with a prior.
- **The UI treatment** follows Fast Forward's lead on transparency: the existing inline
  "handover" card (in `workspace/reconciliation.js`) now shows the confidence number instead
  of hiding it, matching the principle that a trustworthy agent shows its work rather than
  silently deciding.

What was deliberately **not** merged: Fast Forward's native macOS Swift companion (different
platform/toolchain for marginal UI benefit over the existing inline card) and Encore's own
corpus/desk pages (an insurance broker's finance desk with six look-alike commission and carrier
processes, built on a different page's DOM).
Their ideas were ported; their code wasn't copy-pasted.

## Run it

Offline, no API keys, exactly as before:

```sh
python3 -m pip install pypdf playwright
python3 -B sop-matcher/local_demo.py
python3 -B -m unittest discover -s sop-matcher/agent
python3 -B sop-matcher/langfuse_eval/run_eval.py --offline
```

With `OPENAI_API_KEY` set, the matcher can use the calibrated judge instead of its own
self-reported confidence:

```python
from matcher import match_and_plan
match_and_plan(email, use_calibrated_judge=True)
```

With `OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` set, the eval now runs a
three-way comparison in Langfuse instead of two:

```sh
python3 -m pip install -r sop-matcher/requirements.txt
python3 -B sop-matcher/langfuse_eval/run_eval.py
```

- `sop-match-v1-naive` — a bare prompt, no counterexamples, no ambiguity handling.
- `sop-match-v2-careful` — the real prompt (triggers + counterexamples) with the offer/ask/quiet
  policy, but still a self-reported confidence number.
- `sop-match-v3-calibrated` — the same prompt and policy, with the matched SOP and confidence
  overridden by the log-probability-based judge in `decision/judge.py`.

Offline (`--offline`), legacy vs. updated policy: **10/10 vs 9/10** on the labelled scenarios —
the one case the legacy policy misses is `scenario_09`, a single-policy renewal that looks like
a commission statement but isn't; the updated policy asks instead of staying silent. The v3
calibrated comparison needs a live key to run and hasn't been executed yet — run it once before
relying on its numbers in the pitch.

## Layout

```
decision/            the ported calibrated judge (generic, not insurance-specific)
  schema.py           Option / Question / Decision types
  judge.py            OpenAIJudge (log-probabilities), StubJudge, debiasing + pooling
sop-matcher/          Cedarbridge ERP, unchanged except for the calibrated-judge hook
  agent/              matcher.py, offline.py, commission.py, sop_corpus/*.json, tests
  workspace/           the ERP's own HTML/CSS/JS
  langfuse_eval/       offline replay + the three-way Langfuse comparison
synthetic_data/       the 10 labelled email/PDF scenarios (3 cross-SOP confusion,
                      4 within-SOP variation, 3 negative/ambiguous controls)
```

## Known gaps before this is demo-ready

- The calibrated judge (`use_calibrated_judge=True`, and `sop-match-v3-calibrated`) has never
  been run against a live key — it compiles and its building blocks are sanity-checked offline
  with a stub judge, but the real OpenAI call is untested. Run it once and check the numbers
  are sane before it's in the pitch. This is about the port in `decision/` only: the original
  judge in `encore/` has been run against a live OpenAI key on 45 desk cases and these 11
  scenarios, with results and caveats in `encore/README.md` and `encore/docs/experiments.md`.
- The live demo path (`local_demo.py`) does not yet send Langfuse traces of its own; only
  `langfuse_eval/run_eval.py` does. If the pitch wants a live trace during the recorded demo,
  that still needs wiring.
- `decision/judge.py`'s prior-pooling defaults to a uniform prior (no real historical run
  counts exist yet). The pooling code supports plugging in real counts later; nothing fabricated
  is in place now.
