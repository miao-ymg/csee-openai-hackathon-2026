"""Build and score the labelled decision points (eval/decisions.jsonl).

Each case pack is expanded into the moments at which the companion would consult the judge:
request only, product open, reviews open, and the reviews of another product. Scoring reports
how good the judge's probabilities are (accuracy, Brier, log loss, calibration) and what the
offer policy built on them would have done (right offers, wrong offers, moments missed).
"""

from __future__ import annotations

import asyncio
import json
import math
from collections import defaultdict
from itertools import product as cartesian
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from encore import wf544
from encore.judge import Judge, PoolConfig, decide, pool, top_and_margin
from encore.schema import NO, YES, Case, Decision, DecisionPoint

ROOT = Path(__file__).resolve().parents[1]
EVAL_PATH = ROOT / "eval/decisions.jsonl"


class Thresholds(BaseModel):
    gate: float = 0.7  # every yes/no gate (task, same product, any fit) must reach this
    p_top: float = 0.5  # the chosen option must reach this
    margin: float = 0.15  # and lead the runner-up by this much


# ------------------------------------------------------------------ building rows


def load_cases(directory: Path | None = None) -> list[Case]:
    directory = directory or ROOT / "cases"
    cases = []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text())
        if data.get("workflow", "544") == "544":
            cases.append(Case.model_validate(data))
    return cases


def _correct_quote_ids(case: Case, options) -> list[str]:
    spans = [s.strip() for s in case.expected.quote_spans if s.strip()]
    return [o.id for o in options if any(s in o.label or o.label in s for s in spans)]


def rows_from_case(case: Case) -> list[DecisionPoint]:
    """One labelled row per question the judge is asked for this case."""
    rows: list[DecisionPoint] = []
    target = case.product.model_dump()
    has_request = bool(case.request)
    own = [r.model_dump() for r in case.reviews if r.product_id == case.product.id]

    def add(checkpoint: str, state: dict[str, Any], labels: dict[str, list[str]], should_act: bool) -> None:
        for q in wf544.questions_for(checkpoint.split("@")[0], state):
            if q.id not in labels:
                continue
            rows.append(
                DecisionPoint(
                    id=f"{case.case_id}/{checkpoint}/{q.id}", workflow="544", checkpoint=checkpoint,
                    split=case.split, source=case.provenance, state=state, question=q,
                    correct=labels[q.id], should_act=should_act,
                )
            )

    task = [YES] if has_request else [NO]

    state = wf544.build_state(request=case.request, product_on_screen=None, page="Admin dashboard",
                              recent_actions=["Opened the admin dashboard"], reviews=[])
    add("request_only", state, {"task": task}, False)

    opened = ["Opened the admin dashboard", f"Searched the catalog for {case.product.name}", f"Opened product {case.product.name}"]
    state = wf544.build_state(request=case.request, product_on_screen=target, page="Product edit page",
                              recent_actions=opened, reviews=[])
    labels = {"task": task}
    if has_request:
        labels |= {"same_product": [YES], "next_step": ["open_reviews"]}
    add("product_open", state, labels, False)

    state = wf544.build_state(request=case.request, product_on_screen=target, page="Product edit page, Product Reviews panel open",
                              recent_actions=opened + ["Opened Product Reviews"], reviews=own)
    quote_q = wf544.q_quote(own)
    correct = _correct_quote_ids(case, quote_q.options) if quote_q else []
    labels = {"task": task, "any_fit": [YES] if correct else [NO], "quote": correct}
    if has_request:
        labels["same_product"] = [YES]
    add("reviews_open", state, labels, has_request and bool(correct))

    # The person looks at the reviews of a different product while the request is about the target.
    for other in case.other_products:
        theirs = [r.model_dump() for r in case.reviews if r.product_id == other.id]
        if not (has_request and theirs):
            continue
        state = wf544.build_state(
            request=case.request, product_on_screen=other.model_dump(), page="Product edit page, Product Reviews panel open",
            recent_actions=["Opened the admin dashboard", f"Opened product {other.name}", "Opened Product Reviews"], reviews=theirs)
        add(f"reviews_open@{other.id}", state, {"same_product": [NO]}, False)
    return rows


