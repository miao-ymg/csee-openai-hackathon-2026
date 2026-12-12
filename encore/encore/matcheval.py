"""Evaluation of process matching and handover on the finance desk.

A trace is one desk case carried out by a scripted clerk, recorded through the same page capture
and state builder as the live loop. Every moment of a trace (after each click) is judged later by
any judge. From the judged moments we score two things:

  the probabilities   is the true process on top, and are the numbers honest (Brier, log loss)
  the handover        at which action the plan would have been offered, whether it was the right
                      process with the right rows, and how much of the work it took over

The trade-off the thresholds settle: offering earlier hands over more of the work but risks
offering the wrong process.
"""

from __future__ import annotations

import asyncio
import json
import os
import math
from pathlib import Path
from typing import Any

from encore import matcher, tracing
from encore import sop as sops
from encore.deskrun import PlainHands, context_of, run_step, work_values
from encore.judge import Judge, PoolConfig, decide, pool, top_and_margin
from encore.policy import Thresholds
from encore.schema import Decision

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "desk/data"
TRACES = ROOT / "eval/traces.jsonl"
WRONG_COST = 3.0  # a wrong handover offer costs three full ones
ASK_COST = 0.1  # a question costs a tenth of a full handover


def load_cases() -> list[dict[str, Any]]:
    return [json.loads(p.read_text()) for p in sorted(DATA.glob("*.json"))]


def expected_rows(case: dict[str, Any], sop: sops.Sop) -> list[dict[str, str]]:
    """The case's ground-truth rows in the process's field names, formatted as they are typed."""
    out = []
    for row in (case["work_item"].get("expected") or {}).get("rows") or []:
        out.append({f.id: sops.clean(str(row[f.id]), f.kind) for f in sop.row_fields if f.id in row})
    return out


def load_desk_fitted(judge_name: str) -> tuple[PoolConfig, PoolConfig, Thresholds]:
    """Fitted settings of the desk matcher for this judge: process weights, column weights, thresholds."""
    from encore.cli import fitted_path

    path = fitted_path(judge_name, "desk")
    if not path.exists():
        return PoolConfig(), PoolConfig(a=1.0), Thresholds()
    data = json.loads(path.read_text())
    return PoolConfig(**data["pool"]), PoolConfig(**data["pool_columns"]), Thresholds(**data["thresholds"])


# ------------------------------------------------------------------ recording


async def record_case(case: dict[str, Any], wait: float = 0.45) -> list[dict[str, Any]]:
    """Carry out the case as the clerk would and return one labelled row per judged moment."""
    from encore.browser import Bridge
    from encore.handover import DeskCompanion

    work = case["work_item"]
    email = next(e for e in case["emails"] if e["id"] == work["email_id"])
    sop = sops.by_id(work["sop"]) if work["sop"] != "none" else None
    rows = expected_rows(case, sop) if sop else []
    values: dict[str, Any] = {"carrier": email["from"], "email_name": f"{email['from']} — {email['subject']}"}
    if email.get("attachments"):
        values["attachment"] = email["attachments"][0]["filename"]

    async with Bridge(ROOT, headless=True) as bridge:
        companion = DeskCompanion(bridge, judge=None, case_id=case["case_id"], log_path=None, observe_only=True)
        page = await bridge.open(f"/desk/index.html?case={case['case_id']}")
        hands = PlainHands(page)

        async def pause(*_: Any) -> None:
            await asyncio.sleep(wait)  # let the page report the action and the companion record the moment

        detour = work.get("detour") or {}

        async def wander(key: str) -> None:
            # A detour the case asks for: another email, a second attachment, a look at Sheets or the ERP.
            for _verb, role, name in detour.get(key) or []:
                await hands.click(role, name)
                await pause()

        await wander("before")
        if sop is None:  # nothing to do: read it and put it away
            await hands.click("button", values["email_name"])
            await pause()
            if "attachment" in values:
                await hands.click("button", f"Open {values['attachment']}")
                await pause()
            await hands.click("button", "Archive")
            await pause()
        else:
            for i, step in enumerate(sop.steps):
                if i == 1:
                    await wander("after_email")
                if i == 2 or (i == 1 and not sop.needs_attachment):
                    # The work item is open: the remaining values are read off the page, as in a live run.
                    values = work_values(sop, values | sops.base_values(await context_of(bridge)), rows)
                await run_step(hands, bridge, step, values, rows, pause)
                await pause()
        moments = list(companion.moments)

    total = sop.actions_total(len(rows)) if sop else 0
    out = []
    for k, m in enumerate(moments):
        left = 0
        if sop:
            done = sops.steps_done(sop, m["context"], m["clicks"])
            true_values = work_values(sop, values | sops.base_values(m["context"]), rows)
            left = sops.actions_left(sops.plan(sop, true_values, rows, done))
        mail = m["context"].get("mail") or {}
        attachment = mail.get("attachment")
        # The work item must be what is on screen: not another email the person looked at on the way,
        # and for a hard case its own attachment, not a cover note next to it.
        on_item = (mail.get("email") or {}).get("id") == email["id"]
        own_file = bool(attachment) and attachment.get("filename") == values.get("attachment")
        clear = bool(sop) and on_item and (own_file or not sop.needs_attachment or not work.get("hard"))
        out.append({"case": case["case_id"], "split": case.get("split", "tune"), "sop": work["sop"],
                    "hard": bool(work.get("hard")), "unseen_header": bool(work.get("unseen_header")), "k": k,
                    "state": m["state"], "context": m["context"], "clicks": m["clicks"],
                    "left_true": left, "total_true": total, "clear": clear})
    return out


