"""The live loop for workflow 544: watch, judge at step boundaries, offer / ask / stay quiet, act.

inspect -> ask -> confirm scope -> resume -> verify.
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from encore import wf544
from encore.executor import Aborted, Executor
from encore.judge import Judge, PoolConfig, decide
from encore.policy import Thresholds, verdict
from encore.schema import Decision, PageEvent

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out/decisions.jsonl"
TITLE = "Add a customer quote to Short Description"


def checkpoint_of(facts: dict[str, Any]) -> str:
    if facts.get("product") and facts.get("reviews"):
        return "reviews_open"
    if facts.get("product"):
        return "product_open"
    return "request_only"


def describe(ev: PageEvent) -> str | None:
    name = (ev.target or ev.role or "").strip()[:60]
    if ev.type == "click":
        return f"Clicked {name}"
    if ev.type in ("input", "change"):
        return f"Typed in {name}"
    if ev.type == "load":
        return f"Opened page {ev.title or ev.url}"
    return None


class Companion:
    def __init__(self, bridge: Any, judge: Judge, case_id: str, cfg: PoolConfig | None = None,
                 thresholds: Thresholds | None = None, log_path: Path | None = LOG) -> None:
        self.bridge, self.judge, self.case_id = bridge, judge, case_id
        self.cfg, self.th = cfg or PoolConfig(), thresholds or Thresholds()
        self.executor = Executor(bridge)
        self.log_path = log_path
        self.recent: list[str] = []
        self.mode = "idle"  # idle | offer | ask | ask_product | confirm | running | done
        self.dismissed = False
        self.product_confirmed = False
        self.pending: dict[str, Any] = {}
        self.options: list[dict[str, Any]] = []
        self.last_key: Any = None
        self.agent_ms = 0.0
        self.lock = asyncio.Lock()
        self.history: list[dict[str, Any]] = []
        self.last_ui: dict[str, Any] | None = None
        bridge.on_event(self.on_event)
        bridge.on_ui(self.on_ui)

    # ------------------------------------------------------------------ logging

    def log(self, kind: str, **data: Any) -> None:
        entry = {"t": round(time.time(), 3), "case": self.case_id, "kind": kind, **data}
        self.history.append(entry)
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    async def show(self, mode: str, **fields: Any) -> None:
        self.mode = mode if mode not in ("dot", "hide", "progress") else self.mode
        self.last_ui = {"mode": mode, "title": TITLE, **fields}
        await self.bridge.ui(self.last_ui)

    # ------------------------------------------------------------------- events

    async def on_event(self, ev: PageEvent) -> None:
        if ev.actor == "agent":
            return
        line = describe(ev)
        if line and (not self.recent or self.recent[-1] != line):
            self.recent.append(line)
        if ev.typing or ev.type == "input":
            # The person is typing. Never interrupt; withdraw an open offer, they are doing it by hand.
            if self.mode in ("offer", "ask", "ask_product"):
                self.log("withdrawn", reason="person_typing")
                self.mode = "idle"
                await self.bridge.ui({"mode": "dot"})
            return
        if ev.type == "load" and self.mode in ("offer", "ask", "confirm", "done") and self.last_ui:
            await self.bridge.ui(self.last_ui)  # a page load wipes the card; put it back
        if self.dismissed or self.mode in ("confirm", "running", "done"):
            return
        if ev.type in ("click", "change", "load"):
            await self.evaluate(ev.facts or await self.bridge.facts(), started=time.perf_counter())

    async def evaluate(self, facts: dict[str, Any], started: float) -> None:
        checkpoint = checkpoint_of(facts)
        reviews = facts.get("reviews") or []
        product = facts.get("product") or {}
        key = (checkpoint, product.get("id"), tuple(r.get("id") for r in reviews), facts.get("request"), self.product_confirmed)
        if key == self.last_key:
            return
        self.last_key = key
        state = wf544.build_state(request=facts.get("request"), product_on_screen=product or None,
                                  page=facts.get("title") or "", recent_actions=self.recent, reviews=reviews)
        questions = wf544.questions_for(checkpoint, state)
        async with self.lock:
            try:
                decisions = await decide(self.judge, state, questions, self.cfg)
            except Exception as error:  # a failed judge call must never surprise the person
                self.log("judge_error", error=repr(error))
                await self.bridge.ui({"mode": "dot"})
                return
            if key != self.last_key:
                return  # the page moved on while we were asking
            if self.product_confirmed and "same_product" in decisions:
                decisions["same_product"] = _yes(decisions["same_product"])
            v = verdict(decisions, self.th)
            latency_ms = (time.perf_counter() - started) * 1000
            self.log("decision", checkpoint=checkpoint, outcome=v.outcome, reason=v.reason, latency_ms=round(latency_ms),
                     probabilities={k: d.probabilities for k, d in decisions.items()})
            print(trace_line(checkpoint, decisions, v.outcome, v.reason, latency_ms), flush=True)
            await self.present(v.outcome, v.reason, decisions, facts)

    async def present(self, outcome: str, reason: str, decisions: dict[str, Decision], facts: dict[str, Any]) -> None:
        quote_q = wf544.q_quote(facts.get("reviews") or [])
        by_id = {o.id: o for o in (quote_q.options if quote_q else [])}
        ranked = sorted(decisions["quote"].probabilities.items(), key=lambda kv: -kv[1]) if "quote" in decisions else []
        if outcome == "offer":
            option = by_id[ranked[0][0]]
            self.pending = option.payload | {"before": facts.get("short_description")}
            await self.show("offer", meta=f"{wf544.runs_total()} past runs · 3 steps left", steps=self.steps("prepared"),
                            evidence=[self.evidence(option.payload), {"label": "Past runs", "quote": wf544.past_runs_line()}])
        elif outcome == "ask":
            self.options = [by_id[i].payload for i, _ in ranked[:3]]
            note = "These are too close to call." if reason == "close_call" else "Not enough evidence to pick for you."
            await self.show("ask", meta="Which quote should go in Short Description?", note=note,
                            options=[{"key": str(n + 1), "label": f"“{p['quote']}”", "detail": self.source(p)}
                                     for n, p in enumerate(self.options)])
        elif outcome == "ask_product":
            name = (facts.get("product") or {}).get("name", "this product")
            self.mode = "ask_product"
            await self.bridge.ui({"mode": "ask", "title": TITLE, "meta": f"Is {name} the product the request means?",
                                  "note": "The name in the request is spelled differently.",
                                  "options": [{"key": "1", "label": "Yes, same product", "detail": ""},
                                              {"key": "2", "label": "No, leave it", "detail": ""}]})
        else:
            self.mode = "idle"
            await self.bridge.ui({"mode": "dot"})

    def steps(self, next_id: str) -> list[dict[str, str]]:
        out, reached = [], False
        for c in wf544.workflow()["checkpoints"]:
            if c["id"] == next_id:
                reached = True
                out.append({"label": c["label"], "state": "next"})
            else:
                out.append({"label": c["label"], "state": "todo" if reached else "done"})
        return out

    @staticmethod
    def source(payload: dict[str, Any]) -> str:
        return f"Review {payload['review_id']} · {payload.get('author') or 'customer'} · Approved"

    def evidence(self, payload: dict[str, Any]) -> dict[str, str]:
        return {"label": self.source(payload), "quote": payload["quote"]}

    # ----------------------------------------------------------------- UI input

    async def on_ui(self, msg: dict[str, Any]) -> None:
        action, value = msg.get("action"), msg.get("value")
        if action == "dismiss":
            await self.dismiss()
        elif action == "accept" and self.mode == "offer":
            await self.prepare()
        elif action == "choose" and self.mode == "ask":
            index = int(value) - 1 if str(value).isdigit() else -1
            if 0 <= index < len(self.options):
                self.pending = self.options[index] | {"before": None}
                self.log("answered", choice=self.pending["review_id"])
                await self.prepare()
        elif action == "choose" and self.mode == "ask_product":
            if str(value) == "1":
                self.product_confirmed = True
                self.log("answered", product_confirmed=True)
                await self.evaluate(await self.bridge.facts(), started=time.perf_counter())
            else:
                await self.dismiss()
        elif action == "confirm" and self.mode == "confirm":
            await self.commit()

    async def dismiss(self) -> None:
        """One Esc: stop anything in flight and stay silent for the rest of this case."""
        was = self.mode
        self.executor.abort = True
        self.dismissed = True
        self.log("dismissed", during=was)
        if was == "confirm" and self.pending.get("before") is not None:
            await self.executor.restore(self.pending["before"])
        self.mode = "idle"
        await self.bridge.ui({"mode": "hide"})

    async def prepare(self) -> None:
        self.mode = "running"
        self.log("accepted", review=self.pending.get("review_id"))
        await self.bridge.ui({"mode": "progress", "title": TITLE, "meta": "Preparing the edit", "steps": self.steps("prepared")})
        started = time.perf_counter()
        try:
            before, after = await self.executor.prepare_quote(self.pending["quote"])
        except Aborted:
            self.log("stopped", during="prepare")
            return
        self.agent_ms += (time.perf_counter() - started) * 1000
        self.pending |= {"before": before, "after": after}
        await self.show("confirm", meta="Nothing is saved yet", steps=self.steps("saved"),
                        evidence=[self.evidence(self.pending)],
                        preview={"field": "Short Description", "before": before, "after": after})

    async def commit(self) -> None:
        self.mode = "running"
        self.executor.consent = self.case_id  # the person pressed Enter for this case
        self.log("confirmed")
        await self.bridge.ui({"mode": "progress", "title": TITLE, "meta": "Saving", "steps": self.steps("saved")})
        started = time.perf_counter()
        try:
            result = await self.executor.commit(self.case_id, self.pending["after"])
        except Aborted:
            self.log("stopped", during="commit")
            return
        self.agent_ms += (time.perf_counter() - started) * 1000
        self.log("saved", **result, agent_ms=round(self.agent_ms))
        if result["verified"]:
            await self.show("done", meta=f"Saved and read back · done in {self.agent_ms / 1000:.0f} s",
                            steps=self.steps("none"), evidence=[self.evidence(self.pending)])
        else:
            await self.show("done", meta="Saved, but the text read back differs. Please check the field.",
                            note=f"Read back: {result['saved'][:120]}")


def trace_line(checkpoint: str, decisions: dict[str, Decision], outcome: str, reason: str, latency_ms: float) -> str:
    """One terminal line per judged moment: how the evidence added up and what was decided."""
    parts = []
    for name in ("task", "same_product", "any_fit"):
        if name in decisions:
            parts.append(f"{name} {decisions[name].probabilities.get('yes', 0.0):.2f}")
    for name in ("next_step", "quote"):
        if name in decisions:
            d = decisions[name]
            parts.append(f"{name} {d.top} {d.p_top:.2f} (+{d.margin:.2f})")
    return f"[{checkpoint:<13}] {' | '.join(parts)}  ->  {outcome.upper()} ({reason}, {latency_ms:.0f} ms)"


def _yes(d: Decision) -> Decision:
    return d.model_copy(update={"probabilities": {"yes": 1.0, "no": 0.0}, "top": "yes", "p_top": 1.0, "margin": 1.0})


async def run_companion(args: Any) -> None:
    from encore.browser import Bridge
    from encore.cli import load_fitted
    from encore.judge import make_judge

    judge = make_judge(args.judge)
    cfg, th = load_fitted(judge.name)
    bridge = Bridge(ROOT, headless=args.headless)
    await bridge.start()
    companion = Companion(bridge, judge, args.case, cfg, th)
    separator = "&" if "?" in args.site else "?"
    page = await bridge.open(f"{args.site}{separator}case={args.case}")
    print(f"Encore attached to {page.url} with judge '{judge.name}'. Close the browser window to stop.")
    try:
        await page.wait_for_event("close", timeout=0)
    finally:
        await bridge.stop()
        print_stats(companion.history)


def print_stats(history: list[dict[str, Any]] | None = None) -> None:
    if history is None:
        history = [json.loads(line) for line in LOG.read_text().splitlines()] if LOG.exists() else []
    decisions = [h for h in history if h["kind"] == "decision"]
    count = lambda kind: sum(1 for h in history if h["kind"] == kind)  # noqa: E731
    by_outcome: dict[str, int] = {}
    for d in decisions:
        by_outcome[d["outcome"]] = by_outcome.get(d["outcome"], 0) + 1
    latencies = sorted(d["latency_ms"] for d in decisions)
    print(f"moments judged: {len(decisions)}  {by_outcome}")
    print(f"accepted: {count('accepted')}  answered: {count('answered')}  confirmed: {count('confirmed')}  "
          f"saved: {count('saved')}  waved off: {count('dismissed')}  withdrawn while typing: {count('withdrawn')}")
    if latencies:
        print(f"evidence visible to card ready: median {latencies[len(latencies) // 2]} ms, max {latencies[-1]} ms")
