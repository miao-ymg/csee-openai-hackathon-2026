"""
Runs the 10 synthetic scenarios through the matcher and scores them against
manifest.json's ground truth, then runs it again with a deliberately naive
prompt (no ambiguity-gap logic, no explicit "say none rather than guess"
instruction) so the two runs can be compared in the Langfuse UI -- that
comparison is the "found a weakness, measured the fix" story for the
Langfuse challenge.

Usage:
  cd sop-matcher
  set -a; source .env; set +a
  python langfuse_eval/run_eval.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "agent"))

from langfuse import get_client, Evaluation
from openai import OpenAI
import data_loader
import matcher


# A deliberately weaker prompt: no instruction to flag ambiguity, no
# instruction to prefer "none" over a low-confidence guess, no not_this_when
# emphasis. This is what v1 looks like before you notice the failure mode --
# write it once, don't iterate on it, it's supposed to be the "before".
NAIVE_SYSTEM_PROMPT = """You are a workplace agent. Given a corpus of known SOPs and a live
incoming email, decide which SOP it belongs to and propose a plan.

Return ONLY valid JSON matching this schema, no other text:
{
  "matched_sop": "<sop_id or null>",
  "confidence": <integer 0-100>,
  "reasoning": "<short reasoning>",
  "alternative": {"sop_id": "<id or null>", "confidence": <integer 0-100>},
  "plan": ["<step 1>", "<step 2>", "..."] or null
}
"""


def run_naive(email: dict, client: OpenAI) -> dict:
    """v1: same mechanics as matcher.match_and_plan but with the weaker prompt."""
    import json

    corpus = matcher.load_corpus()
    response = client.chat.completions.create(
        model=matcher.MODEL,
        messages=[
            {"role": "system", "content": NAIVE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"sop_corpus": corpus, "live_item": email}, indent=2)},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    result = json.loads(response.choices[0].message.content)
    conf = result.get("confidence", 0)
    alt_conf = (result.get("alternative") or {}).get("confidence", 0)
    gap = abs(conf - alt_conf)
    result["ambiguous_gap"] = gap <= matcher.AMBIGUOUS_GAP_THRESHOLD and alt_conf > 0
    if result.get("matched_sop") is None or conf < matcher.LOW_CONFIDENCE_FLOOR:
        result["tier"] = "none"
    elif result["ambiguous_gap"]:
        result["tier"] = "ambiguous"
    else:
        result["tier"] = "high"
    return result


def correct_sop_evaluator(*, input, output, expected_output, **kwargs):
    ok = output.get("matched_sop") == expected_output.get("expected_sop")
    return Evaluation(name="correct_sop", value=1.0 if ok else 0.0,
                       comment=f"got {output.get('matched_sop')!r}, expected {expected_output.get('expected_sop')!r}")


def correct_tier_evaluator(*, input, output, expected_output, **kwargs):
    ok = output.get("tier") == expected_output.get("expected_confidence_tier")
    return Evaluation(name="correct_tier", value=1.0 if ok else 0.0,
                       comment=f"got tier {output.get('tier')!r}, expected {expected_output.get('expected_confidence_tier')!r}")


def no_false_positive_evaluator(*, input, output, expected_output, **kwargs):
    """The headline metric: did it wrongly act confident on a negative-control/ambiguous case?"""
    if expected_output.get("expected_confidence_tier") == "high":
        return Evaluation(name="no_false_positive", value=1.0, comment="not applicable (expected a real match)")
    wrongly_confident = output.get("tier") == "high"
    return Evaluation(name="no_false_positive", value=0.0 if wrongly_confident else 1.0)


def build_dataset():
    scenarios = data_loader.load_all_scenarios()
    manifest = data_loader.load_manifest()
    return [{"input": scenarios[sid], "expected_output": manifest[sid], "scenario_id": sid} for sid in scenarios]


def main():
    langfuse = get_client()
    langfuse.auth_check()
    client = OpenAI()
    data = build_dataset()

    def task_v2_careful(*, item, **kwargs):
        return matcher.match_and_plan(item["input"], client=client)

    def task_v1_naive(*, item, **kwargs):
        return run_naive(item["input"], client)

    evaluators = [correct_sop_evaluator, correct_tier_evaluator, no_false_positive_evaluator]

    print("Running v1 (naive prompt)...")
    result_v1 = langfuse.run_experiment(
        name="sop-match-v1-naive",
        data=data,
        task=task_v1_naive,
        evaluators=evaluators,
    )
    print(result_v1.format())

    print("\nRunning v2 (careful prompt, with ambiguity-gap + not_this_when)...")
    result_v2 = langfuse.run_experiment(
        name="sop-match-v2-careful",
        data=data,
        task=task_v2_careful,
        evaluators=evaluators,
    )
    print(result_v2.format())

    langfuse.flush()


if __name__ == "__main__":
    main()
