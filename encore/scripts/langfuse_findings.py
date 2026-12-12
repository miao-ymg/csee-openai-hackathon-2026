"""Pull the judged desk moments of one wording back out of Langfuse and list the wrong ones by cause.

    uv run python scripts/langfuse_findings.py v1            # text report
    uv run python scripts/langfuse_findings.py v1 v2 --json  # also writes out/langfuse_findings_<w>.json
    uv run python scripts/langfuse_findings.py v5 --run L1 --json   # one tagged run (ENCORE_RUN_TAG=L1), all splits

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

Live decisions: the judge's answers from each trace are replayed through the live desk policy
(match verdict, column verdict with the second look, settle) with the thresholds of --settings and
the screen of that moment from eval/traces.jsonl. A wrong offer, or a question about the wrong
process, is listed as "live: wrong offer". Only the replay is local; every answer comes from Langfuse.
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
    import time

    kwargs = {k: v for k, v in kwargs.items() if v is not None}
    cursor = None
    while True:
        for attempt in range(6):  # a long pull meets the odd network blip; try the same page again
            try:
                page = call(cursor=cursor, **kwargs)
                break
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(5)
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


def _scores(client, trace_ids: set[str], since: dt.datetime = SINCE, until: dt.datetime | None = None) -> dict[str, dict[str, Any]]:
    """Trace scores of the given traces, by trace id and score name (scores API v3)."""
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    for name in SCORE_NAMES:
        for s in _pages(client.api.scores.get_many, name=name, fields="subject", environment="default",
                        from_timestamp=since, to_timestamp=until, limit=100):
            subject = getattr(s, "subject", None)
            tid = getattr(subject, "id", None) if subject is not None else None
            if isinstance(subject, dict):
                tid = subject.get("id")
            if tid in trace_ids:
                out[tid][name] = s.value
    return out


def _generations(client, trace_ids: set[str], since: dt.datetime = SINCE, until: dt.datetime | None = None) -> dict[str, list[Any]]:
    out: dict[str, list[Any]] = defaultdict(list)
    for o in _pages(client.api.observations.get_many, name="judge.ask", type="GENERATION",
                    fields="core,basic,usage,metrics,model,trace_context", from_start_time=since, to_start_time=until,
                    limit=1000):
        if o.trace_id in trace_ids:
            out[o.trace_id].append(o)
    return out


def fetch_moments(client, judge: str, wording: str, with_calls: bool = False, run: str | None = None,
                  since: dt.datetime | None = None, until: dt.datetime | None = None) -> list[dict[str, Any]]:
    """One dict per moment (latest trace per case and action) for this judge and wording tag.

    With `run`, only the traces of that tagged run (ENCORE_RUN_TAG); without it, untagged ones.
    `since` skips older traces, which makes the pull much faster."""
    since = since or SINCE
    latest: dict[tuple[str, int], Any] = {}
    for o in _pages(client.api.observations.get_many, name="eval.moment", is_root_observation=True,
                    fields="core,basic,io,metadata,trace_context", from_start_time=since, to_start_time=until, limit=1000):
        tags = set(o.tags or [])
        if judge not in tags or f"wording:{wording}" not in tags:
            continue
        if run is not None and f"run:{run}" not in tags:
            continue
        if run is None and ("ablation" in tags or any(t.startswith("run:") for t in tags)):
            continue
        meta = o.metadata or {}
        key = (meta.get("case"), int(meta.get("action")))
        if key not in latest or o.start_time > latest[key].start_time:
            latest[key] = o
    trace_ids = {o.trace_id for o in latest.values()}
    scores_until = until + dt.timedelta(minutes=30) if until else None  # scores are written as a moment ends
    scores = _scores(client, trace_ids, since, scores_until)
    calls = _generations(client, trace_ids, since, scores_until) if with_calls else {}
    out = []
    for (case, k), o in sorted(latest.items()):
        meta, state, output, sc = o.metadata or {}, _json(o.input) or {}, _json(o.output) or {}, scores.get(o.trace_id, {})
        tags = set(o.tags or [])
        probs = (output.get("probabilities") or {})
        working = (probs.get("working") or {}).get("yes", sc.get("p_working"))
        gens = calls.get(o.trace_id, [])
        out.append({
            "trace_id": o.trace_id, "case": case, "action": k,
            "split": next((sp for sp in ("tune", "heldout", "fresh") if sp in tags), "tune"),
            "prompt": next((t for t in tags if t.startswith("prompt:")), None),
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


_ROWS: dict[tuple[str, int], dict[str, Any]] = {}


def live_replay(moments: list[dict[str, Any]], settings: str) -> None:
    """Add m["live"] = {outcome, reason, right} to every moment: the live desk policy on the traced answers."""
    from encore import matcheval
    from encore.judge import top_and_margin
    from encore.policy import Thresholds
    from encore.schema import Decision

    if not _ROWS:
        _ROWS.update({(r["case"], r["k"]): r for r in matcheval.load()})
    th = Thresholds(**json.loads((ROOT / settings).read_text())["thresholds"])
    for m in moments:
        row = _ROWS.get((m["case"], m["action"]))
        probs = m["probabilities"] or {}
        if row is None or "process" not in probs or "working" not in probs:
            m["live"] = None
            continue
        decisions = {}
        for key, dist in probs.items():
            top, p_top, margin = top_and_margin(dist)
            decisions[key] = Decision(question_id=key, probabilities=dist, top=top, p_top=p_top, margin=margin)
        m["live"] = matcheval.live_outcome(row, decisions, th)


def live_wrong(m: dict[str, Any]) -> bool:
    live = m.get("live")
    return bool(live) and live["outcome"] in ("offer", "ask") and not live["right"]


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


def report(judge: str, wording: str, moments: list[dict[str, Any]], run: str | None = None) -> str:
    counts = ", ".join(f"{sum(1 for m in moments if m['split'] == sp)} {sp}" for sp in ("tune", "heldout", "fresh"))
    lines = [f"Langfuse findings, judge {judge}, wording {wording}{f', run {run}' if run else ''}: {len(moments)} moments ({counts})"]
    prompts = sorted({m.get("prompt") for m in moments if m.get("prompt")})
    if prompts:
        lines.append(f"  gate prompt: {', '.join(prompts)}")
    for split in ("tune", "heldout", "fresh"):
        s = summary(moments, split)
        if not s["n"]:
            continue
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
    if any(m.get("live") for m in moments):
        lines.append("\nlive decisions (replayed from the traced answers)")
        for split in ("tune", "heldout", "fresh"):
            ms = [m for m in moments if m["split"] == split and m.get("live")]
            if ms:
                tally = defaultdict(int)
                for m in ms:
                    tally[m["live"]["outcome"]] += 1
                lines.append(f"  {split:<8} {dict(tally)}  wrong offers or asks about the wrong process: {sum(map(live_wrong, ms))}")
        wrong = [m for m in moments if live_wrong(m)]
        lines.append(f"\nlive: wrong offer ({len(wrong)})")
        for m in wrong:
            lines.append(f"  {m['case']} #{m['action']} [{m['split']}] {m['live']['outcome']} {m['top']} "
                         f"({m['live']['reason']}); on screen: {on_screen(m['state'])}  trace {m['trace_id']}")
            lines += [f"      {c}" for c in column_mistakes(m)]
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
    ap.add_argument("--run", default=None, help="only the traces of this run tag (ENCORE_RUN_TAG)")
    ap.add_argument("--settings", default="eval/fitted_desk_openai_v5.json", help="thresholds for the live replay")
    ap.add_argument("--since", default=None, help="only traces started after this time, e.g. 2026-12-12T19:30:00Z")
    args = ap.parse_args()
    from encore.cli import load_env

    load_env()
    from langfuse import get_client

    client = get_client()
    for wording in args.wordings:
        since = dt.datetime.fromisoformat(args.since.replace("Z", "+00:00")) if args.since else None
        moments = fetch_moments(client, args.judge, wording, with_calls=True, run=args.run, since=since)
        if not moments:
            print(f"no eval.moment traces for judge {args.judge} with tag wording:{wording}")
            continue
        live_replay(moments, args.settings)
        print(report(args.judge, wording, moments, args.run) + "\n")
        if args.json:
            slim = [{k: v for k, v in m.items() if k not in ("state", "probabilities")} | {
                "on_screen": on_screen(m["state"]), "last_click": last_click(m["state"]), "cause": cause(m),
                "live_wrong": live_wrong(m)}
                for m in moments]
            path = ROOT / f"out/langfuse_findings_{wording}{'_' + args.run if args.run else ''}.json"
            path.write_text(json.dumps({"judge": args.judge, "wording": wording, "run": args.run,
                                        "summary": {s: summary(moments, s) for s in ("tune", "heldout", "fresh")},
                                        "moments": slim}, indent=2, default=str))


if __name__ == "__main__":
    main()
