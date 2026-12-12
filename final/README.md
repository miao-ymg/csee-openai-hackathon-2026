# Cedarbridge ERP — merged build

This folder is kept in sync with the team's actual latest work in `../data/sop-matcher`
plus two additions layered on top (below). It combines what the three parallel tracks
built during the hackathon:

- **The simulated software and the orb bridge** are Cedarbridge ERP (`sop-matcher/`) — a
  local insurance-brokerage workspace (shared inbox, commission reconciliation, accounts
  payable, refund requests) that now drives Fast Forward's native macOS companion ("the
  orb") directly: `sop-matcher/fast_forward.py` polls the live page, computes real on-screen
  pointer targets, and talks to the native panel over stdio. It can also take an arbitrary
  real commission PDF (`--statement-pdf`) and reconcile it into a genuine `.xlsx` workbook
  (`sop-matcher/live_statement.py`, `commission_workbook.py`), not just the 11 canned
  scenarios. This track is **not a copy** — it depends on `../fast forward/` at runtime for
  the orb binary, the same way `data/sop-matcher` does.
- **The decision logic** gets a calibrated judge ported from Encore (`decision/`), trimmed to
  drop Encore's TypeSafe/"Jev" dependency (that key was never obtained) and its own
  desk/corpus coupling. What's kept: reading token log-probabilities for an actual probability
  distribution instead of trusting a single self-reported confidence integer, asking every
  choice question twice with the options reversed and averaging (models lean toward whichever
  option is listed first), and log-linear pooling with a prior. Wired in as an opt-in flag
  (`use_calibrated_judge=True`) so it changes nothing by default.
- **The UI treatment** follows Fast Forward's lead on transparency: the inline "handover"
  card (`workspace/reconciliation.js`, used when the orb isn't driving) shows the confidence
  number instead of hiding it.

Everything else — the matcher's prompt and policy, the offline fallback, the 11-scenario
replay, the workbook reconciliation, the native-orb bridge — is the team's current work,
synced verbatim from `../data/sop-matcher`. If that folder moves again, re-sync this one
before relying on it; this copy was last synced to commit `6c57e1f` ("Bring Cedarbridge
offer details into the Fast Forward orb").

## Run it

Offline, no API keys — this is the safety net that should always work on demo day:

```sh
python3 -m pip install pypdf playwright
python3 -B sop-matcher/local_demo.py
python3 -B -m unittest discover -s sop-matcher/agent
python3 -B sop-matcher/langfuse_eval/run_eval.py --offline
```

Offline (`--offline`) result right now: **11/11 correct** on the current policy vs.
**10/11** on the legacy one (the legacy policy misidentifies the SOP on one case; the
current one correctly offers a two-way choice on `scenario_11`, the "two items ready in one
closeout email" case).

On macOS, with the native orb (see `sop-matcher/README.md` for the full walkthrough,
including sending a real PDF through `--statement-pdf`):

```sh
npm ci --prefix '../fast forward'
python3 -B sop-matcher/local_demo.py --fast-forward
```

With `OPENAI_API_KEY` set, the matcher can use the calibrated judge instead of its own
self-reported confidence:

```python
from matcher import match_and_plan
match_and_plan(email, use_calibrated_judge=True)
```

With `OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` set, the eval runs a
three-way comparison in Langfuse:

```sh
python3 -m pip install -r sop-matcher/requirements.txt
python3 -B sop-matcher/langfuse_eval/run_eval.py
```

- `sop-match-v1-naive` — a bare prompt, no counterexamples, no ambiguity handling.
- `sop-match-v2-careful` — the real prompt (triggers + counterexamples) with the offer/ask/quiet
  policy, but still a self-reported confidence number.
- `sop-match-v3-calibrated` — the same prompt and policy, with the matched SOP and confidence
  overridden by the log-probability-based judge in `decision/judge.py`.

## Layout

```
decision/            the ported calibrated judge (generic, not insurance-specific) -- new here
  schema.py           Option / Question / Decision types
  judge.py            OpenAIJudge (log-probabilities), StubJudge, debiasing + pooling
sop-matcher/          Cedarbridge ERP, synced from ../data/sop-matcher + the calibrated-judge hook
  agent/              matcher.py, offline.py, commission.py, sop_corpus/*.json, tests
  workspace/           the ERP's own HTML/CSS/JS (+ the confidence badge, new here)
  langfuse_eval/       offline replay + the three-way Langfuse comparison
  fast_forward.py      the live bridge to the native orb (polls the page, drives it)
  fast_forward_replay.py   headless replay of the orb's offers and approvals
  live_statement.py   an arbitrary real PDF -> reconciled, verified policy rows
  commission_workbook.py   SHA-256-guarded .xlsx read/write
  cedarbridge_tracing.py   the Langfuse trace for the PDF-to-workbook flow
synthetic_data/       the 11 labelled email/PDF scenarios
```

## Known gaps before this is demo-ready

- The calibrated judge (`use_calibrated_judge=True`, and `sop-match-v3-calibrated`) has never
  been run against a live key — it compiles and its building blocks are sanity-checked offline
  with a stub judge, but the real OpenAI call is untested. Run it once and check the numbers
  are sane before it's in the pitch. This is about the port in `decision/` only: the original
  judge in `encore/` has been run against a live OpenAI key, with results in `encore/README.md`.
- The live demo path (`local_demo.py` without `--statement-pdf`) does not send Langfuse traces
  of its own; only the PDF-to-workbook orb flow (`cedarbridge_tracing.py`) and
  `langfuse_eval/run_eval.py` do.
- `decision/judge.py`'s prior-pooling defaults to a uniform prior (no real historical run
  counts exist yet). The pooling code supports plugging in real counts later; nothing fabricated
  is in place now.
- This folder is a synced copy, not the source of truth — `../data/sop-matcher` is where the
  team is actively working. Re-sync before the final submission if it changes again.
