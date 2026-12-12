"""Replay the labeled scenarios locally or compare OpenAI matchers in Langfuse."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

import data_loader
import matcher
import offline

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

DECISIONS = {"high": "offer", "ambiguous": "ask", "none": "quiet"}
LEGACY_MIN_SCORE = 40
LEGACY_AMBIGUITY_GAP = 15


def legacy_decide(response: dict) -> dict:
    """Preserve the previous decision logic as a comparison baseline."""
    candidate = response.get("matched_sop")
    score = response.get("confidence", 0)
    other_score = (response.get("alternative") or {}).get("confidence", 0)
    if candidate is None or score < LEGACY_MIN_SCORE:
        decision = "quiet"
    elif abs(score - other_score) <= LEGACY_AMBIGUITY_GAP and other_score > 0:
        decision = "ask"
    else:
        decision = "offer"
    return {**response, "decision": decision}


def build_dataset() -> list[dict]:
    scenarios = data_loader.load_all_scenarios()
    manifest = data_loader.load_manifest()
    if scenarios.keys() != manifest.keys() or not scenarios:
        raise ValueError("The manifest and available scenarios must have the same nonempty set of IDs")
    return [
        {"input": email, "expected_output": manifest[scenario_id], "metadata": {"scenario_id": scenario_id}}
        for scenario_id, email in scenarios.items()
    ]


def metrics(output: dict, expected: dict) -> dict[str, bool]:
    actual_decision = output["decision"]
    expected_decision = DECISIONS[expected["expected_confidence_tier"]]
    correct_sop = output.get("recognized_sop", output.get("matched_sop")) == expected["expected_sop"]
    return {
        "correct_sop": correct_sop,
        "correct_decision": actual_decision == expected_decision,
        "false_offer": actual_decision == "offer" and (expected_decision != "offer" or not correct_sop),
        "missed_offer": actual_decision != "offer" and expected_decision == "offer",
        "false_ask": actual_decision == "ask" and expected_decision != "ask",
    }


def run_offline(data: list[dict], corpus: list[dict]) -> int:
    totals = {"legacy": {}, "updated": {}}
    print("Offline replay using email and attachment evidence with the same candidates for both policies")
    for item in data:
        raw = offline.assess(item["input"], corpus)
        old, new = legacy_decide(raw), matcher.decide(raw, corpus)
        expected = item["expected_output"]
        results = {"legacy": metrics(old, expected), "updated": metrics(new, expected)}

        for version, scores in results.items():
            for name, value in scores.items():
                totals[version][name] = totals[version].get(name, 0) + int(value)

        case = item["metadata"]["scenario_id"]
        target = DECISIONS[expected["expected_confidence_tier"]]
        sop = new["matched_sop"] or "—"
        passed = results["updated"]["correct_sop"] and results["updated"]["correct_decision"]
        print(f"{case}  expected={target:<5} legacy={old['decision']:<5} updated={new['decision']:<5}"
              f"  sop={sop}  {'PASS' if passed else 'FAIL'}")
        if new["clarification_question"]:
            print(f"  {new['clarification_question']}")

    for version, scores in totals.items():
        print(f"{version}: " + ", ".join(f"{name}={count}/{len(data)}" for name, count in scores.items()))
    return int(any(totals["updated"][name] != len(data) for name in ("correct_sop", "correct_decision")))


def run_langfuse(data: list[dict], corpus: list[dict]) -> None:
    from langfuse import Evaluation, get_client
    from openai import OpenAI

    client = OpenAI()
    langfuse = get_client()
    if not langfuse.auth_check():
        raise RuntimeError("Langfuse authentication failed")

    def task_v1(*, item, **kwargs):
        raw = matcher.assess(item["input"], corpus, client, matcher.MODEL, NAIVE_SYSTEM_PROMPT)
        return legacy_decide(raw)

    def task_v2(*, item, **kwargs):
        raw = matcher.assess(item["input"], corpus, client, matcher.MODEL, matcher.SYSTEM_PROMPT)
        return matcher.decide(raw, corpus)

    def task_v3(*, item, **kwargs):
        raw = matcher.assess(item["input"], corpus, client, matcher.MODEL, matcher.SYSTEM_PROMPT)
        raw = {**raw, **matcher.calibrated_confidence(item["input"], corpus)}
        return matcher.decide(raw, corpus)

    def evaluate(*, output, expected_output, **kwargs):
        return [
            Evaluation(name=name, value=bool(value), data_type="BOOLEAN")
            for name, value in metrics(output, expected_output).items()
        ]

    experiments = (
        ("sop-match-v1-naive", task_v1),
        ("sop-match-v2-careful", task_v2),
        ("sop-match-v3-calibrated", task_v3),
    )
    for name, task in experiments:
        result = langfuse.run_experiment(name=name, data=data, task=task, evaluators=[evaluate])
        print(result.format())
    langfuse.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use local evidence rules without API keys")
    args = parser.parse_args()
    data, corpus = build_dataset(), matcher.load_corpus()
    if args.offline:
        return run_offline(data, corpus)
    run_langfuse(data, corpus)
    return 0


if __name__ == "__main__":
    sys.exit(main())
