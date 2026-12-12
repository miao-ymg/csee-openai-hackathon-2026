"""Pull the judged desk moments of one wording back out of Langfuse and list the wrong ones by cause.

    uv run python scripts/langfuse_findings.py v1            # text report
    uv run python scripts/langfuse_findings.py v1 v2 --json  # also writes out/langfuse_findings_<w>.json

Everything about the judge's behaviour comes from the Langfuse API: the `eval.moment` traces sent
by `encore match` (input = what was on screen, output = the probabilities, tags = judge, split,
wording) and their scores (`correct`, `expected`, `believed`, `p_working`, ...), plus the
`judge.ask` generations under them for latency and cost. Only the column labels (which column holds
which field) are read from desk/data, because they are not in the traces. If a moment was judged
more than once with the same wording, the latest trace counts.

Causes of a wrong moment (`correct` false), in this order:
  wrong process      the evidence was clear, but the judge put another process on top
  gate yes too early the gate said yes (p_working >= 0.5) although the expected belief was quiet
                     (evidence not yet on screen, or an email that needs no process)
  gate no, clear     the right process was on top, but the gate said no although the evidence was clear
Column mistakes are listed apart: the top column for a field differs from the labelled one.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SINCE = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
SCORE_NAMES = ("correct", "expected", "believed", "p_working", "working_correct", "process_correct", "p_true_process")


def _pages(call, **kwargs):
    cursor = None
    while True:
        page = call(cursor=cursor, **kwargs)
        yield from page.data
        cursor = getattr(page.meta, "cursor", None)
        if not cursor:
            return


def _json(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _scores(client, trace_ids: set[str]) -> dict[str, dict[str, Any]]:
    """Trace scores of the given traces, by trace id and score name (scores API v3)."""
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    for name in SCORE_NAMES:
        for s in _pages(client.api.scores.get_many, name=name, fields="subject", environment="default",
                        from_timestamp=SINCE, limit=100):
            subject = getattr(s, "subject", None)
            tid = getattr(subject, "id", None) if subject is not None else None
            if isinstance(subject, dict):
                tid = subject.get("id")
            if tid in trace_ids:
                out[tid][name] = s.value
    return out


def _generations(client, trace_ids: set[str]) -> dict[str, list[Any]]:
    out: dict[str, list[Any]] = defaultdict(list)
    for o in _pages(client.api.observations.get_many, name="judge.ask", type="GENERATION",
                    fields="core,basic,usage,metrics,model,trace_context", from_start_time=SINCE, limit=1000):
        if o.trace_id in trace_ids:
            out[o.trace_id].append(o)
    return out


def fetch_moments(client, judge: str, wording: str, with_calls: bool = False) -> list[dict[str, Any]]:
    """One dict per moment (latest trace per case and action) for this judge and wording tag."""
    latest: dict[tuple[str, int], Any] = {}
    for o in _pages(client.api.observations.get_many, name="eval.moment", is_root_observation=True,
                    fields="core,basic,io,metadata,trace_context", from_start_time=SINCE, limit=1000):
        tags = set(o.tags or [])
        if judge not in tags or f"wording:{wording}" not in tags or "ablation" in tags:
            continue
        meta = o.metadata or {}
        key = (meta.get("case"), int(meta.get("action")))
        if key not in latest or o.start_time > latest[key].start_time:
            latest[key] = o
    trace_ids = {o.trace_id for o in latest.values()}
    scores = _scores(client, trace_ids)
    calls = _generations(client, trace_ids) if with_calls else {}
    out = []
    for (case, k), o in sorted(latest.items()):
        meta, state, output, sc = o.metadata or {}, _json(o.input) or {}, _json(o.output) or {}, scores.get(o.trace_id, {})
        tags = set(o.tags or [])
        probs = (output.get("probabilities") or {})
        working = (probs.get("working") or {}).get("yes", sc.get("p_working"))
        gens = calls.get(o.trace_id, [])
        out.append({
            "trace_id": o.trace_id, "case": case, "action": k,
            "split": "heldout" if "heldout" in tags else "tune",
            "true_process": meta.get("true_process"), "hard": meta.get("hard") in (True, "true", "True"),
            "clear": meta.get("evidence_clear") in (True, "true", "True"),
            "state": state, "top": output.get("top"), "p_top": output.get("p_top"), "p_working": working,
            "probabilities": probs, "scores": sc,
            "believed": sc.get("believed"), "expected": sc.get("expected"),
            "correct": sc.get("correct"),
            "seconds": (o.end_time - o.start_time).total_seconds() if o.end_time else None,
            "calls": len(gens),
            "cost": sum((g.total_cost or 0.0) for g in gens) if gens else None,
            "has_usage": any(g.usage_details for g in gens),
            "call_seconds": [g.latency / 1000 if g.latency and g.latency > 100 else g.latency for g in gens if g.latency],
            "model": next((g.model for g in gens if g.model), None),
        })
    return out


def _bool(v: Any) -> bool | None:
    if v is None:
        return None
    return v in (True, 1, 1.0, "true", "True")


def cause(m: dict[str, Any]) -> str | None:
    if _bool(m["correct"]) is not False:
        return None
    expected = m["expected"]
    if expected != "quiet" and m["top"] != expected:
        return "wrong process"
    if expected == "quiet":
        return "gate yes too early" if m["true_process"] != "none" else "gate yes on an email that needs no process"
    return "gate no, clear"


def column_mistakes(m: dict[str, Any]) -> list[str]:
    case = json.loads((ROOT / "desk/data" / f"{m['case']}.json").read_text())
    truth = (case["work_item"].get("expected") or {}).get("mapping") or {}
    out = []
    for field, column in truth.items():
        d = m["probabilities"].get(f"col:{m['true_process']}:{field}")
        if d:
            top = max(d, key=d.get)
            if top != column:
                out.append(f"{field}: chose '{top}' ({d[top]:.2f}), label '{column}'")
    return out


def on_screen(state: dict[str, Any]) -> str:
    email, att = state.get("open_email"), state.get("open_attachment")
    parts = [f"tool {state.get('tool_in_front')}"]
    parts.append(f"email '{email['subject']}' from {email['from']}" if email else "no email open")
    if email:
        parts.append(f"attachment {att['filename']} open" if att else
                     (f"attachment {', '.join(email.get('attachments') or [])} not opened" if email.get("attachments") else "no attachment"))
    return "; ".join(parts)


def last_click(state: dict[str, Any]) -> str:
    return (state.get("actions_in_the_last_minute") or ["(none)"])[-1]


def summary(moments: list[dict[str, Any]], split: str | None) -> dict[str, Any]:
    ms = [m for m in moments if split is None or m["split"] == split]
    n = len(ms)
    if not n:
        return {"n": 0}
    rate = lambda key: sum(1 for m in ms if _bool(m["scores"].get(key))) / max(1, sum(1 for m in ms if m["scores"].get(key) is not None))  # noqa: E731
    gate = [(float(m["p_working"]), 1.0 if m["clear"] else 0.0) for m in ms if m["p_working"] is not None]
    proc = [m for m in ms if m["scores"].get("process_correct") is not None]
    return {"n": n, "correct": rate("correct"), "wrong": sum(1 for m in ms if _bool(m["correct"]) is False),
            "gate_right": rate("working_correct"), "gate_brier": sum((p - y) ** 2 for p, y in gate) / len(gate) * 2,
            "process_top1": rate("process_correct"), "process_n": len(proc),
            "p_true_process_mean": statistics.mean(float(m["scores"]["p_true_process"]) for m in proc) if proc else None,
            "causes": {c: sum(1 for m in ms if cause(m) == c) for c in sorted({cause(m) for m in ms} - {None})}}


def report(judge: str, wording: str, moments: list[dict[str, Any]]) -> str:
    lines = [f"Langfuse findings, judge {judge}, wording {wording}: {len(moments)} moments "
             f"({sum(1 for m in moments if m['split'] == 'tune')} tune, {sum(1 for m in moments if m['split'] == 'heldout')} held-out)"]
    for split in ("tune", "heldout"):
        s = summary(moments, split)
        lines.append(f"  {split:<8} n={s['n']:<4} correct {s['correct']:.1%}  wrong {s['wrong']:<3} gate right {s['gate_right']:.1%}  "
                     f"gate Brier {s['gate_brier']:.3f}  process top-1 {s['process_top1']:.1%} (n={s['process_n']})  causes {s['causes']}")
    secs = [m["seconds"] for m in moments if m["seconds"] is not None]
    calls = [c for m in moments for c in m["call_seconds"]]
    if secs:
        q = statistics.quantiles(secs, n=20)
        lines.append(f"  latency per moment (eval.moment span): median {statistics.median(secs):.2f} s, p95 {q[18]:.2f} s, max {max(secs):.2f} s")
    if calls:
        lines.append(f"  judge.ask generations: {sum(m['calls'] for m in moments)}, median {statistics.median(calls):.2f} s each, model {moments[0]['model']}")
    if any(m["has_usage"] for m in moments):
        costs = [m["cost"] for m in moments if m["cost"] is not None]
        lines.append(f"  cost per moment: mean {statistics.mean(costs):.6f} USD, total {sum(costs):.4f} USD")
    else:
        lines.append("  cost per moment: not measurable, the judge.ask generations carry no token usage")
    by_cause: dict[str, list] = defaultdict(list)
    for m in moments:
        c = cause(m)
        if c:
            by_cause[c].append(m)
    for c in ("wrong process", "gate yes too early", "gate yes on an email that needs no process", "gate no, clear"):
        if not by_cause.get(c):
            continue
        lines.append(f"\n{c} ({len(by_cause[c])})")
        for m in by_cause[c]:
            lines.append(f"  {m['case']} #{m['action']} [{m['split']}{', hard' if m['hard'] else ''}] last click: {last_click(m['state'])}")
            lines.append(f"      on screen: {on_screen(m['state'])}")
            lines.append(f"      expected {m['expected']}, believed {m['believed']} (top {m['top']} {float(m['p_top'] or 0):.2f}, "
                         f"p_working {float(m['p_working'] or 0):.2f})  trace {m['trace_id']}")
    cols = [(m, column_mistakes(m)) for m in moments]
    cols = [(m, c) for m, c in cols if c]
    lines.append(f"\ncolumn mistakes ({len(cols)} moments)")
    for m, c in cols:
        lines.append(f"  {m['case']} #{m['action']} [{m['split']}] {'; '.join(c)}  trace {m['trace_id']}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("wordings", nargs="+")
    ap.add_argument("--judge", default="openai")
    ap.add_argument("--json", action="store_true", help="also write out/langfuse_findings_<wording>.json")
    args = ap.parse_args()
    from encore.cli import load_env

    load_env()
    from langfuse import get_client

    client = get_client()
    for wording in args.wordings:
        moments = fetch_moments(client, args.judge, wording, with_calls=True)
        if not moments:
            print(f"no eval.moment traces for judge {args.judge} with tag wording:{wording}")
            continue
        print(report(args.judge, wording, moments) + "\n")
        if args.json:
            slim = [{k: v for k, v in m.items() if k not in ("state", "probabilities")} | {
                "on_screen": on_screen(m["state"]), "last_click": last_click(m["state"]), "cause": cause(m)}
                for m in moments]
            path = ROOT / f"out/langfuse_findings_{wording}.json"
            path.write_text(json.dumps({"judge": args.judge, "wording": wording,
                                        "summary": {s: summary(moments, s) for s in ("tune", "heldout")},
                                        "moments": slim}, indent=2, default=str))


if __name__ == "__main__":
    main()