async def build(parallel: int = 4, split: str | None = None) -> list[dict[str, Any]]:
    """Record every case, or only the cases of one split; the other traces in the file are kept as they are."""
    gate = asyncio.Semaphore(parallel)

    async def one(case: dict[str, Any]) -> list[dict[str, Any]]:
        async with gate:
            return await record_case(case)

    cases = [c for c in load_cases() if split is None or c.get("split", "tune") == split]
    rows = [row for trace in await asyncio.gather(*(one(c) for c in cases)) for row in trace]
    kept = [] if split is None or not TRACES.exists() else [r for r in load() if r["split"] != split]
    TRACES.parent.mkdir(exist_ok=True)
    TRACES.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept + rows))
    return rows


def load() -> list[dict[str, Any]]:
    return [json.loads(line) for line in TRACES.read_text().splitlines() if line.strip()]


# -------------------------------------------------------------------- judging


async def judge_moment(judge: Judge, cfg: PoolConfig, cols: PoolConfig, row: dict[str, Any],
                       th: Thresholds | None = None) -> dict[str, Decision]:
    """Everything the live loop could ask at this moment: the match, then the columns."""
    th = th or Thresholds()
    corpus = sops.corpus("finance")
    wording, _, prompt = matcher.gate_wording()
    with tracing.moment("eval.moment", session=f"eval:{row['case']}", input=row["state"],
                        tags=[judge.name, "desk", "eval", row["split"], f"wording:{wording}",  # to compare runs side by side
                              f"prompt:{prompt['name']}:{prompt['version'] or 'local'}"]
                        + ([f"hide:{os.environ['ENCORE_HIDE']}", "ablation"] if os.getenv("ENCORE_HIDE") else [])
                        + ([f"run:{os.environ['ENCORE_RUN_TAG']}"] if os.getenv("ENCORE_RUN_TAG") else []),
                        metadata={"case": row["case"], "true_process": row["sop"], "action": row["k"],
                                  "hard": row["hard"], "evidence_clear": row["clear"], "gate_prompt": prompt,
                                  "second_look": matcher.second_look_on(),
                                  "run": os.getenv("ENCORE_RUN_TAG", "")}) as trace:
        decisions = await decide(judge, row["state"], matcher.match_questions(corpus), cfg)
        attachment = (row["context"].get("mail") or {}).get("attachment")
        if attachment:
            # The columns of the true process (to score them) and of the process the judge puts on top
            # (to know what a wrong offer would have looked like).
            wanted = {row["sop"], decisions[matcher.PROCESS].top} - {"none"}
            for sop_id in sorted(wanted):
                sop = sops.by_id(sop_id)
                if sop.row_fields:
                    decisions |= await matcher.judge_columns(judge, row["state"], sop, attachment, cols, th)
        process, working = decisions[matcher.PROCESS], decisions[matcher.WORKING].probabilities.get("yes", 0.0)
        # What the matcher believes at this moment against the label, so wrong moments can be filtered in Langfuse.
        expected = row["sop"] if row["clear"] and row["sop"] != "none" else "quiet"
        believed = process.top if working >= 0.5 else "quiet"
        scores: dict[str, Any] = {"correct": believed == expected, "expected": expected, "believed": believed,
                                  "p_working": round(working, 4), "working_correct": (working >= 0.5) == row["clear"]}
        if row["sop"] != "none" and row["clear"]:
            scores |= {"process_correct": process.top == row["sop"],
                       "p_true_process": round(process.probabilities.get(row["sop"], 0.0), 4)}
        # What the live desk would show at this moment with these thresholds (offer, ask or quiet), and
        # whether an offer would be the right process with the right columns.
        live = live_outcome(row, decisions, th)
        scores |= {"live_outcome": live["outcome"], "live_reason": live["reason"]}
        if live["outcome"] in ("offer", "ask"):
            scores["live_right"] = live["right"]
        trace.done(output={"top": process.top, "p_top": round(process.p_top, 4),
                           "probabilities": {k: d.probabilities for k, d in decisions.items()}}, scores=scores)
    return decisions


