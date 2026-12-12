"""A local decision endpoint, so any companion (for example Fast Forward) can ask the same judge.

    uv run encore serve --port 8770

    POST /decide  {"request": "...", "product": {"name": "...", "sku": "..."},
                   "reviews": [{"id": "197", "author": "...", "status": "Approved", "text": "..."}],
                   "recent_actions": ["Opened product ..."], "page": "...",
                   "resolved": {"unit:198.4": false}}        # the person's answers to earlier close calls
    ->            {"outcome": "offer" | "ask" | "ask_product" | "quiet", "reason": "...",
                   "quotes": [{"review_id", "author", "quote"}],          # what to add, in page order
                   "ask": {"id", "review_id", "author", "quote"} | null,   # the excerpt that is a close call
                   "excerpts": [{"id", "review_id", "author", "quote", "p"}],
                   "gates": {"task": p, "same_product": p}, "latency_ms": n}
    GET /health   {"ok": true, "judge": "jev"}

It listens on 127.0.0.1 only. Probabilities are for logs and evaluation; a card should show the
evidence (which review, which words), never a percentage.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from encore import wf544
from encore.judge import Judge, PoolConfig, decide
from encore.policy import Thresholds, verdict
from encore.schema import YES, Decision

_cache: dict[str, dict[str, Decision]] = {}  # one model call per distinct moment


async def decide_moment(judge: Judge, cfg: PoolConfig, th: Thresholds, body: dict[str, Any]) -> dict[str, Any]:
    reviews = body.get("reviews") or []
    product = body.get("product") or None
    checkpoint = "reviews_open" if product and reviews else "product_open" if product else "request_only"
    state = wf544.build_state(request=body.get("request"), product_on_screen=product, page=body.get("page") or "",
                              recent_actions=body.get("recent_actions") or [], reviews=reviews)
    started = time.perf_counter()
    key = json.dumps(state, sort_keys=True)
    if key not in _cache:
        if len(_cache) >= 64:
            _cache.clear()
        _cache[key] = await decide(judge, state, wf544.questions_for(checkpoint, state), cfg)
    decisions = _cache[key]
    v = verdict(decisions, th, body.get("resolved"))
    units = wf544.quote_units(reviews)
    by_id = {u["id"]: u for u in units}

    def pick(u: dict[str, Any]) -> dict[str, Any]:
        return {k: u[k] for k in ("review_id", "author", "quote")}

    def p(name: str) -> float:
        return round(decisions[name].probabilities.get(YES, 0.0), 3)

    return {
        "checkpoint": checkpoint, "outcome": v.outcome, "reason": v.reason,
        "quotes": [pick(q) for q in wf544.merge_units(units, v.include, reviews)],
        "ask": {"id": v.unsure[0]} | pick(by_id[v.unsure[0]]) if v.outcome == "ask" else None,
        "excerpts": [{"id": u["id"]} | pick(u) | {"p": p(u["id"])} for u in units],
        "gates": {name: p(name) for name in ("task", "same_product") if name in decisions},
        "past_runs": wf544.past_runs_line(),
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }


async def match_moment(judge: Judge, cfg: PoolConfig, cols: PoolConfig, th: Thresholds,
                       body: dict[str, Any]) -> dict[str, Any]:
    """POST /match: which documented process the open work item belongs to, how sure, and the plan left.

    Body: {"context": <what window.__encoreContext() returns>, "recent": ["Clicked ...", ...],
           "resolved": {"<field id>": "<column the person chose>"}}. Same code path as the desk companion.
    """
    from encore import matcher
    from encore import sop as sops

    started = time.perf_counter()
    context = body.get("context") or {}
    recent = [str(a) for a in body.get("recent") or []][-10:]
    resolved = {str(k): str(v) for k, v in (body.get("resolved") or {}).items()}
    state = matcher.build_state(context, recent)
    decisions = await decide(judge, state, matcher.match_questions(sops.corpus("finance")), cfg)
    match = matcher.match_verdict(decisions, th)
    sop = sops.by_id(match.sop_id) if match.sop_id else None
    attachment = (context.get("mail") or {}).get("attachment")
    if sop and sop.row_fields and attachment and match.outcome == "offer":
        decisions |= await decide(judge, state, matcher.column_questions(sop, attachment), cols)
        match = matcher.column_verdict(match, sop, decisions, th, resolved)
    match, pending = matcher.settle(match, context, recent)
    ask = None
    if match.outcome == "ask" and sop and match.unsure:
        field = next(f for f in sop.row_fields if f.id == match.unsure[0])
        d = decisions[f"{matcher.COL}{sop.id}:{field.id}"]
        ask = {"field": field.id, "question": f"Which column is the {field.label}?",
               "options": [k for k, _ in sorted(d.probabilities.items(), key=lambda kv: -kv[1])[:3]]}
    process = decisions[matcher.PROCESS].probabilities
    values = pending.get("values") or {}
    return {
        "outcome": match.outcome, "reason": match.reason, "process": match.sop_id,
        "title": sop.title if sop else None,
        "p_process": round(match.p, 4), "p_working": round(match.p_working, 4),
        "probabilities": {k: round(v, 4) for k, v in sorted(process.items(), key=lambda kv: -kv[1])},
        "columns": match.mapping, "ask": ask,
        "plan": [{"id": st.id, "say": st.say, "state": st.state, "actions": len(st.actions), "outward": st.outward}
                 for st in pending.get("steps", [])],
        "actions_left": pending.get("left", 0), "rows": pending.get("rows", []),
        "reply": values.get("reply_text"), "reply_to": values.get("carrier"), "total": values.get("total"),
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }


def make_server(judge: Judge, cfg: PoolConfig, th: Thresholds, port: int = 8770,
                desk: tuple[PoolConfig, PoolConfig, Thresholds] | None = None) -> ThreadingHTTPServer:
    """The server plus its own event loop thread (the judge clients are async)."""
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, name="encore-judge-loop", daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")  # a page on another local port may call this
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._send(204, {})

        def do_GET(self) -> None:  # noqa: N802
            if self.path.rstrip("/") == "/health":
                self._send(200, {"ok": True, "judge": judge.name})
            else:
                self._send(404, {"error": "unknown path"})

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.rstrip("/")
            if path not in ("/decide", "/match"):
                return self._send(404, {"error": "unknown path"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if path == "/match":
                    work = match_moment(judge, *(desk or (PoolConfig(), PoolConfig(a=1.0), Thresholds())), body)
                else:
                    work = decide_moment(judge, cfg, th, body)
                future = asyncio.run_coroutine_threadsafe(work, loop)
                self._send(200, future.result(timeout=30))
            except Exception as error:  # the caller should stay quiet when the judge cannot answer
                self._send(500, {"outcome": "quiet", "reason": "judge_error", "error": repr(error)})

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
