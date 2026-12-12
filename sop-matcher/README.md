# SOP Matcher — insurance commission reconciliation detection demo

Detects which known business process ("SOP") a live incoming email belongs
to, scores confidence, and (when confident enough) proposes a concrete plan
for human approval. No training, no embeddings — the SOP corpus is small
(3 processes) so a single LLM call reasoning over explicit trigger text is
simpler and more accurate than building retrieval infrastructure.

## Setup

```sh
pip install -r requirements.txt
```

Create a `.env` file (not committed) in this directory with:

```
OPENAI_API_KEY=sk-...
MATCHER_MODEL=gpt-4.1
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

Then load it before running anything: `set -a; source .env; set +a`

## Structure

```
agent/
  sop_corpus/              # 3 SOPs: insurance_commission_reconciliation,
                           # vendor_invoice_processing, customer_refund_request
                           # each has: trigger, not_this_when[], steps[]
  matcher.py               # match_and_plan(email) -> {matched_sop, confidence,
                           # reasoning, alternative, plan, tier}
langfuse_eval/
  manifest.json            # ground truth for the 10 synthetic test scenarios
                           # (drop in the output from the separate data-gen session)
  run_eval.py              # TODO: runs all scenarios through matcher, scores
                           # against manifest, compares v1 (naive) vs v2 (careful) prompts
app/
  (UI — inbox + ERP mock + handover overlay, not yet built)
```

## Status

- [x] SOP corpus written (3 processes)
- [x] `matcher.py` — single-call match+plan, with ambiguity-gap detection
      (`AMBIGUOUS_GAP_THRESHOLD=15`) and a low-confidence floor
      (`LOW_CONFIDENCE_FLOOR=40`) so it can say "none" rather than guess
- [ ] **Not yet run against a real API key** — needs `OPENAI_API_KEY` in `.env`,
      then: `python agent/matcher.py` runs 3 hand-written smoke-test cases
      (clear match / negative control / ambiguous) and prints the raw output
- [ ] Drop in `manifest.json` + 10 scenarios from the separate data-gen session
- [ ] `langfuse_eval/run_eval.py`
- [ ] UI (inbox / ERP mock / handover overlay)
- [ ] Playwright execution wiring
- [ ] Langfuse tracing in the live (non-eval) path

## Tuning notes

If real scenarios come back wrong, the fix is almost always in
`matcher.py`'s `SYSTEM_PROMPT` or in a SOP's `not_this_when` list — not in
the matching logic itself. The negative-control and ambiguous cases are the
ones most likely to need prompt iteration; the clear-match cases should work
on the first try.