def live_outcome(row: dict[str, Any], decisions: dict[str, Decision], th: Thresholds) -> dict[str, Any]:
    """The live desk's decision at one moment, as `simulate` makes it, with no column answered by the person."""
    match = matcher.match_verdict(decisions, th)
    sop = sops.by_id(match.sop_id) if match.outcome == "offer" else None
    attachment = (row["context"].get("mail") or {}).get("attachment")
    if sop and sop.row_fields and attachment:
        match = matcher.column_verdict(match, sop, decisions, th)
    if match.outcome != "ask":
        match, _ = matcher.settle(match, row["context"], row["clicks"])
    case = json.loads((DATA / f"{row['case']}.json").read_text())
    truth = (case["work_item"].get("expected") or {}).get("mapping") or {}
    right = match.sop_id == row["sop"] and all(truth.get(f) == c for f, c in match.mapping.items() if f in truth)
    if match.outcome == "ask":
        right = match.sop_id == row["sop"]  # a question about the right process is fine; the clerk answers it
    return {"outcome": match.outcome, "reason": match.reason, "right": bool(right)}


async def judge_rows(judge: Judge, rows: list[dict[str, Any]], cfg: PoolConfig, cols: PoolConfig,
                     parallel: int = 6, th: Thresholds | None = None) -> list[dict[str, Decision]]:
    gate = asyncio.Semaphore(parallel)

    async def one(row: dict[str, Any]) -> dict[str, Decision]:
        async with gate:
            return await judge_moment(judge, cfg, cols, row, th)

    return list(await asyncio.gather(*(one(r) for r in rows)))


def repool(decisions: dict[str, Decision], cfg: PoolConfig, cols: PoolConfig) -> dict[str, Decision]:
    """Apply other pooling weights to stored judge output. No model call.

    The process question and the column questions have their own weights: run counts and
    header counts are different kinds of prior.
    """
    out = {}
    for key, d in decisions.items():
        if set(d.probabilities) == {"yes", "no"}:
            out[key] = d
            continue
        weights = cols if key.startswith((matcher.COL, matcher.COL2)) else cfg
        final = pool(d.jev, d.prior, weights.a, weights.b)
        top, p_top, margin = top_and_margin(final)
        out[key] = d.model_copy(update={"probabilities": final, "top": top, "p_top": p_top, "margin": margin})
    return out


# -------------------------------------------------------------------- scoring


def same_rows(a: list[dict[str, str]], b: list[dict[str, str]]) -> bool:
    key = lambda rows: sorted(json.dumps(r, sort_keys=True) for r in rows)  # noqa: E731
    return key(a) == key(b)


