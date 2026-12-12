"""The Encore companion on the team's Cedarbridge ERP workspace (data/sop-matcher).

    uv run encore cedarbridge [--judge openai|stub] [--headless]

Cedarbridge serves a teammate's ten synthetic emails in a shared inbox next to Commission
Reconciliation, Accounts Payable and Refund Requests. This module puts the same companion as on
our own desk on top of it, without changing Cedarbridge:

  server    Cedarbridge's own request handler and seeding (local_demo.py), started in process
  reader    encore/web/adapters/cedarbridge.js reports what is on screen; `work_context` turns it
            into our page context (docs/contracts.md, section 9), reading the PDF the page links to
  matching  our matcher and the model over our corpus plus the teammate's two extra processes;
            the column mapping is checked against what the values look like, never invented
  handover  Tab carries out the plan through Cedarbridge's own UI with real mouse and keyboard:
            Open reconciliation, Policy Lines, type the rows, Save statement, then reload and read
            the saved revision and rows back. Esc stops it where it is.
"""

from __future__ import annotations

import asyncio
import functools
import json
import os
import re
import sys
import time
import types
import urllib.request
from pathlib import Path
from typing import Any

from encore import matcher, scenarios, tracing
from encore import sop as sops
from encore.browser import Bridge, _QuietServer
from encore.executor import Aborted, Executor
from encore.handover import AgentHands
from encore.judge import Judge, PoolConfig, decide
from encore.policy import MAX_QUESTIONS, Thresholds
from encore.schema import Decision, PageEvent

ROOT = Path(__file__).resolve().parents[1]
# ENCORE_CEDARBRIDGE_DIR picks another copy of the workspace, e.g. final/sop-matcher (the newest UI).
SOP_MATCHER = Path(os.environ.get("ENCORE_CEDARBRIDGE_DIR") or ROOT.parent / "data/sop-matcher").resolve()
SCENARIO_DATA = SOP_MATCHER.parent / "synthetic_data"  # the emails that copy of the workspace seeds its inbox from
LOG = ROOT / "out/cedarbridge.jsonl"
RECON = "commission_reconciliation"
DESK = "Cedarbridge ERP of an insurance agency: shared inbox, commission reconciliation, accounts payable, refund requests"

# The Policy Lines table of a Cedarbridge statement, in its own column order and labels.
TABLE = ("Policy number", "Insured person", "Premium (USD)", "Rate (%)", "Commission (USD)")
POLICY_ID = r"[A-Z]{2,}-[A-Z0-9-]*\d"  # the policy number pattern Cedarbridge itself accepts
MONEY = re.compile(r"-?\$?\d[\d,]*\.\d{2}")


# ------------------------------------------------------------------ the server


def _pdf_stand_in() -> None:
    """Cedarbridge reads PDFs with pypdf, which our environment does not ship. Our own stdlib reader
    (scenarios.read_pdf) stands in, so the inbox and its seeded statements come from the same text."""
    try:
        import pypdf  # noqa: F401
        return
    except ImportError:
        pass

    class _Page:
        def __init__(self, text: str) -> None:
            self._text = text

        def extract_text(self) -> str:
            return self._text

    class PdfReader:
        def __init__(self, path: Any) -> None:
            self.pages = [_Page("\n".join(scenarios.read_pdf(Path(path))["lines"]))]

    module = types.ModuleType("pypdf")
    module.PdfReader = PdfReader
    sys.modules["pypdf"] = module


@functools.lru_cache
def cedarbridge() -> types.SimpleNamespace:
    """Cedarbridge's own modules, imported from data/sop-matcher."""
    _pdf_stand_in()
    for path in (SOP_MATCHER / "agent", SOP_MATCHER):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import local_demo  # noqa: E402  (Cedarbridge's launcher: handler, routes, seeding helpers)
    from data_loader import load_all_scenarios
    from matcher import load_corpus
    from workspace_data import Workspace

    return types.SimpleNamespace(handler=local_demo.WorkspaceHandler, Workspace=Workspace,
                                 load=load_all_scenarios, corpus=load_corpus)


def new_workspace() -> Any:
    """Freshly seeded practice data, as when Cedarbridge's launcher starts."""
    cb = cedarbridge()
    return cb.Workspace(cb.load(include_envelope=True), cb.corpus())


class CedarbridgeBridge(Bridge):
    """Our bridge (browser, capture, overlay) with Cedarbridge's server instead of a static folder."""

    def __init__(self, headless: bool = False, record_dir: Path | None = None) -> None:
        super().__init__(ROOT, headless=headless, adapter="cedarbridge", record_dir=record_dir)
        self.workspace: Any = None

    def _start_server(self) -> None:
        import threading

        self.workspace = new_workspace()
        handler = functools.partial(cedarbridge().handler, workspace=self.workspace)
        self._server = _QuietServer(("127.0.0.1", 0), handler)
        self._server_thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05},
                                               name="cedarbridge-server", daemon=True)
        self._server_thread.start()


