"""
Core matcher: given a live "activity" item (an email + attachment summary)
and the SOP corpus, make one LLM call that returns:
  - which SOP matches (or none)
  - a confidence score
  - why (reasoning, for the "transparent" demo beat)
  - the second-best alternative (for the ambiguity check)
  - a concrete 5-10 step plan, instantiated with this item's specific details
    (only when confidence is high enough that proposing a plan makes sense)

No training, no embeddings -- the whole corpus fits in one prompt. This is a
deliberate choice at this corpus size (3-5 SOPs): a single LLM call reasoning
over explicit trigger/not-this-when text is simpler and more accurate here
than building retrieval infrastructure for three documents.
"""
import json
import os
import glob
from openai import OpenAI

CORPUS_DIR = os.path.join(os.path.dirname(__file__), "sop_corpus")
MODEL = os.environ.get("MATCHER_MODEL", "gpt-4.1")

AMBIGUOUS_GAP_THRESHOLD = 15  # if top two scores are within this many points, treat as ambiguous
LOW_CONFIDENCE_FLOOR = 40     # below this, treat as no match / stay silent


def load_corpus() -> list[dict]:
    sops = []
    for path in sorted(glob.glob(os.path.join(CORPUS_DIR, "*.json"))):
        with open(path) as f:
            sops.append(json.load(f))
    return sops


SYSTEM_PROMPT = """You are the detection layer of a proactive workplace agent. You are given:
1. A small corpus of known Standard Operating Procedures (SOPs), each with a trigger description,
   explicit "not this when" counter-examples, and a step list.
2. A live incoming item (an email, possibly with an attachment summary).

Your job is ONLY to decide which SOP (if any) this item belongs to, how confident you are, and --
only if you're genuinely confident -- propose a concrete plan.

Be deliberately conservative:
- If the item only superficially resembles a SOP's trigger (e.g. same sender domain, same general
  topic, but missing the actual substance described in "not_this_when"), give it LOW confidence,
  even if no other SOP fits better. A low-confidence "best guess" is not the same as a real match.
- If two SOPs both plausibly apply, say so explicitly in `alternative` rather than silently picking one.
- Only fill in `plan` when confidence >= 60. Otherwise return `plan: null`.
- `plan` must be the SOP's own steps, instantiated with the actual specifics of THIS item
  (real sender name, amounts, order/PO numbers found in the item) -- not the generic template text.

Return ONLY valid JSON matching this schema, no other text:
{
  "matched_sop": "<sop_id or null>",
  "confidence": <integer 0-100>,
  "reasoning": "<1-2 sentences, specific to this item, citing which signals drove the decision>",
  "alternative": {"sop_id": "<id or null>", "confidence": <integer 0-100>},
  "plan": ["<step 1>", "<step 2>", "..."] or null
}
"""


def match_and_plan(email: dict, client: OpenAI | None = None, model: str = MODEL) -> dict:
    """
    email: {"from": str, "subject": str, "body": str, "attachment_summary": str or None}
    Returns the parsed JSON dict described in SYSTEM_PROMPT, plus two derived fields:
      - "tier": "high" | "ambiguous" | "none"
      - "ambiguous_gap": bool (True if top-2 confidences are within AMBIGUOUS_GAP_THRESHOLD)
    """
    client = client or OpenAI()
    corpus = load_corpus()

    user_content = {
        "sop_corpus": corpus,
        "live_item": email,
    }

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_content, indent=2)},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    result = json.loads(response.choices[0].message.content)

    conf = result.get("confidence", 0)
    alt_conf = (result.get("alternative") or {}).get("confidence", 0)
    gap = abs(conf - alt_conf)
    result["ambiguous_gap"] = gap <= AMBIGUOUS_GAP_THRESHOLD and alt_conf > 0

    if result.get("matched_sop") is None or conf < LOW_CONFIDENCE_FLOOR:
        result["tier"] = "none"
    elif result["ambiguous_gap"]:
        result["tier"] = "ambiguous"
    else:
        result["tier"] = "high"

    return result


if __name__ == "__main__":
    # Quick manual smoke test while synthetic data generates elsewhere.
    sample_clear = {
        "from": "reports@libertymutual-partners.com",
        "subject": "November 2026 Commission Statement",
        "body": "Please find attached our monthly commission figures for November. Let us know if you have questions.",
        "attachment_summary": "PDF table: Policy Number, Policyholder, Premium, Commission Rate, Commission Amount (15 rows). Carrier: Liberty Mutual Partners.",
    }
    sample_negative_control = {
        "from": "marketing@libertymutual-partners.com",
        "subject": "New Partner Rewards Program -- Learn More!",
        "body": "Introducing our new rewards program for valued partners. Click to learn more about the benefits.",
        "attachment_summary": "PDF brochure with promotional graphics, no tables or figures.",
    }
    sample_ambiguous = {
        "from": "notices@libertymutual-partners.com",
        "subject": "Policy Renewal Notice -- Action Required",
        "body": "Your policy is up for renewal. Please review the attached notice and renew by the due date.",
        "attachment_summary": "PDF: single policy renewal notice, one policyholder, one premium amount.",
    }

    for label, sample in [("clear match", sample_clear), ("negative control", sample_negative_control), ("ambiguous", sample_ambiguous)]:
        print(f"=== {label} ===")
        print(json.dumps(match_and_plan(sample), indent=2))
        print()