def simulate(trace: list[dict[str, Any]], judged: list[dict[str, Decision]], th: Thresholds,
             case: dict[str, Any]) -> dict[str, Any]:
    """Replay one trace through the handover policy: when is a plan offered, and is it right?"""
    true_id = trace[0]["sop"]
    true_sop = sops.by_id(true_id) if true_id != "none" else None
    truth = (case["work_item"].get("expected") or {}).get("mapping") or {}
    should = any(r["clear"] and r["left_true"] >= matcher.MIN_ACTIONS for r in trace)
    result = {"case": trace[0]["case"], "sop": true_id, "should": should, "offer_at": None, "offered": None,
              "right": False, "wrong": False, "questions": 0, "share": 0.0, "left": 0, "reasons": []}
    for row, decisions in zip(trace, judged):
        match = matcher.match_verdict(decisions, th)
        sop = sops.by_id(match.sop_id) if match.outcome == "offer" else None
        attachment = (row["context"].get("mail") or {}).get("attachment")
        resolved: dict[str, str] = {}
        if sop and sop.row_fields and attachment:
            match = matcher.column_verdict(match, sop, decisions, th)
            if match.outcome == "ask":
                result["questions"] += len(match.unsure)
                if sop.id != true_id:  # a question about the wrong process is already a wrong interruption
                    result |= {"offer_at": row["k"], "offered": sop.id, "wrong": True}
                    return result
                resolved = {f: truth[f] for f in match.unsure if f in truth}  # the person answers correctly
                match = matcher.column_verdict(match, sop, decisions, th, resolved)
        match, pending = matcher.settle(match, row["context"], row["clicks"])
        result["reasons"].append(match.reason)
        if match.outcome != "offer":
            continue
        rows_right = true_sop is not None and same_rows(pending["rows"], expected_rows(case, true_sop))
        right = sop.id == true_id and rows_right
        result |= {"offer_at": row["k"], "offered": sop.id, "right": right, "wrong": not right, "left": pending["left"],
                   "share": pending["left"] / row["total_true"] if right and row["total_true"] else 0.0}
        return result
    return result


def traces_of(rows: list[dict[str, Any]], judged: list[dict[str, Decision]]) -> dict[str, tuple[list, list]]:
    out: dict[str, tuple[list, list]] = {}
    for row, d in zip(rows, judged):
        out.setdefault(row["case"], ([], []))
        out[row["case"]][0].append(row)
        out[row["case"]][1].append(d)
    return out


def handover_metrics(rows: list[dict[str, Any]], judged: list[dict[str, Decision]], th: Thresholds,
                     split: str | None = None) -> dict[str, Any]:
    cases = {c["case_id"]: c for c in load_cases()}
    runs = [simulate(trace, d, th, cases[name]) for name, (trace, d) in traces_of(rows, judged).items()
            if split is None or trace[0]["split"] == split]
    should = [r for r in runs if r["should"]]
    right = [r for r in runs if r["right"]]
    wrong = [r for r in runs if r["wrong"]]
    questions = sum(r["questions"] for r in runs)
    return {
        "traces": len(runs), "should_hand_over": len(should), "right": len(right), "wrong": len(wrong),
        "missed": sum(1 for r in should if r["offer_at"] is None),
        "rightly_quiet": sum(1 for r in runs if not r["should"] and r["offer_at"] is None),
        "questions": questions,
        "share": sum(r["share"] for r in right) / len(should) if should else 0.0,  # of the work, over all that should
        "actions_per_handover": sum(r["left"] for r in right) / len(right) if right else 0.0,
        # offer_at is the zero-based index of the click, so +1 gives how many clicks the person had made
        "offer_after_action": sum(r["offer_at"] + 1 for r in right) / len(right) if right else 0.0,
        "utility": sum(r["share"] for r in right) - WRONG_COST * len(wrong) - ASK_COST * questions,
        "runs": runs,
    }


