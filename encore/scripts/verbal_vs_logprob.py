"""Log-probabilities or a number the model writes? Same model, state, corpus and moments.

Asks Encore's process question once more on every recorded moment of the fresh (237) and sealed
(169) splits with `judge.VerbalJudge` (gpt-6-luna writes "<letter> <0-100>"), through the same
`decide` (order reversal and pooling with the frozen fitted settings). The log-probability side is
the saved run on the same moments (out/logprob_fresh_v5.json, out/logprob_sealed_gate09.json,
copied from the main checkout's out/match_openai_fresh_v5.json and match_openai_sealed_after_gate09.json).
Its order-averaged answer before pooling is recovered exactly by undoing the pooling
(judged ~ (final / prior^a)^(1/b)), so both methods are compared before and after pooling.
The offer at the frozen gate uses the saved log-probability gate for both, so only P(top) changes.

Langfuse tracing stays off (the judge is not wrapped). Nothing is fitted.

    uv run python scripts/verbal_vs_logprob.py
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from encore import matcher  # noqa: E402
from encore import sop as sops  # noqa: E402
from encore.cli import load_env  # noqa: E402
from encore.judge import PoolConfig, VerbalJudge, decide, prior_from_counts, top_and_margin, normalise  # noqa: E402
from encore.policy import Thresholds  # noqa: E402
from encore.schema import Decision  # noqa: E402

LOGPROB = {"fresh": "out/logprob_fresh_v5.json", "sealed": "out/logprob_sealed_gate09.json"}
SETTINGS = ROOT / "eval/fitted_desk_openai_v5.json"


def unpool(final: dict[str, float], prior: dict[str, float], a: float, b: float) -> dict[str, float]:
    return normalise({k: (max(v, 1e-300) / prior[k] ** a) ** (1.0 / b) for k, v in final.items()})


def decision(qid: str, probs: dict[str, float]) -> Decision:
    top, p_top, margin = top_and_margin(probs)
    return Decision(question_id=qid, probabilities=probs, top=top, p_top=p_top, margin=margin)


async def main() -> None:
    load_env()
    for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):  # no tracing for these runs
        os.environ.pop(key, None)
    fitted = json.loads(SETTINGS.read_text())
    cfg, th = PoolConfig(**fitted["pool"]), Thresholds(**fitted["thresholds"])
    question = matcher.q_process(sops.corpus("finance"))
    prior = prior_from_counts(question, cfg.smoothing)
    rows = [json.loads(line) for line in (ROOT / "eval/traces.jsonl").read_text().splitlines() if line.strip()]
    shared = VerbalJudge()
    gate = asyncio.Semaphore(16)

    async def one(row: dict) -> dict:
        judge = VerbalJudge()
        judge._client = shared._get_client()
        async with gate:
            for attempt in range(3):
                try:
                    d = (await decide(judge, row["state"], [question], cfg))[matcher.PROCESS]
                    break
                except Exception as error:  # noqa: BLE001
                    judge.raw.clear()
                    if attempt == 2:
                        return {"error": f"{type(error).__name__}: {error}"}
                    await asyncio.sleep(2 * (attempt + 1))
        return {"judged": d.jev, "final": d.probabilities, "top": d.top, "p_top": d.p_top, "margin": d.margin,
                "written": judge.raw}

    for split, path in LOGPROB.items():
        out_path = ROOT / f"out/verbal_vs_logprob_{split}.json"
        if out_path.exists():
            print(f"{out_path.name} exists, skipped")
            continue
        saved = json.loads((ROOT / path).read_text())
        moments = saved["moments"]
        mine = [r for r in rows if r["split"] == split]
        assert [(r["case"], r["k"]) for r in mine] == [(m["case"], m["k"]) for m in moments], f"{split}: moments differ"
        verbal = await asyncio.gather(*(one(r) for r in mine))
        out = []
        for r, m, v in zip(mine, moments, verbal):
            lp_final = m["probabilities"]["process"]
            lp_judged = unpool(lp_final, prior, cfg.a, cfg.b)
            working = m["probabilities"]["working"]
            item = {"case": r["case"], "k": r["k"], "sop": r["sop"], "clear": r["clear"],
                    "scored": r["sop"] != "none" and r["clear"], "p_working": working.get("yes", 0.0),
                    "logprob": {"top": m["top"], "p_top": m["p_top"],
                                "raw_top": max(lp_judged, key=lp_judged.get), "raw_p_top": max(lp_judged.values()),
                                "repool_check": abs(max(normalise({k: prior[k] ** cfg.a * lp_judged[k] ** cfg.b
                                                                   for k in lp_judged}).values()) - m["p_top"])}}
            lp_verdict = matcher.match_verdict({matcher.PROCESS: decision("process", lp_final),
                                                matcher.WORKING: decision("working", working)}, th)
            item["logprob"]["verdict"] = lp_verdict.outcome
            if "error" in v:
                item["verbal"] = v
            else:
                vd = matcher.match_verdict({matcher.PROCESS: decision("process", v["final"]),
                                            matcher.WORKING: decision("working", working)}, th)
                item["verbal"] = {"top": v["top"], "p_top": v["p_top"], "raw_top": max(v["judged"], key=v["judged"].get),
                                  "raw_p_top": max(v["judged"].values()), "written": v["written"],
                                  "verdict": vd.outcome}
            out.append(item)
        out_path.write_text(json.dumps({"split": split, "model": shared.model, "settings": str(SETTINGS.name),
                                        "logprob_source": path, "moments": out}, indent=1) + "\n")
        errors = sum("error" in o["verbal"] for o in out)
        unread = sum(w["letter"] is None for o in out if "written" in o["verbal"] for w in o["verbal"]["written"])
        check = max(o["logprob"]["repool_check"] for o in out)
        print(f"{split}: {len(out)} moments, {errors} failed, {unread} unreadable answers, re-pool check {check:.1e}")


if __name__ == "__main__":
    asyncio.run(main())