def build(directory: Path | None = None) -> list[DecisionPoint]:
    return [row for case in load_cases(directory) for row in rows_from_case(case)]


def save(rows: list[DecisionPoint], path: Path = EVAL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r.model_dump_json() + "\n" for r in rows))


def load(path: Path = EVAL_PATH) -> list[DecisionPoint]:
    return [DecisionPoint.model_validate_json(line) for line in path.read_text().splitlines() if line.strip()]


# ---------------------------------------------------------------------- judging


def group_of(row: DecisionPoint) -> str:
    return row.id.rsplit("/", 1)[0]


def drop_state(state: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if k not in fields}


async def judge_rows(
    judge: Judge, rows: list[DecisionPoint], cfg: PoolConfig | None = None,
    drop: list[str] | None = None, concurrency: int = 6,
) -> dict[str, Decision]:
    """Judge every row. Rows of one moment share a state, so they go out as one request, as they do live."""
    groups: dict[str, list[DecisionPoint]] = defaultdict(list)
    for row in rows:
        groups[group_of(row)].append(row)
    gate = asyncio.Semaphore(concurrency)
    out: dict[str, Decision] = {}

    async def one(members: list[DecisionPoint]) -> None:
        async with gate:
            state = drop_state(members[0].state, drop or [])
            decisions = await decide(judge, state, [m.question for m in members], cfg)
        for m in members:
            out[m.id] = decisions[m.question.id]

    await asyncio.gather(*(one(members) for members in groups.values()))
    return out


def repool(decision: Decision, kind: str, a: float, b: float) -> Decision:
    """Recompute the final distribution for other pooling weights without calling the judge again."""
    if kind != "choice":
        return decision
    final = pool(decision.jev, decision.prior, a, b)
    top, p_top, margin = top_and_margin(final)
    return decision.model_copy(update={"probabilities": final, "top": top, "p_top": p_top, "margin": margin})


# ---------------------------------------------------------------------- metrics


def probability_metrics(rows: list[DecisionPoint], decisions: dict[str, Decision]) -> dict[str, Any]:
    """Accuracy and calibration of the distributions, per question type and overall."""
    by_kind: dict[str, list[tuple[DecisionPoint, Decision]]] = defaultdict(list)
    for row in rows:
        if row.correct:  # rows with no right option are scored by the policy numbers instead
            by_kind[row.question.id].append((row, decisions[row.id]))
            by_kind["all"].append((row, decisions[row.id]))
    out = {}
    for kind, pairs in by_kind.items():
        hits, brier, logloss, bins = 0, 0.0, 0.0, defaultdict(lambda: [0, 0.0, 0])
        for row, d in pairs:
            hit = d.top in row.correct
            hits += hit
            mass = sum(d.probabilities.get(c, 0.0) for c in row.correct)
            brier += (1.0 - mass) ** 2 + sum(p**2 for k, p in d.probabilities.items() if k not in row.correct)
            logloss += -math.log(max(mass, 1e-6))
            b = bins[min(int(d.p_top * 5), 4)]
            b[0] += 1
            b[1] += d.p_top
            b[2] += hit
        n = len(pairs)
        ece = sum(abs(s / c - h / c) * c for c, s, h in bins.values()) / n
        out[kind] = {
            "n": n, "top1": hits / n, "brier": brier / n, "log_loss": logloss / n, "ece": ece,
            "calibration": [
                {"bin": f"{i * 20}-{i * 20 + 20}%", "n": bins[i][0],
                 "mean_p": round(bins[i][1] / bins[i][0], 3), "accuracy": round(bins[i][2] / bins[i][0], 3)}
                for i in sorted(bins)
            ],
        }
    return out


def policy_outcome(members: list[tuple[DecisionPoint, Decision]], th: Thresholds) -> str:
    """What the companion would do at one moment: offer, ask or quiet."""
    choice = next(((r, d) for r, d in members if r.question.id == "quote"), None)
    gates = [d.probabilities.get(YES, 0.0) for r, d in members if r.question.kind == "noul"]
    if choice is None or (gates and min(gates) < 0.3):
        return "quiet"
    _, d = choice
    if all(g >= th.gate for g in gates) and d.p_top >= th.p_top and d.margin >= th.margin:
        return "offer"
    return "ask"