def probability_metrics(rows: list[dict[str, Any]], judged: list[dict[str, Decision]],
                        split: str | None = None) -> dict[str, dict[str, float]]:
    """Top-1, Brier and log loss per question type, on moments of the given split."""
    cases = {c["case_id"]: c for c in load_cases()}
    buckets: dict[str, list[tuple[dict[str, float], str]]] = {}
    for row, decisions in zip(rows, judged):
        if split and row["split"] != split:
            continue
        if row["sop"] != "none" and row["clear"]:  # the process is only knowable once the evidence is on screen
            buckets.setdefault("process", []).append((decisions[matcher.PROCESS].probabilities, row["sop"]))
        buckets.setdefault("working", []).append(
            (decisions[matcher.WORKING].probabilities, "yes" if row["clear"] else "no"))
        truth = (cases[row["case"]]["work_item"].get("expected") or {}).get("mapping") or {}
        for field, column in truth.items():
            d = decisions.get(f"{matcher.COL}{row['sop']}:{field}")
            if d:
                buckets.setdefault("column (unseen header)" if row["unseen_header"] else "column", []).append(
                    (d.probabilities, column))
    out = {}
    for name, items in buckets.items():
        n = len(items)
        top1 = sum(1 for p, y in items if max(p, key=p.get) == y) / n
        brier = sum(sum((p.get(k, 0.0) - (1.0 if k == y else 0.0)) ** 2 for k in p) for p, y in items) / n
        log_loss = -sum(math.log(max(p.get(y, 0.0), 1e-6)) for p, y in items) / n
        out[name] = {"n": n, "top1": top1, "brier": brier, "log_loss": log_loss}
    return out


def fit(rows: list[dict[str, Any]], judged: list[dict[str, Decision]]) -> tuple[PoolConfig, PoolConfig, Thresholds, list]:
    """Pooling weights by log loss (process and columns separately), thresholds by handover utility. Tune split only."""
    def best(question: str, grid_a: tuple[float, ...]) -> PoolConfig:
        found, lowest = PoolConfig(), float("inf")
        for a in grid_a:
            for b in (0.5, 1.0, 1.5, 2.0):
                w = PoolConfig(a=a, b=b)
                loss = probability_metrics(rows, [repool(d, w, w) for d in judged], "tune").get(question, {}).get("log_loss", 9.0)
                if loss < lowest - 1e-9:
                    found, lowest = w, loss
        return found

    best_cfg = best("process", (0.0, 0.25, 0.5, 1.0))
    best_cols = best("column", (0.0, 0.5, 1.0, 2.0, 3.0))
    pooled = [repool(d, best_cfg, best_cols) for d in judged]
    best_th, best_key, sweep = Thresholds(), None, []
    for gate in (0.5, 0.6, 0.7, 0.8, 0.9):
        for include in (0.5, 0.6, 0.7, 0.8, 0.9):
            th = Thresholds(gate=gate, include=include, exclude=0.3)
            m = handover_metrics(rows, pooled, th, "tune")
            sweep.append({"gate": gate, "include": include, "right": m["right"], "wrong": m["wrong"],
                          "missed": m["missed"], "share": round(m["share"], 3), "utility": round(m["utility"], 3)})
            key = (m["utility"], gate + include)  # ties go to the stricter setting
            if best_key is None or key > best_key:
                best_th, best_key = th, key
    return best_cfg, best_cols, best_th, sweep


SPLITS = ("tune", "heldout", "fresh")  # fresh: cases written after the settings were fitted, never tuned on


def splits_in(rows: list[dict[str, Any]]) -> list[str]:
    present = {r["split"] for r in rows}
    return [s for s in SPLITS if s in present] + sorted(present - set(SPLITS))


def gate_metrics(rows: list[dict[str, Any]], judged: list[dict[str, Decision]], th: Thresholds,
                 split: str | None = None) -> dict[str, float]:
    """Accuracy of the yes/no gate against the label "the work item on screen points to one process"."""
    pairs = [(d[matcher.WORKING].probabilities.get("yes", 0.0), r["clear"]) for r, d in zip(rows, judged)
             if split is None or r["split"] == split]
    n = len(pairs) or 1
    return {"n": len(pairs), "at_half": sum((p >= 0.5) == y for p, y in pairs) / n,
            "at_gate": sum((p >= th.gate) == y for p, y in pairs) / n, "always_yes": sum(y for _, y in pairs) / n}