# ------------------------------------------------------------------ the reader


def body_table(body: str) -> dict[str, Any] | None:
    """A table pasted into an email body with | between cells: header, rows and the total line."""
    lines = [line.strip() for line in (body or "").splitlines()]
    cells = [[c.strip() for c in line.split("|")] if line.count("|") >= 2 else None for line in lines]
    start = next((i for i, c in enumerate(cells) if c), None)
    if start is None:
        return None
    end = start
    while end < len(cells) and cells[end] and len(cells[end]) == len(cells[start]):
        end += 1
    if end - start < 2:
        return None
    total = next((line for line in lines[end:] if re.search(r"\btotal\b", line, re.I)), "")
    return {"filename": None, "kind": "email body", "title_lines": [], "columns": cells[start],
            "rows": cells[start + 1:end], "total_line": total, "lines": lines}


_pdf_cache: dict[str, dict[str, Any]] = {}


def fetch_pdf(url: str) -> dict[str, Any]:
    """The PDF the page links to, read into lines and a table. Cached per address."""
    if url not in _pdf_cache:
        with urllib.request.urlopen(url, timeout=10) as response:  # the local Cedarbridge server
            _pdf_cache[url] = scenarios.read_pdf(response.read())
    return _pdf_cache[url]


def work_context(raw: dict[str, Any], origin: str, memory: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Our page context (contracts, section 9) from what the Cedarbridge page reports.

    `memory` keeps, per email, what the clerk saw of it, so on the statement page the work item is
    still the email and the attachment they opened before.
    """
    raw = raw or {}
    seen = raw.get("cedarbridge_mail") or {}
    statement = raw.get("statement")
    email_id = None
    if seen.get("email"):
        e = seen["email"]
        email_id = e["id"]
        item = memory.setdefault(email_id, {})
        item["email"] = {"id": e["id"], "from": e["from"], "from_email": e["from"], "subject": e["subject"],
                         "body": e["body"], "received": e.get("received"), "attachments": e["attachments"],
                         "record": e.get("record")}
        if e["attachments"] and seen.get("attachment"):
            att = seen["attachment"]
            read = fetch_pdf(origin + att["href"])
            item["attachment"] = {"filename": att["filename"], "kind": "pdf",
                                  **{k: read[k] for k in ("title_lines", "columns", "rows", "total_line", "lines")}}
        elif not e["attachments"] and body_table(e["body"]):
            item["attachment"] = body_table(e["body"])  # figures pasted into the body are on screen at once
    elif statement and (statement.get("source") or {}).get("id"):
        email_id = statement["source"]["id"]
        item = memory.setdefault(email_id, {})
        item.setdefault("email", {"id": email_id, "from": statement["source"].get("From", ""),
                                  "subject": statement["source"].get("Subject", ""), "body": "", "attachments": [],
                                  "record": {"label": "Open reconciliation", "id": statement["id"], "href": None}})
    item = memory.get(email_id) or {}
    return {"tool": raw.get("tool") or "home", "route": raw.get("route"),
            "mail": {"view": "message", "email": item.get("email"), "attachment": item.get("attachment")} if item else {},
            "statement": statement, "status": raw.get("status") or ""}


def build_state(context: dict[str, Any], recent: list[str]) -> dict[str, Any]:
    """What the judge sees: our desk's state, described as Cedarbridge, plus the open record if any."""
    state = matcher.build_state(context, recent)
    state["desk"] = DESK
    if state.get("open_email"):
        state["open_email"].pop("record", None)
    st = context.get("statement")
    if st:
        state["open_record"] = {"statement": st["id"], "status": st["status"], "tab": st["tab"],
                                "policy_lines": len(st["rows"])}
    return state


# ---------------------------------------------------------- values and columns


def kind_of(value: str) -> set[str]:
    """What a cell can hold, from how it is written."""
    v = str(value).strip()
    out = set()
    if re.fullmatch(POLICY_ID, v):
        out.add("id")
    if MONEY.fullmatch(v) and "%" not in v:
        out.add("money")
    if re.fullmatch(r"\d+(?:\.\d+)?\s*%", v) or (re.fullmatch(r"\d{1,2}(?:\.\d)?", v)):
        out.add("percent")
    if re.fullmatch(r"[A-Za-z][A-Za-z .,'’-]*", v) and " " in v:
        out.add("name")
    return out


def column_fits(attachment: dict[str, Any], column: str, kind: str) -> bool:
    """At least four in five filled cells of the column look like this kind of value."""
    columns, rows = attachment.get("columns") or [], attachment.get("rows") or []
    if column not in columns:
        return False
    i = columns.index(column)
    cells = [r[i] for r in rows if i < len(r) and str(r[i]).strip()]
    return bool(cells) and sum(kind in kind_of(c) for c in cells) >= 0.8 * len(cells)


@functools.lru_cache
def plan_sop() -> sops.Sop:
    """Our commission process with the five values a Cedarbridge statement row holds.

    Past runs' header counts come from our corpus where the value is the same one."""
    base = sops.by_id(RECON)
    seen = {f.id: f.seen_as for f in base.row_fields}
    fields = [
        sops.RowField(id="policy_no", label="policy number", kind="id", seen_as=seen.get("policy_no", {})),
        sops.RowField(id="policyholder", label="policyholder (the insured person)", kind="name"),
        sops.RowField(id="premium", label="premium", kind="money", seen_as=seen.get("premium", {})),
        sops.RowField(id="rate", label="commission rate in percent", kind="percent"),
        sops.RowField(id="commission", label="commission amount", kind="money", seen_as=seen.get("commission", {})),
    ]
    return base.model_copy(update={"row_fields": fields})


OPTIONAL = {"premium", "rate"}  # Cedarbridge keeps a row without them and marks the statement Needs review


def map_columns(decisions: dict[str, Decision], attachment: dict[str, Any], th: Thresholds,
                resolved: dict[str, str] | None = None) -> tuple[dict[str, str], list[str], list[str], dict[str, dict[str, float]]]:
    """Which column holds which value: the judge's probabilities, then two rules in code.

    A column whose values do not look like the value (an amount, a percentage, a policy number, a
    name) is ruled out, and a column is used for one value only, the surest first. A value with no
    column left is absent. Returns (mapping, unsure, absent, the remaining choices per value).
    """
    sop, resolved = plan_sop(), dict(resolved or {})
    choices: dict[str, dict[str, float]] = {}
    for field in sop.row_fields:
        d = decisions.get(f"{matcher.COL}{sop.id}:{field.id}")
        probs = d.probabilities if d is not None else {}
        choices[field.id] = {c: p for c, p in probs.items() if column_fits(attachment, c, field.kind)}
    mapping: dict[str, str] = {}
    for fid, column in resolved.items():
        if fid in choices:
            mapping[fid] = column
    open_fields = [f.id for f in sop.row_fields if f.id not in mapping]
    # Surest first: the field whose best fitting column has the highest probability from the judge.
    open_fields.sort(key=lambda fid: -max(choices[fid].values(), default=0.0))
    unsure, absent = [], []
    for n, fid in enumerate(open_fields):
        left = {c: p for c, p in choices[fid].items() if c not in mapping.values()}
        if fid in OPTIONAL:  # an optional value never takes the last column a required one could use
            for other in open_fields[n + 1:]:
                if other not in OPTIONAL:
                    theirs = [c for c in choices[other] if c not in mapping.values()]
                    if len(theirs) == 1:
                        left.pop(theirs[0], None)
        choices[fid] = left
        if not left:
            absent.append(fid)
            continue
        total = sum(left.values()) or 1.0
        best = max(left, key=left.get)
        if left[best] / total >= th.include:
            mapping[fid] = best
        else:
            unsure.append(fid)
    return mapping, unsure, absent, choices


def cedarbridge_rows(attachment: dict[str, Any], mapping: dict[str, str]) -> list[list[str]]:
    """The rows in Cedarbridge's table order and number format. Values are copied, never made up."""
    columns = attachment.get("columns") or []
    out = []
    for cells in attachment.get("rows") or []:
        def cell(fid: str) -> str:
            column = mapping.get(fid)
            if column not in columns or columns.index(column) >= len(cells):
                return ""
            value = str(cells[columns.index(column)]).strip()
            if fid in ("premium", "commission"):
                number = sops.money(value)
                return f"{number:.2f}" if number is not None else ""
            if fid == "rate":
                return value.replace("%", "").strip()
            return value

        row = [cell(f) for f in ("policy_no", "policyholder", "premium", "rate", "commission")]
        if row[0] and row[4]:
            out.append(row)
    return out


def single_policy_notice(context: dict[str, Any]) -> dict[str, str] | None:
    """A document about exactly one policy with one amount and no list of policies.

    The teammate's commission process names this near miss (a single policy renewal or notice) and
    asks to flag it as ambiguous rather than match it or ignore it, so it becomes one question.
    """
    mail = context.get("mail") or {}
    email, attachment = mail.get("email") or {}, mail.get("attachment")
    if not attachment or attachment.get("rows"):
        return None
    text = "\n".join([email.get("body") or "", *(attachment.get("lines") or [])])
    policies = sorted(set(re.findall(rf"\b{POLICY_ID}\b", text)))
    amounts = MONEY.findall(text)
    if len(policies) == 1 and amounts and re.search(r"\bpolic(y|ies)\b", text, re.I):
        return {"policy": policies[0], "amount": amounts[0]}
    return None


# ------------------------------------------------------------------- the plan


def plan_steps(context: dict[str, Any], rows: list[list[str]], record_id: str, source: str) -> list[sops.PlanStep]:
    """The remaining work through Cedarbridge's own controls, as plan steps with every action listed."""
    st = context.get("statement")
    on_record = bool(st and st.get("id") == record_id)
    on_lines = on_record and st.get("tab") == "Policy Lines"
    have = len(st["rows"]) if on_record else None
    n = len(rows)

    def step(id_: str, say: str, actions: list[list[str]], done: bool = False, values=None, outward=False):
        return sops.PlanStep(id=id_, say=say, state="done" if done else "todo", actions=[] if done else actions,
                             values=values or [], outward=outward)

    fills = [["fill", f"{c}, row {i + 1}", v] for i, r in enumerate(rows) for c, v in zip(TABLE, r)]
    resize = [] if have is None else [["click", "button", "Add policy row"]] * max(n - have, 0)
    return [
        step("open", f"Open reconciliation for {record_id}", [["click", "link", "Open reconciliation"]], on_record),
        step("tab", "Go to Policy Lines", [["click", "button", "Policy Lines"]], on_lines),
        step("rows", f"Policy Lines: type {n} rows from {source}", resize + fills,
             values=[dict(zip(("policy_no", "policyholder", "premium", "rate", "commission"), r)) for r in rows]),
        step("save", "Save statement", [["click", "button", "Save statement"]], outward=True),
        step("verify", "Reload and read back the saved revision and rows", [["reload", "", ""]]),
    ]


async def judge_moment(judge: Judge, cfg: PoolConfig, cols: PoolConfig, th: Thresholds, context: dict[str, Any],
                       recent: list[str], resolved: dict[str, str] | None = None,
                       cache: dict[str, dict[str, Decision]] | None = None, chosen: str | None = None) -> dict[str, Any]:
    """One judged moment: offer (with a plan), ask (with a question) or quiet, and why."""
    cache = cache if cache is not None else {}
    state = build_state(context, recent)
    mail = context.get("mail") or {}
    email, attachment = mail.get("email"), mail.get("attachment")
    out: dict[str, Any] = {"state": state, "decisions": {}, "outcome": "quiet", "reason": "no_email_open", "match": None}
    if not email:
        return out
    key = json.dumps(state, sort_keys=True)
    if key not in cache:
        cache[key] = await decide(judge, state, matcher.match_questions(scenarios.options()), cfg)
    decisions = dict(cache[key])
    match = matcher.match_verdict(decisions, th)
    if chosen:  # the clerk answered which of two close processes this is
        match = match.model_copy(update={"outcome": "offer", "reason": "clerk_chose", "sop_id": chosen})
    out |= {"decisions": decisions, "match": match, "outcome": match.outcome, "reason": match.reason}

    ranked = sorted(decisions[matcher.PROCESS].probabilities.items(), key=lambda kv: -kv[1])
    if (match.outcome != "offer" and len(ranked) > 1 and ranked[1][1] >= th.exclude
            and ranked[0][1] - ranked[1][1] < matcher.MARGIN and RECON in (ranked[0][0], ranked[1][0])):
        # Two processes fit about equally and one of them is ours here: ask which one, do not guess.
        titles = {s.id: s.title for s in scenarios.options()}
        pair = [ranked[0][0], ranked[1][0]]
        out.update(outcome="ask", reason="two_processes", processes=pair,
                   question="This email fits two processes about equally. Which one should come first?",
                   options=[titles[i] for i in pair])
        return out

    def ask_notice() -> bool:
        notice = single_policy_notice(context)
        if notice:
            out.update(outcome="ask", reason="single_policy_notice", notice=notice,
                       question=(f"This is about one policy ({notice['policy']}, {notice['amount']}), not a list of "
                                 "policies. Is it a commission statement to reconcile?"),
                       options=["No, it is a notice to review. Nothing to reconcile",
                                "Yes, it belongs to a commission statement"])
        return bool(notice)

    if match.outcome != "offer":
        ask_notice()
        return out
    if match.sop_id != RECON:  # recognised, but Cedarbridge has no steps of ours for it
        if not ask_notice():
            out.update(outcome="quiet", reason="no_plan_here")
        return out
    if not attachment:
        if not ask_notice():
            out.update(outcome="quiet", reason="attachment_not_open")
        return out
    if not attachment.get("rows"):
        if not ask_notice():
            out.update(outcome="quiet", reason="no_rows_found")
        return out
    record = email.get("record") or {}
    if not record.get("id") or record.get("label") != "Open reconciliation":
        out.update(outcome="quiet", reason="no_statement_to_fill")
        return out
    sop = plan_sop()
    ckey = key + "::columns"
    if ckey not in cache:
        cache[ckey] = await decide(judge, state, matcher.column_questions(sop, attachment), cols)
    decisions |= cache[ckey]
    mapping, unsure, absent, choices = map_columns(decisions, attachment, th, resolved)
    out |= {"decisions": decisions, "mapping": mapping, "unsure": unsure, "absent": absent}
    required_absent = [f for f in absent if f not in OPTIONAL]
    if required_absent or len(unsure) > MAX_QUESTIONS:
        out.update(outcome="quiet", reason="cannot_read_attachment")
        return out
    if unsure:
        field = next(f for f in sop.row_fields if f.id == unsure[0])
        ranked = sorted(choices[field.id].items(), key=lambda kv: -kv[1])[:3]
        out.update(outcome="ask", reason="close_call_column", field=field.id,
                   question=f"Which column is the {field.label}?", options=[c for c, _ in ranked])
        return out
    rows = cedarbridge_rows(attachment, mapping)
    if not rows:
        out.update(outcome="quiet", reason="no_rows_found")
        return out
    source = attachment.get("filename") or "the email body"
    steps = plan_steps(context, rows, record["id"], source)
    left = sum(len(s.actions) for s in steps)
    out |= {"rows": rows, "steps": steps, "left": left, "record": record["id"], "source": source}
    if left < matcher.MIN_ACTIONS:
        out.update(outcome="quiet", reason="too_little_left")
        return out
    out.update(outcome="offer", reason="matched")
    return out


# --------------------------------------------------------------- the companion


class CedarbridgeCompanion:
    """Watches the clerk on Cedarbridge, offers the plan, and carries it out after one Tab."""

    def __init__(self, bridge: Any, judge: Judge, cfg: PoolConfig | None = None, thresholds: Thresholds | None = None,
                 cfg_columns: PoolConfig | None = None, log_path: Path | None = LOG, fast: bool = False) -> None:
        self.bridge, self.judge = bridge, judge
        self.cfg, self.th = cfg or PoolConfig(), thresholds or Thresholds()
        self.cfg_columns = cfg_columns or PoolConfig(a=1.0)
        self.executor = Executor(bridge)
        self.log_path, self.fast = log_path, fast  # fast: no cursor travel and no typing delay (tests)
        self.mode = "idle"  # idle | offer | ask | running | done
        self.actions: list[tuple[float, str]] = []
        self.clicks: list[str] = []
        self.memory: dict[str, dict[str, Any]] = {}
        self.cache: dict[str, dict[str, Decision]] = {}
        self.email_id: str | None = None
        self.dismissed: set[str | None] = set()
        self.resolved: dict[str, str] = {}
        self.chosen: str | None = None
        self.result: dict[str, Any] = {}
        self.context: dict[str, Any] = {}
        self.history: list[dict[str, Any]] = []
        self.last_ui: dict[str, Any] | None = None
        self.last_progress = ""
        self.last_key: Any = None
        self.typed = 0
        self.run_id = time.strftime("%H%M%S")
        self.lock = asyncio.Lock()
        self.corpus = scenarios.options()
        bridge.on_event(self.on_event)
        bridge.on_ui(self.on_ui)

    # plumbing

    def log(self, kind: str, **data: Any) -> None:
        entry = {"t": round(time.time(), 3), "app": "cedarbridge", "email": self.email_id, "kind": kind, **data}
        self.history.append(entry)
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as f:
                f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    async def send(self, msg: dict[str, Any]) -> None:
        """Draw on the page; a page that is navigating gets the message once it has loaded."""
        for _ in range(3):
            try:
                await self.bridge.ui(msg)
                return
            except Exception:
                try:
                    await self.bridge.page.wait_for_load_state("load", timeout=3000)
                except Exception:
                    await asyncio.sleep(0.2)

    async def show(self, mode: str, **fields: Any) -> None:
        self.last_ui = {"mode": mode, "dock": True, **fields}
        await self.send(self.last_ui)
        self.mode = mode

    def recent(self) -> list[str]:
        if not self.actions:
            return []
        latest = self.actions[-1][0]
        return [line for t, line in self.actions if latest - t <= matcher.WINDOW_MS]

    async def read(self) -> dict[str, Any]:
        raw = ((await self.bridge.facts()) or {}).get("context") or {}
        origin = re.match(r"https?://[^/]+", self.bridge.page.url).group(0)
        return await asyncio.to_thread(work_context, raw, origin, self.memory)

    # events

    async def on_event(self, ev: PageEvent) -> None:
        if ev.actor == "agent":
            return  # the agent's own input never counts as the clerk's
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
                self.log("withdrawn", reason="clerk_typing")
                self.dismissed.add(self.email_id)
                self.mode = "idle"
                await self.send({"mode": "dot"})
            return
        if self.mode == "running" or ev.type not in ("click", "change", "load"):
            return
        await self.evaluate(time.perf_counter())

    async def evaluate(self, started: float) -> None:
        try:
            context = await self.read()
        except Exception:  # the page is navigating; its load event brings the next moment
            return
        email = (context.get("mail") or {}).get("email") or {}
        if email.get("id") != self.email_id:
            self.email_id, self.resolved, self.chosen, self.clicks = email.get("id"), {}, None, self.clicks[-1:]
            if self.mode == "done":
                self.mode = "idle"
        if self.mode == "done":
            return
        if not email or self.email_id in self.dismissed:
            if self.mode in ("offer", "ask"):
                self.mode = "idle"
                await self.send({"mode": "dot"})
            return
        st = context.get("statement") or {}
        attachment = (context.get("mail") or {}).get("attachment") or {}
        key = (self.email_id, context.get("route"), st.get("tab"), bool(attachment), len(self.clicks))
        if key == self.last_key:
            return
        self.last_key, typed = key, self.typed
        async with self.lock:
            recent = self.recent()
            with tracing.moment("cedarbridge.moment", session=f"cedarbridge:{self.email_id}:{self.run_id}",
                                input=build_state(context, recent), tags=[self.judge.name, "cedarbridge", "live"]) as trace:
                try:
                    result = await judge_moment(self.judge, self.cfg, self.cfg_columns, self.th, context, recent,
                                                self.resolved, self.cache, self.chosen)
                except Exception as error:  # a failed judge call must never surprise the clerk
                    self.log("judge_error", error=repr(error))
                    trace.done(level="ERROR", status_message=repr(error)[:300])
                    await self.send({"mode": "dot"})
                    return
                if key != self.last_key or typed != self.typed:
                    trace.done(output={"dropped": "the clerk moved on or started typing"})
                    return
                self.context, self.result = context, result
                trace.done(output={"outcome": result["outcome"], "reason": result["reason"]},
                           scores={"offered": result["outcome"] == "offer", "outcome": result["outcome"]})
            m = result.get("match")
            latency = round((time.perf_counter() - started) * 1000)
            self.log("moment", outcome=result["outcome"], reason=result["reason"], sop=m.sop_id if m else None,
                     p=round(m.p, 3) if m else 0, p_working=round(m.p_working, 3) if m else 0,
                     left=result.get("left", 0), latency_ms=latency)
            print(f"[cedarbridge] {self.email_id}: working {m.p_working if m else 0:.2f} | "
                  f"{m.sop_id if m else '-'} {m.p if m else 0:.2f} -> {result['outcome'].upper()} "
                  f"({result['reason']}, {result.get('left', 0)} actions left, {latency} ms)", flush=True)
            await self.present(result)

    # cards

    def step_lines(self, current: str | None = None, partial: tuple[str, int] | None = None) -> list[dict[str, str]]:
        out, first = [], True
        for step in self.result["steps"]:
            state = step.state
            if state == "todo" and (step.id == current or (current is None and first)):
                state, first = "next", False
            label = step.say + (" · saves to Cedarbridge" if step.outward and step.state == "todo" else "")
            if partial and step.id == partial[0] and step.state == "todo" and partial[1]:
                label = f"{step.say}: {partial[1]} of {len(step.values)} done when it stopped"
            out.append({"label": label, "state": state})
        return out

    def facts(self) -> list[dict[str, str]]:
        """What the plan rests on, as facts the clerk can check. Probabilities stay in the log."""
        r, sop = self.result, plan_sop()
        attachment = (self.context.get("mail") or {}).get("attachment") or {}
        labels = {f.id: f.label for f in sop.row_fields}
        read = ", ".join(f"{r['mapping'][f.id]} → {f.label}" for f in sop.row_fields if f.id in r["mapping"])
        out = [{"label": f"Read from {r['source']}", "text": f"{len(r['rows'])} rows. {read}"}]
        if r.get("absent"):
            missing = " and ".join(labels[f] for f in r["absent"])
            out.append({"label": "Not in the source", "text": f"No {missing} given: those cells stay blank and "
                        "Cedarbridge keeps the statement at Needs review."})
        total = sum(sops.money(row[4]) or 0 for row in r["rows"])
        stated = sops.total_in(attachment.get("total_line"))
        if stated is not None:
            same = abs(stated - total) < 0.005
            out.append({"label": "Check", "text": f"The rows add up to {total:,.2f}. The source's own total line says "
                        f"{stated:,.2f}" + (", the same." if same else ". These differ, please look.")})
        base = sops.by_id(RECON)
        out.append({"label": "Past runs", "text": f"Carried out {base.runs} times on our desk."})
        return out

    async def present(self, r: dict[str, Any]) -> None:
        sop = plan_sop()
        if r["outcome"] == "offer":
            todo = [s for s in r["steps"] if s.state == "todo"]
            await self.show("offer", title=sop.title, meta=f"{r['record']} · {len(todo)} steps left, {r['left']} clicks and fields",
                            steps=self.step_lines(), evidence=self.facts(), accept_label="Hand over",
                            note="One approval for the whole plan. Esc stops the agent where it is.")
        elif r["outcome"] == "ask":
            note, title = {
                "single_policy_notice": ("The commission process lists a single policy notice as a near miss: better to "
                                         "ask than to guess.", "Is this a commission statement?"),
                "two_processes": ("Both fit what is on screen. Encore offers a plan once you pick.", "Two processes fit"),
            }.get(r["reason"], ("This statement uses a header that past runs have not seen.", sop.title))
            await self.show("ask", title=title,
                            meta=r["question"], note=note,
                            options=[{"key": str(i + 1), "label": o, "detail": ""} for i, o in enumerate(r["options"])])
        else:
            if self.mode in ("offer", "ask"):
                self.mode = "idle"
            await self.send({"mode": "dot"})

    # clerk input on the card

    async def on_ui(self, msg: dict[str, Any]) -> None:
        action, value = msg.get("action"), str(msg.get("value"))
        if action == "dismiss":
            was = self.mode
            self.executor.abort = True
            self.dismissed.add(self.email_id)
            self.log("dismissed", during=was)
            if was != "running":
                self.mode = "idle"
                await self.send({"mode": "hide"})
        elif action == "accept" and self.mode == "offer":
            await self.run()
        elif action == "choose" and self.mode == "ask" and value.isdigit() and 1 <= int(value) <= len(self.result["options"]):
            choice = self.result["options"][int(value) - 1]
            self.log("answered", reason=self.result["reason"], choice=choice)
            if self.result["reason"] == "close_call_column":
                self.resolved[self.result["field"]] = choice
                self.last_key = None
                await self.evaluate(time.perf_counter())
            elif self.result["reason"] == "two_processes":
                picked = self.result["processes"][int(value) - 1]
                if picked == RECON:
                    self.chosen, self.last_key = picked, None
                    await self.evaluate(time.perf_counter())
                else:
                    self.dismissed.add(self.email_id)
                    await self.show("done", title=choice, meta="Encore has no steps for this process on Cedarbridge.",
                                    note="It is yours to do; the companion stays quiet on this email.")
            elif value == "1":
                self.dismissed.add(self.email_id)
                await self.show("done", title="Nothing to reconcile", meta="Left as a notice to review.",
                                note="The companion stays quiet on this email.")
            else:
                self.dismissed.add(self.email_id)
                await self.show("done", title="No statement to fill", stopped=True,
                                meta="Cedarbridge has no commission statement for this email.",
                                note="Open or create the statement in Commission Reconciliation; nothing was changed.")

    # the run

    async def type_into(self, hands: AgentHands, label: str, value: str) -> None:
        """Click into a field (unless it already has focus), replace its text, Tab on. Real keys only."""
        ex, page = self.executor, self.bridge.page
        ex._check()
        field = page.get_by_label(label, exact=True).first
        if not await field.evaluate("el => el === document.activeElement"):
            if self.fast:
                await field.click()
            else:
                await ex._point_and_click(field)
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Delete")
        for start in range(0, len(value), 8):  # short bursts so Esc takes effect at once
            ex._check()
            await page.keyboard.type(value[start:start + 8], delay=0 if self.fast else 12)
        await page.keyboard.press("Tab")

    async def click(self, hands: AgentHands, role: str, name: str) -> None:
        self.executor._check()
        if self.fast:
            await self.bridge.page.get_by_role(role, name=name, exact=True).first.click()
        else:
            await hands.click(role, name)

    async def open_policy_lines(self, hands: AgentHands) -> None:
        """Bring the Policy Lines tab to the front, and make sure it really is in front."""
        table = self.bridge.page.locator("#policy-lines")
        for _ in range(3):
            if await table.is_visible():
                return
            await self.click(hands, "button", "Policy Lines")
            try:
                await table.wait_for(state="visible", timeout=2000)
                return
            except Exception:
                continue  # the click landed while the layout moved: look again and retry
        raise RuntimeError("the Policy Lines tab did not open")

    async def progress(self, meta: str, current: str, confirmed: list[dict[str, str]],
                       partial: tuple[str, int] | None = None) -> None:
        self.last_progress = meta
        await self.send({"mode": "progress", "dock": True, "title": plan_sop().title, "meta": meta,
                         "steps": self.step_lines(current=current), "evidence": confirmed[-2:],
                         "note": "Esc stops the agent where it is."})

    async def run(self) -> None:
        """One approval, every remaining step through Cedarbridge's own controls, then a read-back."""
        r = self.result
        rows, steps, record = r["rows"], r["steps"], r["record"]
        page, hands = self.bridge.page, AgentHands(self.executor)
        self.mode, self.executor.abort = "running", False
        todo_ids = [s.id for s in steps if s.state == "todo"]
        self.log("handed_over", record=record, steps=todo_ids, actions=r["left"], rows=len(rows))
        started, confirmed, problem, partial, checked = time.perf_counter(), [], None, None, None
        await self.bridge.set_acting(True)
        try:
            for step in steps:
                if step.state != "todo":
                    continue
                partial = (step.id, 0)
                await self.progress(step.say, step.id, confirmed)
                if step.id == "open":
                    await self.click(hands, "link", "Open reconciliation")
                    await page.locator("#statement-record").wait_for(timeout=10000)
                    await self.bridge.set_acting(True)
                    await self.progress(step.say, step.id, confirmed)
                    await asyncio.sleep(0.4)  # the panel docks again on the new page and the layout settles
                elif step.id == "tab":
                    await self.open_policy_lines(hands)
                elif step.id == "rows":
                    await self.open_policy_lines(hands)  # still in front, or brought back
                    body = page.locator("#policy-lines tbody tr")
                    while await body.count() < len(rows):
                        await self.click(hands, "button", "Add policy row")
                    while await body.count() > len(rows):
                        await self.click(hands, "button", f"Remove policy row {await body.count()}")
                    for i, row in enumerate(rows):
                        for column, value in zip(TABLE, row):
                            await self.type_into(hands, f"{column}, row {i + 1}", value)
                        partial = (step.id, i + 1)
                        await self.progress(f"{step.say}: {i + 1} done", step.id, confirmed)
                elif step.id == "save":
                    before = int(await page.locator("#statement-record").get_attribute("data-revision"))
                    await self.click(hands, "button", "Save statement")
                    banner = page.locator('#statement-record [data-outcome="saved"], #statement-record [data-outcome="failed"]')
                    await banner.first.wait_for(timeout=10000)
                    if await banner.first.get_attribute("data-outcome") == "failed":
                        raise RuntimeError(await banner.first.inner_text())
                    confirmed.append({"label": step.say, "text": "The page says: " + await banner.first.inner_text()})
                elif step.id == "verify":
                    self.executor._check()
                    await page.reload(wait_until="load")
                    await page.locator("#statement-record").wait_for(timeout=10000)
                    await self.bridge.set_acting(True)
                    checked = await self.read_back(record, rows, before)
                    if not checked["ok"]:
                        raise RuntimeError(checked["text"])
                    confirmed.append({"label": "Read back after reload", "text": checked["text"]})
                step.state = "done"
        except Aborted:
            problem = "Stopped when you pressed Esc"
        except Exception as error:  # a control that is not there, a page that changed, a failed check
            problem = f"Stopped: {str(error)[:160] or type(error).__name__}"
        finally:
            try:
                await self.bridge.set_acting(False)
            except Exception:
                pass
        seconds = time.perf_counter() - started
        left = [s.say for s in steps if s.state == "todo"]
        done_n = len(todo_ids) - len(left)
        self.log("run_ended", record=record, problem=problem, left=left, agent_ms=round(seconds * 1000),
                 confirmed=[c["text"] for c in confirmed], checked=checked)
        if problem:
            saved = "save" not in [s.id for s in steps if s.state == "todo"]
            await self.show("done", title=plan_sop().title, stopped=True,
                            meta=f"Stopped, {done_n} of {len(todo_ids)} steps done. {problem}.",
                            steps=self.step_lines(partial=partial),
                            note=("The statement was saved before the stop. " if saved else
                                  "Nothing was saved: the typed rows stay in the table until you save or reload. ")
                            + f"{len(left)} step{'s are' if len(left) != 1 else ' is'} left for you.")
        else:
            await self.show("done", title=plan_sop().title,
                            meta=f"All {len(todo_ids)} steps done in {seconds:.0f} s, checked after a reload",
                            steps=self.step_lines(), evidence=confirmed[-3:])

    async def read_back(self, record: str, rows: list[list[str]], before: int) -> dict[str, Any]:
        """After the reload: is the saved statement the one we meant, one revision on, with exactly our rows?"""
        raw = ((await self.bridge.facts()) or {}).get("context") or {}
        st = raw.get("statement") or {}
        problems = []
        if st.get("id") != record:
            problems.append(f"the open statement is {st.get('id')}, not {record}")
        if st.get("revision") != before + 1:
            problems.append(f"the revision is {st.get('revision')}, expected {before + 1}")
        if st.get("rows") != rows:
            differ = sum(a != b for x, y in zip(st.get("rows") or [], rows) for a, b in zip(x, y))
            problems.append(f"{differ} cells or {abs(len(st.get('rows') or []) - len(rows))} rows differ from the source")
        missing = sum(not r[2] or not r[3] for r in rows)
        expected_status = "Needs review" if missing else "Saved"
        if st.get("status") != expected_status:
            problems.append(f"status is {st.get('status')}, expected {expected_status}")
        if problems:
            return {"ok": False, "text": "Read-back failed: " + "; ".join(problems)}
        total = sum(sops.money(r[4]) or 0 for r in rows)
        text = (f"{record} revision {st['revision']}: {len(rows)} policy lines match the source cell for cell, "
                f"commission {total:,.2f}, status {st['status']}"
                + (f" ({missing} rows without premium or rate)" if missing else ""))
        return {"ok": True, "text": text, "revision": st["revision"], "status": st["status"]}


async def run_cedarbridge(args: Any) -> None:
    from encore.judge import make_judge
    from encore.matcheval import load_desk_fitted

    judge = make_judge(args.judge)
    cfg, cols, th = load_desk_fitted(judge.name)
    bridge = CedarbridgeBridge(headless=args.headless)
    await bridge.start()
    CedarbridgeCompanion(bridge, judge, cfg, th, cfg_columns=cols)
    page = await bridge.open("/mail")
    print(f"Cedarbridge ERP at {bridge.base_url} with judge '{judge.name}'. Close the browser window to stop.")
    try:
        await page.wait_for_event("close", timeout=0)
    finally:
        await bridge.stop()
        tracing.flush()
