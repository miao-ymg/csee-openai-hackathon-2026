"""The live loop on the finance desk: match the work in progress to a documented process, show the
remaining steps as one plan, and after one approval carry all of them out.

watch -> match (with confidence) -> plan -> one approval -> run, visibly -> verify.
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from encore import matcher, tracing
from encore import sop as sops
from encore.deskrun import StepFailed, context_of, run_step
from encore.executor import Aborted, Executor
from encore.judge import Judge, PoolConfig, decide
from encore.policy import Thresholds
from encore.schema import Decision, PageEvent

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out/handover.jsonl"


class AgentHands:
    """Real mouse and keyboard input, with the agent's cursor drawn on the page."""

    def __init__(self, executor: Executor) -> None:
        self.ex = executor

    @property
    def page(self):
        return self.ex.page

    async def click(self, role: str, name: str) -> None:
        self.ex._check()
        await self.ex._point_and_click(self.page.get_by_role(role, name=name, exact=True).first)

    async def fill(self, label: str, value: str) -> None:
        self.ex._check()
        field = self.page.get_by_label(label, exact=True).first
        if not await field.evaluate("el => el === document.activeElement"):
            await self.ex._point_and_click(field)
        await self.page.keyboard.press("Control+A")
        for start in range(0, len(value), 8):  # short bursts so a stop takes effect at once
            self.ex._check()
            await self.page.keyboard.type(value[start:start + 8], delay=10)
        await self.page.keyboard.press("Tab")  # on to the next field, like a person filling a form

    async def select(self, label: str, value: str) -> None:
        self.ex._check()
        box = self.page.get_by_label(label, exact=True).first
        await box.scroll_into_view_if_needed()
        rect = await box.bounding_box()
        if rect:
            await self.ex.bridge.cursor_to(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
        await box.select_option(label=value)  # the option list is drawn by the system, not the page


class DeskCompanion:
    def __init__(self, bridge: Any, judge: Judge, case_id: str = "", cfg: PoolConfig | None = None,
                 thresholds: Thresholds | None = None, log_path: Path | None = LOG, observe_only: bool = False,
                 cfg_columns: PoolConfig | None = None) -> None:
        self.bridge, self.judge, self.case_id = bridge, judge, case_id
        self.cfg, self.th = cfg or PoolConfig(), thresholds or Thresholds()
        self.cfg_columns = cfg_columns or PoolConfig(a=1.0)  # header counts from past runs weigh in fully
        self.executor = Executor(bridge)
        self.corpus = sops.corpus("finance")
        self.log_path = log_path
        self.observe_only = observe_only  # judge and record every moment, never show a card (for traces)
        self.mode = "idle"  # idle | offer | ask | running | done
        self.actions: list[tuple[float, str]] = []  # (page time in ms, what the person did)
        self.clicks: list[str] = []  # names of the controls clicked on the current work item
        self.email_id: str | None = None
        self.dismissed: set[str | None] = set()  # work items the person waved off
        self.last_key: Any = None
        self.typed = 0  # counts typing by the person; a judgement that started before it is dropped
        self.context: dict[str, Any] = {}
        self.match: matcher.Match | None = None
        self.decisions: dict[str, Decision] = {}
        self.resolved: dict[str, str] = {}
        self.ask_field: sops.RowField | None = None
        self.ask_options: list[str] = []
        self.pending: dict[str, Any] = {}
        self.moments: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self.last_ui: dict[str, Any] | None = None
        self.agent_ms = 0.0
        self.run_id = time.strftime("%H%M%S")
        self.lock = asyncio.Lock()
        bridge.on_event(self.on_event)
        bridge.on_ui(self.on_ui)

    # ------------------------------------------------------------------ plumbing

    def log(self, kind: str, **data: Any) -> None:
        entry = {"t": round(time.time(), 3), "case": self.case_id, "kind": kind, **data}
        self.history.append(entry)
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    async def show(self, mode: str, **fields: Any) -> None:
        self.last_ui = {"mode": mode, "dock": True, **fields}
        await self.bridge.ui(self.last_ui)
        if mode not in ("dot", "hide", "progress"):
            self.mode = mode  # only once the card is really up, so a key pressed now reaches it

    def session(self) -> str:
        """One work item in one run of the companion: groups its moments and its handover in the traces."""
        return f"{self.case_id or 'desk'}:{self.email_id}:{self.run_id}"

    def recent(self) -> list[str]:
        """The person's actions of the last minute, oldest first."""
        if not self.actions:
            return []
        latest = self.actions[-1][0]
        return [line for t, line in self.actions if latest - t <= matcher.WINDOW_MS]

    # -------------------------------------------------------------------- events

    async def on_event(self, ev: PageEvent) -> None:
        if ev.actor == "agent":
            return
        name = (ev.target or ev.role or "").strip()[:70]
        if ev.type == "click":
            self.actions.append((ev.t_ms, f"Clicked {name}"))
            self.clicks.append(name)
        elif ev.type in ("input", "change"):
            line = f"Filled in {name}"
            if not self.actions or self.actions[-1][1] != line:
                self.actions.append((ev.t_ms, line))
        if ev.typing or ev.type in ("input", "typing"):
            self.typed += 1
            if self.mode in ("offer", "ask"):
                # They saw the plan and carry on by hand: get out of the way and do not offer it
                # again on this work item.
                self.log("withdrawn", reason="person_typing")
                self.dismissed.add(self.email_id)
                self.mode = "idle"
                await self.bridge.ui({"mode": "dot"})
            return
        if self.mode in ("running", "done") or ev.type not in ("click", "change", "load"):
            return
        await self.evaluate(started=time.perf_counter())

    async def evaluate(self, started: float) -> None:
        context = await context_of(self.bridge)
        email = (context.get("mail") or {}).get("email") or {}
        attachment = (context.get("mail") or {}).get("attachment") or {}
        if email.get("id") != self.email_id:  # a new work item: forget what belonged to the last one
            self.email_id, self.clicks, self.resolved = email.get("id"), self.clicks[-1:], {}
        if not email or (self.email_id in self.dismissed and not self.observe_only):
            if self.mode in ("offer", "ask"):
                self.mode = "idle"
                await self.bridge.ui({"mode": "dot"})
            return
        key = (self.email_id, attachment.get("filename"), len(self.clicks))
        if key == self.last_key:
            return
        self.last_key, typed = key, self.typed
        async with self.lock:
            state = matcher.build_state(context, self.recent())
            if self.observe_only:  # recording a trace: keep what was on screen, judge it later
                self.moments.append({"state": state, "context": context, "clicks": list(self.clicks)})
                return
            with tracing.moment("desk.moment", session=self.session(), input=state, tags=[self.judge.name, "desk", "live"],
                                metadata={"case": self.case_id, "clicks": len(self.clicks)}) as trace:
                try:
                    decisions = await decide(self.judge, state, matcher.match_questions(self.corpus), self.cfg)
                    match = matcher.match_verdict(decisions, self.th)
                    sop = sops.by_id(match.sop_id) if match.sop_id else None
                    if sop and sop.row_fields and attachment and match.outcome == "offer":
                        decisions |= await decide(self.judge, state, matcher.column_questions(sop, attachment), self.cfg_columns)
                        match = matcher.column_verdict(match, sop, decisions, self.th, self.resolved)
                except Exception as error:  # a failed judge call must never surprise the person
                    self.log("judge_error", error=repr(error))
                    trace.done(level="ERROR", status_message=repr(error)[:300])
                    await self.bridge.ui({"mode": "dot"})
                    return
                if key != self.last_key or typed != self.typed:
                    trace.done(output={"dropped": "the person moved on or started typing"})
                    return  # the person moved on, or started typing, while we were asking
                self.context, self.decisions, self.match = context, decisions, match
                match = self.settle(match)
                trace.done(output={"outcome": match.outcome, "reason": match.reason, "process": match.sop_id,
                                   "columns": match.mapping, "actions_left": self.pending.get("left", 0),
                                   "probabilities": {k: d.probabilities for k, d in decisions.items()}},
                           scores={"p_process": round(match.p, 4), "p_working": round(match.p_working, 4),
                                   "offered": match.outcome == "offer", "outcome": match.outcome, "reason": match.reason,
                                   "actions_left": self.pending.get("left", 0)})
            latency_ms = (time.perf_counter() - started) * 1000
            self.moments.append({"state": state, "outcome": match.outcome, "reason": match.reason, "sop": match.sop_id,
                                 "p": match.p, "p_working": match.p_working, "left": self.pending.get("left", 0),
                                 "latency_ms": round(latency_ms)})
            self.log("moment", outcome=match.outcome, reason=match.reason, sop=match.sop_id, p=round(match.p, 3),
                     p_working=round(match.p_working, 3), left=self.pending.get("left", 0), latency_ms=round(latency_ms))
            print(trace_line(decisions, match, self.pending.get("left", 0), latency_ms), flush=True)
            if not self.observe_only:
                await self.present(match)

    def settle(self, match: matcher.Match) -> matcher.Match:
        match, self.pending = matcher.settle(match, self.context, self.clicks)
        return match

    # --------------------------------------------------------------------- cards

    def step_lines(self, current: str | None = None, stopped: bool = False,
                   partial: tuple[str, int] | None = None) -> list[dict[str, str]]:
        out, first = [], True
        for step in self.pending["steps"]:
            state = step.state
            if state == "todo" and (step.id == current or (current is None and first)):
                state, first = "next", False
            label = step.say + (" · leaves the desk" if step.outward and step.state == "todo" else "")
            if partial and step.id == partial[0] and step.state == "todo" and partial[1]:
                label = f"{step.say}: {partial[1]} of {len(step.values)} done when it stopped"
            out.append({"label": label, "state": state})
        return out

    def facts(self) -> list[dict[str, str]]:
        """What the plan rests on, as checkable facts. Probabilities stay in the log."""
        sop, rows, values = self.pending["sop"], self.pending["rows"], self.pending["values"]
        attachment = (self.context.get("mail") or {}).get("attachment") or {}
        out = []
        if self.match and self.match.mapping:
            read = ", ".join(f"{column} → {next(f.label for f in sop.row_fields if f.id == fid)}"
                             for fid, column in self.match.mapping.items())
            out.append({"label": f"Read from {attachment.get('filename')}", "text": f"{len(rows)} rows. {read}"})
            stated = sops.total_in(attachment.get("total_line"))
            if stated is not None:
                same = abs(stated - sops.money(values["total"])) < 0.005
                out.append({"label": "Check", "text": f"The rows add up to {values['total']}. The attachment's own total line says "
                            f"{stated:,.2f}" + (", the same." if same else ". These differ, please look.")})
        share = round(100 * sop.runs / max(sum(s.runs for s in self.corpus), 1))
        out.append({"label": "Past runs", "text": f"Carried out {sop.runs} times on this desk, {share}% of all recorded work items."})
        return out

    async def present(self, match: matcher.Match) -> None:
        if match.outcome == "offer":
            sop, left = self.pending["sop"], self.pending["left"]
            todo = [s for s in self.pending["steps"] if s.state == "todo"]
            facts = self.facts()
            if any(s.id == "reply" for s in todo) and sop.reply:
                facts.append({"label": f"Reply it will send to {self.pending['values'].get('carrier')}",
                              "text": self.pending["values"]["reply_text"]})
            await self.show("offer", title=sop.title, meta=f"{len(todo)} steps left, {left} clicks and fields",
                            steps=self.step_lines(), evidence=facts, accept_label="Hand over",
                            note="One approval for the whole plan. Esc stops the agent where it is.")
        elif match.outcome == "ask":
            sop = self.pending.get("sop") or sops.by_id(match.sop_id)
            self.ask_field = next(f for f in sop.row_fields if f.id == match.unsure[0])
            d = self.decisions[f"{matcher.COL}{sop.id}:{self.ask_field.id}"]
            self.ask_options = [k for k, _ in sorted(d.probabilities.items(), key=lambda kv: -kv[1])[:3]]
            await self.show("ask", title=sop.title, meta=f"Which column is the {self.ask_field.label}?",
                            note="This statement uses a header that past runs have not seen.",
                            options=[{"key": str(i + 1), "label": name, "detail": ""} for i, name in enumerate(self.ask_options)])
        else:
            self.mode = "idle"
            await self.bridge.ui({"mode": "dot"})

    # ------------------------------------------------------------------ UI input

    async def on_ui(self, msg: dict[str, Any]) -> None:
        action, value = msg.get("action"), str(msg.get("value"))
        if action == "dismiss":
            await self.dismiss()
        elif action == "accept" and self.mode == "offer":
            await self.run()
        elif action == "choose" and self.mode == "ask" and self.ask_field and value.isdigit() \
                and 1 <= int(value) <= len(self.ask_options):
            self.resolved[self.ask_field.id] = self.ask_options[int(value) - 1]
            self.log("answered", field=self.ask_field.id, column=self.resolved[self.ask_field.id])
            sop = sops.by_id(self.match.sop_id)
            match = self.settle(matcher.column_verdict(self.match, sop, self.decisions, self.th, self.resolved))
            self.match = match
            await self.present(match)

    async def dismiss(self) -> None:
        """Esc: stop anything in flight and stay silent for this work item."""
        was = self.mode
        self.executor.abort = True
        self.dismissed.add(self.email_id)
        self.log("dismissed", during=was)
        if was != "running":  # a run reports where it stopped by itself
            self.mode = "idle"
            await self.bridge.ui({"mode": "hide"})

    async def run(self) -> None:
        """One approval, every remaining step. The card ticks the steps off as the page confirms them."""
        sop, values, steps = self.pending["sop"], self.pending["values"], self.pending["steps"]
        handed, n_rows = self.pending["left"], len(self.pending["rows"])  # kept: the plan may be replaced meanwhile
        self.mode, self.executor.abort = "running", False
        self.log("handed_over", sop=sop.id, steps=[s.id for s in steps if s.state == "todo"], actions=handed)
        hands, started, confirmed = AgentHands(self.executor), time.perf_counter(), []
        await self.bridge.set_acting(True)
        problem, progress_at = None, None
        trace = tracing.moment("desk.handover", session=self.session(), tags=[self.judge.name, "desk", "live"],
                               input={"process": sop.id, "steps": [s.say for s in steps if s.state == "todo"],
                                      "actions": handed, "rows": n_rows})
        trace.__enter__()
        try:
            for step in steps:
                if step.state != "todo":
                    continue
                await self.bridge.ui({"mode": "progress", "dock": True, "title": sop.title, "meta": step.say,
                                      "steps": self.step_lines(current=step.id), "evidence": confirmed[-2:],
                                      "note": "Esc stops the agent where it is."})
                rows_done = 0
                progress_at = (step.id, 0)  # where a stop leaves this step

                async def row_entered(step=step) -> None:  # keep the card in step with the page, row by row
                    nonlocal rows_done, progress_at
                    rows_done += 1
                    progress_at = (step.id, rows_done)
                    if len(step.values) > 1:
                        await self.bridge.ui({"mode": "progress", "dock": True, "title": sop.title,
                                              "meta": f"{step.say}: {rows_done} done",
                                              "steps": self.step_lines(current=step.id), "evidence": confirmed[-2:],
                                              "note": "Esc stops the agent where it is."})

                with trace.step(step.id, input={"plan_line": step.say, "actions": len(step.actions)}) as span:
                    await run_step(hands, self.bridge, next(s for s in sop.steps if s.id == step.id), values, step.values,
                                   pause=row_entered)
                    step.state = "done"
                    status = (await context_of(self.bridge)).get("status") or ""
                    span.done(output={"page_status": status})
                if status:
                    confirmed.append({"label": step.say, "text": f"The page says: {status}"})
        except Aborted:
            problem = "Stopped when you pressed Esc"
        except StepFailed as error:
            problem = f"Stopped: {error}"
        except Exception as error:  # a control that is not there, a page that changed
            problem = f"Stopped: could not carry out the step ({type(error).__name__})"
        finally:
            await self.bridge.set_acting(False)
        self.agent_ms = (time.perf_counter() - started) * 1000
        left = [s.say for s in steps if s.state == "todo"]
        trace.done(output={"problem": problem, "left": left, "confirmed": [c["text"] for c in confirmed]},
                   scores={"completed": problem is None, "actions": handed, "steps_left": len(left),
                           "agent_seconds": round(self.agent_ms / 1000, 1)},
                   level="WARNING" if problem else None, status_message=problem)
        trace.__exit__(None, None, None)
        self.log("run_ended", sop=sop.id, problem=problem, left=left, agent_ms=round(self.agent_ms),
                 confirmed=[c["text"] for c in confirmed])
        if problem:
            await self.show("done", title=sop.title, meta=problem, stopped=True,
                            steps=self.step_lines(stopped=True, partial=progress_at),
                            note=f"{len(left)} step{'s are' if len(left) != 1 else ' is'} left for you. Nothing was undone.")
        else:
            await self.show("done", title=sop.title, meta=f"All steps done in {self.agent_ms / 1000:.0f} s, each confirmed by the page",
                            steps=self.step_lines(), evidence=confirmed[-3:])


def trace_line(decisions: dict[str, Decision], match: matcher.Match, left: int, latency_ms: float) -> str:
    """One terminal line per judged moment: how sure, of what, and what was decided."""
    process = decisions[matcher.PROCESS]
    ranked = sorted(process.probabilities.items(), key=lambda kv: -kv[1])[:2]
    parts = [f"working {match.p_working:.2f}", " vs ".join(f"{k} {p:.2f}" for k, p in ranked)]
    columns = [f"{k.rsplit(':', 1)[1]}={d.top} {d.p_top:.2f}" for k, d in decisions.items() if k.startswith(matcher.COL)]
    if columns:
        parts.append("columns " + ", ".join(columns))
    return f"[desk] {' | '.join(parts)}  ->  {match.outcome.upper()} ({match.reason}, {left} actions left, {latency_ms:.0f} ms)"


async def run_desk(args: Any) -> None:
    from encore.browser import Bridge
    from encore.judge import make_judge
    from encore.matcheval import load_desk_fitted

    judge = make_judge(args.judge)
    cfg, cols, th = load_desk_fitted(judge.name)
    bridge = Bridge(ROOT, headless=args.headless)
    await bridge.start()
    companion = DeskCompanion(bridge, judge, args.case, cfg, th, cfg_columns=cols)
    page = await bridge.open(f"/desk/index.html?case={args.case}")
    print(f"Attached to {page.url} with judge '{judge.name}'. Close the browser window to stop.")
    try:
        await page.wait_for_event("close", timeout=0)
    finally:
        await bridge.stop()
        tracing.flush()