def case_outcome(run: dict[str, Any]) -> str:
    if run["right"]:
        return "right"
    if run["wrong"]:
        return "wrong"
    return "missed" if run["should"] else "rightly quiet"


def format_cases(rows: list[dict[str, Any]], judged: list[dict[str, Decision]], th: Thresholds, split: str) -> str:
    """One line per case, and for every wrong or missed case what was on screen and what the matcher believed."""
    cases = {c["case_id"]: c for c in load_cases()}
    lines = [f"{'case':<48}{'process':<27}{'outcome':<15}{'after click':>12}{'asks':>6}"]
    notes = []
    for name, (trace, ds) in traces_of(rows, judged).items():
        if trace[0]["split"] != split:
            continue
        run = simulate(trace, ds, th, cases[name])
        outcome = case_outcome(run)
        at = str(run["offer_at"] + 1) if run["offer_at"] is not None else "-"
        lines.append(f"{name:<48}{run['sop']:<27}{outcome:<15}{at:>12}{run['questions']:>6}")
        if outcome not in ("wrong", "missed"):
            continue
        notes.append(f"{name} ({outcome}, true process {run['sop']}"
                     + (f", offered {run['offered']} after click {run['offer_at'] + 1}" if run["offered"] else "") + ")")
        # The moments around the evidence: up to the offer for a wrong one, the first labelled-clear ones for a miss.
        if run["offer_at"] is not None:
            shown = [k for k in range(len(trace)) if k <= run["offer_at"]][-3:]
        else:
            shown = [k for k, r in enumerate(trace) if r["clear"]][:4]
        for k in shown:
            r, d = trace[k], ds[k]
            mail = r["context"].get("mail") or {}
            email, file = mail.get("email") or {}, mail.get("attachment") or {}
            p = d[matcher.PROCESS]
            reason = run["reasons"][k] if k < len(run["reasons"]) else "offered"
            notes.append(f"  click {k + 1}: {(r['state']['actions_in_the_last_minute'] or [''])[-1]!s:<55} "
                         f"| email: {email.get('subject', '-')!s:<40} | file: {file.get('filename', '-')}")
            notes.append(f"           believed {p.top} p={p.p_top:.2f} (true {p.probabilities.get(r['sop'], 0.0):.2f}), "
                         f"gate p={d[matcher.WORKING].probabilities.get('yes', 0.0):.2f}, clear={r['clear']}, {reason}")
    return "\n".join(lines + ([""] + notes if notes else []))


def format_report(name: str, rows: list[dict[str, Any]], judged: list[dict[str, Decision]], th: Thresholds) -> str:
    splits = splits_in(rows)
    lines = [f"Process matching on the finance desk, judge '{name}'", ""]
    lines.append(f"{'question':<26}{'split':<9}{'n':>5}{'top-1':>8}{'Brier':>8}{'logloss':>9}")
    for split in splits:
        for q, m in probability_metrics(rows, judged, split).items():
            lines.append(f"{q:<26}{split:<9}{m['n']:>5}{m['top1']:>8.2f}{m['brier']:>8.3f}{m['log_loss']:>9.3f}")
    lines.append("")
    lines.append(f"{'gate':<9}{'moments':>8}{'acc p>=0.5':>12}{'acc p>=gate':>13}{'always yes':>12}   (gate={th.gate})")
    for split in splits:
        g = gate_metrics(rows, judged, th, split)
        lines.append(f"{split:<9}{g['n']:>8}{g['at_half']:>12.2f}{g['at_gate']:>13.2f}{g['always_yes']:>12.2f}")
    lines.append("")
    lines.append(f"{'handover':<9}{'traces':>7}{'should':>8}{'right':>7}{'wrong':>7}{'missed':>8}{'quiet ok':>10}"
                 f"{'asks':>6}{'work handed over':>18}{'actions each':>14}{'after action':>14}")
    for split in splits:
        m = handover_metrics(rows, judged, th, split)
        lines.append(f"{split:<9}{m['traces']:>7}{m['should_hand_over']:>8}{m['right']:>7}{m['wrong']:>7}{m['missed']:>8}"
                     f"{m['rightly_quiet']:>10}{m['questions']:>6}{m['share']:>17.0%} {m['actions_per_handover']:>13.1f}"
                     f"{m['offer_after_action']:>14.1f}")
    for split in splits:
        if split not in ("tune", "heldout"):  # the old splits keep their old report; new ones get the case list
            lines += ["", f"[{split}] per case", format_cases(rows, judged, th, split)]
    return "\n".join(lines)


