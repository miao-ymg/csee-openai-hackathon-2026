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
from encore.policy import Thresholds, Verdict, verdict
from encore.schema import Decision, PageEvent

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out/decisions.jsonl"
TITLE = "Add customer quotes to Short Description"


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


def case_request(case_id: str) -> str | None:
    """The request of a case pack, for pages that do not show the work item themselves."""
    path = ROOT / f"cases/{case_id}.json"
    return json.loads(path.read_text()).get("request") if path.exists() else None


class Companion:
    def __init__(self, bridge: Any, judge: Judge, case_id: str, cfg: PoolConfig | None = None,
                 thresholds: Thresholds | None = None, log_path: Path | None = LOG, request: str | None = None) -> None:
        self.bridge, self.judge, self.case_id = bridge, judge, case_id
        self.cfg, self.th = cfg or PoolConfig(), thresholds or Thresholds()
        self.executor = Executor(bridge)
        self.log_path = log_path
        self.request = request or case_request(case_id)  # used only when the page shows no request
        self.recent: list[str] = []
        self.mode = "idle"  # idle | offer | ask | ask_product | confirm | running | done
        self.dismissed = False
        self.pending: dict[str, Any] = {}  # the quotes to add, and the field text before and after
        self.decisions: dict[str, Decision] = {}  # the last judged moment
        self.facts: dict[str, Any] = {}
        self.resolved: dict[str, bool] = {}  # the person's answers to close calls
        self.ask_unit: dict[str, Any] | None = None
        self.wait_for_evidence = False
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
        if ev.type == "scroll" and (ev.facts or {}).get("reviews"):
            line = "Scrolled to the product reviews"
        if line and line not in self.recent[-1:]:
            self.recent.append(line)
        if ev.typing or ev.type == "input":
            # The person is typing. Never interrupt; withdraw an open offer, they are doing it by hand.
            if self.mode in ("offer", "ask", "ask_product"):
                self.log("withdrawn", reason="person_typing")
                self.mode = "idle"
                await self.bridge.ui({"mode": "dot"})
            return
        if ev.type == "load" and self.mode in ("offer", "ask", "ask_product", "confirm", "done") and self.last_ui:
            await self.bridge.ui(self.last_ui)  # a page load wipes the card; put it back
        if self.dismissed or self.mode in ("confirm", "running", "done"):
            return
        if ev.type in ("click", "change", "load", "scroll"):
            await self.evaluate(ev.facts or await self.bridge.facts(), started=time.perf_counter())

    async def evaluate(self, facts: dict[str, Any], started: float) -> None:
        facts = dict(facts) | {"request": facts.get("request") or self.request}
        checkpoint = checkpoint_of(facts)
        product = facts.get("product") or {}
        # Only reviews of the product on screen can be quoted.
        reviews = [r for r in facts.get("reviews") or [] if not r.get("product_id") or r["product_id"] == product.get("id")]
        facts["reviews"] = reviews
        # One judgement per moment. While the judge is unsure the person is on this task, each new
        # action of theirs counts as a new moment, so evidence can add up.
        key = (checkpoint, product.get("id"), tuple(r.get("id") for r in reviews), facts["request"],
               len(self.recent) if self.wait_for_evidence else 0)
        if key == self.last_key:
            return
        self.last_key = key
        state = wf544.build_state(request=facts["request"], product_on_screen=product or None,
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
            self.decisions, self.facts, self.resolved = decisions, facts, {}
            v = verdict(decisions, self.th)
            self.wait_for_evidence = v.reason == "unsure_task"
            latency_ms = (time.perf_counter() - started) * 1000
            self.log("decision", checkpoint=checkpoint, outcome=v.outcome, reason=v.reason, latency_ms=round(latency_ms),
                     include=v.include, unsure=v.unsure, probabilities={k: d.probabilities for k, d in decisions.items()})
            print(trace_line(checkpoint, decisions, v, latency_ms), flush=True)
            await self.present(v)

    def selection(self, v: Verdict) -> dict[str, Any]:
        reviews = self.facts.get("reviews") or []
        return {"quotes": wf544.merge_units(wf544.quote_units(reviews), v.include, reviews),
                "before": self.facts.get("short_description")}

    async def present(self, v: Verdict) -> None:
        if v.outcome == "offer":
            self.pending = self.selection(v)
            await self.show("offer", meta=f"{wf544.runs_total()} past runs · 3 steps left", steps=self.steps("prepared"),
                            evidence=self.evidence() + [{"label": "Past runs", "quote": wf544.past_runs_line()}])
        elif v.outcome == "ask":
            units = {u["id"]: u for u in wf544.quote_units(self.facts.get("reviews") or [])}
            self.ask_unit = units[v.unsure[0]]
            others = f" {len(v.include)} other excerpt{'s are' if len(v.include) != 1 else ' is'} already selected."
            await self.show("ask", meta="Quote this one too?", evidence=[self.cite(self.ask_unit)],
                            note="This one is a close call." + (others if v.include else ""),
                            options=[{"key": "1", "label": "Yes, quote it", "detail": ""},
                                     {"key": "2", "label": "No, leave it out", "detail": ""}])
        elif v.outcome == "ask_product":
            name = (self.facts.get("product") or {}).get("name", "this product")
            await self.show("ask", meta=f"Is {name} the product the request means?",
                            note="The name in the request is spelled differently.",
                            options=[{"key": "1", "label": "Yes, same product", "detail": ""},
                                     {"key": "2", "label": "No, leave it", "detail": ""}])
            self.mode = "ask_product"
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
    def source(quote: dict[str, Any]) -> str:
        return f"Review {quote['review_id']} · {quote.get('author') or 'customer'} · Approved"

    def cite(self, quote: dict[str, Any]) -> dict[str, str]:
        return {"label": self.source(quote), "quote": quote["quote"]}

    def evidence(self) -> list[dict[str, str]]:
        return [self.cite(q) for q in self.pending.get("quotes", [])]

    # ----------------------------------------------------------------- UI input

    async def on_ui(self, msg: dict[str, Any]) -> None:
        action, value = msg.get("action"), str(msg.get("value"))
        if action == "dismiss":
            await self.dismiss()
        elif action == "accept" and self.mode == "offer":
            await self.prepare()
        elif action == "choose" and self.mode == "ask" and self.ask_unit and value in ("1", "2"):
            self.resolved[self.ask_unit["id"]] = value == "1"
            self.log("answered", excerpt=self.ask_unit["id"], quote_it=value == "1")
            v = verdict(self.decisions, self.th, self.resolved)
            if v.outcome == "offer":  # they have just answered, so go on to the edit; saving still waits for Enter
                self.pending = self.selection(v)
                await self.prepare()
            else:
                await self.present(v)
        elif action == "choose" and self.mode == "ask_product":
            if value == "1":
                self.decisions["same_product"] = _yes(self.decisions["same_product"])
                self.log("answered", product_confirmed=True)
                await self.present(verdict(self.decisions, self.th, self.resolved))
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
        self.log("accepted", reviews=[q["review_id"] for q in self.pending["quotes"]])
        await self.bridge.ui({"mode": "progress", "title": TITLE, "meta": "Preparing the edit", "steps": self.steps("prepared")})
        started = time.perf_counter()
        try:
            before, after = await self.executor.prepare_quote([q["quote"] for q in self.pending["quotes"]])
        except Aborted:
            self.log("stopped", during="prepare")
            return
        self.agent_ms += (time.perf_counter() - started) * 1000
        self.pending |= {"before": before, "after": after}
        await self.show("confirm", meta="Nothing is saved yet", steps=self.steps("saved"),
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
                            steps=self.steps("none"), evidence=self.evidence())
        else:
            await self.show("done", meta="Saved, but the text read back differs. Please check the field.",
                            note=f"Read back: {result['saved'][:120]}")


def trace_line(checkpoint: str, decisions: dict[str, Decision], v: Verdict, latency_ms: float) -> str:
    """One terminal line per judged moment: how the evidence added up and what was decided."""
    parts = [f"{name} {decisions[name].probabilities.get('yes', 0.0):.2f}" for name in ("task", "same_product") if name in decisions]
    if "next_step" in decisions:
        d = decisions["next_step"]
        parts.append(f"next_step {d.top} {d.p_top:.2f} (+{d.margin:.2f})")
    excerpts = [f"{k.removeprefix(wf544.UNIT)}={d.probabilities.get('yes', 0.0):.2f}" for k, d in decisions.items() if k.startswith(wf544.UNIT)]
    if excerpts:
        parts.append("excerpts " + " ".join(excerpts))
    return f"[{checkpoint:<13}] {' | '.join(parts)}  ->  {v.outcome.upper()} ({v.reason}, {latency_ms:.0f} ms)"


def _yes(d: Decision) -> Decision:
    return d.model_copy(update={"probabilities": {"yes": 1.0, "no": 0.0}, "top": "yes", "p_top": 1.0, "margin": 1.0})


async def run_companion(args: Any) -> None:
    from encore.browser import Bridge
    from encore.cli import load_fitted
    from encore.judge import make_judge

    judge = make_judge(args.judge)
    cfg, th = load_fitted(judge.name)
    # --root and --adapter let the same loop run on a page outside this project (see cli.py).
    bridge = Bridge(getattr(args, "root", None) or ROOT, headless=args.headless,
                    adapter=getattr(args, "adapter", None))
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