def policy_metrics(rows: list[DecisionPoint], decisions: dict[str, Decision], th: Thresholds) -> dict[str, Any]:
    """Behaviour at each moment where an offer was possible."""
    groups: dict[str, list[tuple[DecisionPoint, Decision]]] = defaultdict(list)
    for row in rows:
        groups[group_of(row)].append((row, decisions[row.id]))
    stats = {"moments": 0, "offers": 0, "offers_right": 0, "offers_wrong": 0, "asks": 0, "quiet": 0,
             "missed": 0, "should_act": 0}
    for members in groups.values():
        choice = next(((r, d) for r, d in members if r.question.id == "quote"), None)
        if choice is None:
            continue
        row, d = choice
        should = all(r.should_act for r, _ in members)
        outcome = policy_outcome(members, th)
        stats["moments"] += 1
        stats["should_act"] += should
        if outcome == "offer":
            stats["offers"] += 1
            right = should and d.top in row.correct
            stats["offers_right"] += right
            stats["offers_wrong"] += not right
        elif outcome == "ask":
            stats["asks"] += 1
        else:
            stats["quiet"] += 1
        if should and outcome == "quiet":
            stats["missed"] += 1
    stats["utility"] = stats["offers_right"] - 3 * stats["offers_wrong"] - stats["missed"]
    return stats


def fit(rows: list[DecisionPoint], decisions: dict[str, Decision]) -> tuple[PoolConfig, Thresholds, dict[str, Any]]:
    """Grid-search pooling weights and thresholds on the tune split. A wrong offer costs three right ones."""
    tune = [r for r in rows if r.split == "tune"]
    best: tuple[float, float, PoolConfig, Thresholds] | None = None
    for a, b in cartesian([0.0, 0.25, 0.5, 1.0], [0.5, 1.0, 1.5, 2.0]):
        pooled = {r.id: repool(decisions[r.id], r.question.kind, a, b) for r in tune}
        scored = [r for r in tune if r.question.kind == "choice" and r.correct]
        loss = sum(-math.log(max(sum(pooled[r.id].probabilities.get(c, 0.0) for c in r.correct), 1e-6)) for r in scored)
        for gate, p_top, margin in cartesian([0.5, 0.6, 0.7, 0.8], [0.35, 0.5, 0.65, 0.8], [0.05, 0.15, 0.3]):
            th = Thresholds(gate=gate, p_top=p_top, margin=margin)
            utility = policy_metrics(tune, pooled, th)["utility"]
            key = (utility, -loss)
            if best is None or key > (best[0], best[1]):
                best = (utility, -loss, PoolConfig(a=a, b=b), th)
    assert best is not None
    return best[2], best[3], {"tune_utility": best[0], "tune_choice_log_loss": -best[1]}


def report(rows: list[DecisionPoint], decisions: dict[str, Decision], th: Thresholds) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for split in ("tune", "heldout"):
        subset = [r for r in rows if r.split == split]
        if subset:
            out[split] = {"probabilities": probability_metrics(subset, decisions), "policy": policy_metrics(subset, decisions, th)}
    return out


def format_report(name: str, rep: dict[str, Any]) -> str:
    lines = [f"judge: {name}"]
    for split, body in rep.items():
        lines.append(f"\n[{split}]")
        lines.append(f"  {'question':<14}{'n':>4}{'top-1':>8}{'Brier':>8}{'logloss':>9}{'ECE':>7}")
        for kind, m in sorted(body["probabilities"].items()):
            lines.append(f"  {kind:<14}{m['n']:>4}{m['top1']:>8.2f}{m['brier']:>8.3f}{m['log_loss']:>9.3f}{m['ece']:>7.3f}")
        p = body["policy"]
        lines.append(
            f"  offer moments {p['moments']} (should act {p['should_act']}): offers {p['offers']} "
            f"(right {p['offers_right']}, wrong {p['offers_wrong']}), asks {p['asks']}, quiet {p['quiet']}, missed {p['missed']}"
        )
    return "\n".join(lines)