def ablation(rows: list[dict[str, Any]], judged: list[dict[str, Decision]], cfg: PoolConfig, cols: PoolConfig,
             th: Thresholds) -> list[dict[str, Any]]:
    """What each source of evidence is worth: past runs alone, the judge alone, both. No model call."""
    variants = [("past runs only (no judge)", PoolConfig(a=1.0, b=0.0), PoolConfig(a=1.0, b=0.0)),
                ("judge only (no past runs)", PoolConfig(a=0.0, b=1.0), PoolConfig(a=0.0, b=1.0)),
                ("judge and past runs, fitted", cfg, cols)]
    out = []
    for name, c, k in variants:
        pooled = [repool(d, c, k) for d in judged]
        for split in splits_in(rows):
            pm, hm = probability_metrics(rows, pooled, split), handover_metrics(rows, pooled, th, split)
            out.append({"variant": name, "split": split,
                        "process_top1": pm.get("process", {}).get("top1"), "process_brier": pm.get("process", {}).get("brier"),
                        "column_top1": pm.get("column", {}).get("top1"),
                        "column_unseen_top1": pm.get("column (unseen header)", {}).get("top1"),
                        "right": hm["right"], "wrong": hm["wrong"], "missed": hm["missed"],
                        "should": hm["should_hand_over"], "share": hm["share"]})
    return out


def format_ablation(table: list[dict[str, Any]]) -> str:
    def num(v: float | None) -> str:
        return f"{v:.2f}" if v is not None else "-"

    lines = [f"{'evidence used':<30}{'split':<9}{'process top-1':>14}{'Brier':>7}{'column':>8}{'unseen col.':>12}"
             f"{'right':>7}{'wrong':>7}{'missed':>8}{'handed over':>13}"]
    for r in table:
        lines.append(f"{r['variant']:<30}{r['split']:<9}{num(r['process_top1']):>14}{num(r['process_brier']):>7}"
                     f"{num(r['column_top1']):>8}{num(r['column_unseen_top1']):>12}{r['right']:>7}{r['wrong']:>7}"
                     f"{r['missed']:>8}{r['share']:>12.0%}")
    return "\n".join(lines)


def hide_evidence(row: dict[str, Any], hide: set[str]) -> dict[str, Any]:
    """The same moment with some evidence taken away, to measure what each part of the screen is worth.
    attachment: the opened file; actions: the clerk's recent clicks and the tool in front;
    body: the email text (sender and subject stay); email: the whole email."""
    state = dict(row["state"])
    context = dict(row["context"])
    if "attachment" in hide:
        state.pop("open_attachment", None)
        context["mail"] = {**(context.get("mail") or {}), "attachment": None}
    if "actions" in hide:
        state.pop("actions_in_the_last_minute", None)
        state.pop("tool_in_front", None)
    if "body" in hide and state.get("open_email"):
        state["open_email"] = {k: v for k, v in state["open_email"].items() if k != "body"}
    if "email" in hide:
        state.pop("open_email", None)
    return {**row, "state": state, "context": context}


async def cmd_match(args: Any) -> None:
    from encore.cli import fitted_path
    from encore.judge import make_judge

    split = getattr(args, "split", None)
    if args.fit and split not in (None, "tune"):
        raise SystemExit("--fit sees the tune split only; leave out --split or use --split tune")
    if args.build or not TRACES.exists():
        built = await build(split=split)
        print(f"recorded {len(built)} moments" + (f" of the {split} split" if split else "") + f" -> {TRACES.relative_to(ROOT)}")
    rows = [r for r in load() if split is None or r["split"] == split]
    hide = os.getenv("ENCORE_HIDE", "")  # evidence ablation, e.g. "attachment" or "actions,attachment"
    if hide:
        rows = [hide_evidence(r, set(hide.split(","))) for r in rows]
    judge = make_judge(args.judge)
    if getattr(args, "settings", None):  # frozen settings from a file, for example a fit made before the fresh cases
        data = json.loads(Path(args.settings).read_text())
        cfg, cols, th = PoolConfig(**data["pool"]), PoolConfig(**data["pool_columns"]), Thresholds(**data["thresholds"])
        print(f"settings from {args.settings}: process a={cfg.a} b={cfg.b}, columns a={cols.a} b={cols.b}, "
              f"gate={th.gate} include={th.include}")
    else:
        cfg, cols, th = load_desk_fitted(judge.name)
    wording, _, prompt = matcher.gate_wording()
    print(f"gate wording {wording} (Langfuse prompt {prompt['name']} version {prompt['version'] or 'local'}), "
          f"second look {'on' if matcher.second_look_on() else 'off'}, {len(rows)} moments")
    judged = await judge_rows(judge, rows, cfg, cols, th=th)
    if args.fit:
        cfg, cols, th, sweep = fit(rows, judged)
        judged = [repool(d, cfg, cols) for d in judged]
        fitted_path(judge.name, "desk").write_text(json.dumps(
            {"pool": cfg.model_dump(), "pool_columns": cols.model_dump(), "thresholds": th.model_dump(),
             "sweep": sweep}, indent=2) + "\n")
        print(f"fitted on tune split: process a={cfg.a} b={cfg.b}, columns a={cols.a} b={cols.b}, "
              f"gate={th.gate} include={th.include}")
    print(format_report(judge.name, rows, judged, th))
    table = ablation(rows, judged, cfg, cols, th)
    print("\n" + format_ablation(table))
    latency = sorted(d[matcher.PROCESS].latency_ms for d in judged)
    print(f"\nmedian judge call {latency[len(latency) // 2]:.0f} ms over {len(latency)} moments")
    (ROOT / "out").mkdir(exist_ok=True)
    detail = [{"case": r["case"], "split": r["split"], "sop": r["sop"], "hard": r["hard"], "k": r["k"],
               "last_action": (r["state"].get("actions_in_the_last_minute") or [""])[-1], "left_true": r["left_true"],
               "clear": r["clear"],
               "p_true": d[matcher.PROCESS].probabilities.get(r["sop"], 0.0), "top": d[matcher.PROCESS].top,
               "p_top": d[matcher.PROCESS].p_top, "p_working": d[matcher.WORKING].probabilities.get("yes", 0.0),
               "probabilities": {k: v.probabilities for k, v in d.items()}}
              for r, d in zip(rows, judged)]
    splits = splits_in(rows)
    tag = "_".join(t for t in (getattr(args, "tag", None) or split, f"hide-{hide.replace(',', '+')}" if hide else "",
                               os.getenv("ENCORE_RUN_TAG", "")) if t)
    (ROOT / f"out/match_{judge.name}{'_' + tag if tag else ''}.json").write_text(json.dumps(
        {"judge": judge.name, "wording": wording, "gate_prompt": prompt, "second_look": matcher.second_look_on(),
         "run": os.getenv("ENCORE_RUN_TAG", ""), "pool": cfg.model_dump(),
         "pool_columns": cols.model_dump(), "thresholds": th.model_dump(),
         "probabilities": {s: probability_metrics(rows, judged, s) for s in splits}, "ablation": table,
         "gate": {s: gate_metrics(rows, judged, th, s) for s in splits},
         "moments": detail,
         "handover": {s: {k: v for k, v in handover_metrics(rows, judged, th, s).items()} for s in splits}},
        indent=2))
    aclose = getattr(judge, "aclose", None)
    if aclose:
        await aclose()
    tracing.flush()
