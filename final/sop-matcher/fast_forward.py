"""Adapt Cedarbridge's browser UI to Fast Forward's native panel."""
import asyncio
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import subprocess
from time import monotonic
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from playwright.async_api import Error as BrowserError

from commission import read_statement, rows_csv


FAST_FORWARD = Path(__file__).resolve().parents[2] / "fast forward"
OFFER_DELAY = 0.75
MAIL_CONTEXT = """() => {
    const message = document.querySelector('article.message');
    if (!message) return null;
    const attachment = message.querySelector('details.attachment');
    return {
        url: location.href,
        visible: document.visibilityState === 'visible',
        subject: message.querySelector('h2').textContent,
        sender: message.querySelector('.facts dd').textContent,
        source: attachment ? 'PDF attachment' : 'Email body',
        sourceVisible: !attachment || attachment.open,
        actions: Array.from(message.querySelectorAll('.message-actions a.primary'),
            link => ({ target: link.href, action: link.textContent })),
    };
}"""
TARGET_POINT = """element => {
    if (document.visibilityState !== 'visible') return null;
    const box = element.getBoundingClientRect();
    const x = (Math.max(0, box.left) + Math.min(innerWidth, box.right)) / 2;
    const y = (Math.max(0, box.top) + Math.min(innerHeight, box.bottom)) / 2;
    if (!element.contains(document.elementFromPoint(x, y))) return null;
    return { x, y, viewport: { screenX, screenY, outerHeight, viewportHeight: innerHeight, deviceScale: devicePixelRatio } };
}"""
REVIEW_ROUTES = {"invoice": "/finance/payables/", "refund": "/service/refunds/"}
REVIEW_TITLES = {"invoice": "Invoice", "refund": "Refund request"}
CHOICE_TITLES = {"statement": "Reconcile commissions", "invoice": "Review invoice", "refund": "Review refund request"}


class CedarbridgeCompanion:
    def __init__(
        self, origin, workspace, send, apply_statement, *,
        clock=monotonic, pointer_delay=0.36, navigation_delay=0.75, tracing=None,
    ):
        self.origin = origin
        self.workspace = workspace
        self.send = send
        self.apply_statement = apply_statement
        self.clock = clock
        self.tracing = tracing
        self.trace_url = None
        self.pointer_delay = pointer_delay
        self.navigation_delay = navigation_delay
        self.page = None
        self.offer = None
        self.dismissed = set()
        self.status = None
        self.approving = False
        self.editing = False
        self.receipt_url = None

    def show(self, mode, **fields):
        state = {"mode": mode, **fields}
        if state != self.status:
            self.status = state
            self.send(state)

    def pointer(self, phase, **point):
        self.send({"mode": "pointer", "pointer": {"phase": phase, **point}})

    async def current(self, *, require_visible=True):
        url = self.page.url
        address = urlsplit(url)
        if f"{address.scheme}://{address.netloc}" != self.origin or not address.path.startswith("/mail/"):
            return None
        observed = await self.page.evaluate(MAIL_CONTEXT)
        if not observed or observed["url"] != url or not observed.pop("sourceVisible"):
            return None
        visible = observed.pop("visible")
        if require_visible and not visible:
            return None

        case = unquote(address.path.removeprefix("/mail/").rstrip("/"))
        email, records = self.workspace.message(case)
        if not email or email["subject"] != observed["subject"] or email["from"] != observed["sender"]:
            return None
        actions = observed.pop("actions")
        available = []
        for record in records:
            if email["decision"] == "ask" and record["module"] not in email["candidate_modules"]:
                continue
            context = self.record_context(observed, actions, record)
            if context:
                if context["kind"] == "statement" and email["decision"] == "offer":
                    context.update(evidence=email["reasoning"], confidence=email.get("confidence"))
                available.append(context)
        if email["decision"] == "ask" and len({item["kind"] for item in available}) == len(available) == 2:
            return {**observed, "kind": "question", "choices": available}
        if email["decision"] == "offer" and len(available) == 1:
            return available[0]
        return None

    def record_context(self, observed, actions, record):
        kind = {"reconciliation": "statement", "payables": "invoice", "refunds": "refund"}.get(record["module"])
        if not kind:
            return None
        route = "/finance/reconciliation/" if kind == "statement" else REVIEW_ROUTES[kind]
        for action in actions:
            target = urlsplit(action["target"])
            if f"{target.scheme}://{target.netloc}" == self.origin and unquote(target.path) == route + record["id"]:
                break
        else:
            return None
        context = {**observed, **action, "kind": kind, "record": record["id"]}
        if kind == "statement":
            proposal = record.get("proposed_sheet", record["sheet"])
            if record["revision"] or not proposal["rows"]:
                return None
            context.update(rows=proposal["entries"], revision=record["revision"])
            if "workbook_revision" in record:
                context["workbook_revision"] = record["workbook_revision"]
        return context

    @staticmethod
    def key(context):
        return json.dumps(context, ensure_ascii=False, sort_keys=True)

    async def observe(self):
        if self.approving:
            return
        if self.receipt_url == self.page.url:
            return
        self.receipt_url = None
        context = await self.current()
        if self.approving:
            return
        key = self.key(context)
        if not context or key in self.dismissed:
            self.offer = None
            self.editing = False
            self.show("idle", subtitle="Watching Cedarbridge ERP")
            return
        if not self.offer or self.offer["key"] != key:
            self.editing = False
            self.offer = {"id": uuid4().hex, "key": key, "context": context, "ready": self.clock() + OFFER_DELAY}
            self.show("idle", subtitle="Watching Cedarbridge ERP")
            return
        if self.clock() >= self.offer["ready"]:
            if self.tracing and "workbook_revision" in context and "trace" not in self.offer:
                self.offer["trace"] = self.tracing.offer()
            self.present(self.offer)

    def present(self, offer):
        context = offer.get("selected", offer["context"])
        kind = context["kind"]
        common = {"id": offer["id"], "orbMode": "inspect"}
        if kind == "question":
            choices = [{"id": action["kind"], "title": CHOICE_TITLES[action["kind"]]} for action in context["choices"]]
            self.show("question", **common, title="Which task should I do?", subtitle=context["subject"], choices=choices)
        elif kind == "statement":
            rows = context["rows"]
            try:
                total = sum((Decimal(row[4]) for row in rows), Decimal(0))
                amount = f" · ${total:,.2f} USD" if total.is_finite() else ""
            except InvalidOperation:
                amount = ""
            self.show("offer", **common, title="Prepare commission statement",
                      subtitle=f"{context['record']} · {len(rows)} policy lines{amount}",
                      confidence=context.get("confidence"),
                      evidence=context.get("evidence") or f"Commission figures start with policy {rows[0][0]}.",
                      detail=offer.get("error") or context["source"] + " → Apply CSV → Save → Verify",
                      editableRows=rows, previewAction="Review rows", approvalTitle="Save statement")
        else:
            title = REVIEW_TITLES[kind]
            self.show("offer", **common, title=context["action"] + "?",
                      subtitle=context["record"] + " · Linked from Mail",
                      detail="Open the record for your review.",
                      preview=context["subject"] + "\n" + context["sender"],
                      previewAction="Review source", approvalTitle="Open record")

    def dismiss(self, offer_id):
        if self.offer and self.offer["id"] == offer_id:
            self.dismissed.add(self.offer["key"])
            self.offer = None
            self.editing = False
            self.show("idle", subtitle="Watching Cedarbridge ERP")

    async def click(self, control, title, *, validate=None, navigates=False):
        self.show("working", title=title, subtitle="Cedarbridge ERP", orbMode="pointer")
        await control.scroll_into_view_if_needed(timeout=4000)
        point = await control.evaluate(TARGET_POINT, timeout=4000)
        if point:
            self.pointer("approach", **point)
        if navigates or point:
            delay = self.navigation_delay if navigates else self.pointer_delay
            if delay:
                await asyncio.sleep(delay)
        if validate is not None and not await validate():
            return False
        current = await control.evaluate(TARGET_POINT, timeout=4000)
        if self.pointer_delay and (not current or point != current):
            return False
        if current:
            self.pointer("click", **current)
        await control.click(timeout=4000)
        return True

    async def enter_csv(self, field, csv):
        if not await self.click(field, "Moving to Statement CSV…"):
            raise BrowserError("The CSV field is no longer visible.")
        self.show("working", title="Entering policy lines…", subtitle="Cedarbridge ERP", orbMode="typing")
        self.pointer("clear")
        if not self.pointer_delay:
            await field.fill(csv)
        else:
            for index, line in enumerate(csv.split("\n")):
                if index:
                    await field.press("Enter", timeout=4000)
                await field.press_sequentially(line, delay=1, timeout=5000)
        if await field.input_value() != csv:
            raise BrowserError("The CSV changed while being entered.")

    async def choose(self, offer_id, choice_id):
        offer = self.offer
        if not offer or offer["id"] != offer_id or "selected" in offer or self.clock() < offer["ready"]:
            return
        selected = next((item for item in offer["context"].get("choices", []) if item["kind"] == choice_id), None)
        if selected is None or self.key(await self.current()) != offer["key"] or self.offer is not offer:
            return
        offer["selected"] = selected
        if selected["kind"] == "statement":
            self.present(offer)
        else:
            await self.approve(offer_id)

    def begin_edit(self, offer_id):
        if self.offer and self.offer["id"] == offer_id:
            context = self.offer.get("selected", self.offer["context"])
            if context["kind"] == "statement":
                self.editing = True

    def verify_statement(self):
        self.pointer("clear")
        self.show("working", title="Reading back the saved revision…", subtitle="Cedarbridge ERP", orbMode="inspect")

    async def approve(self, offer_id, rows=None):
        offer = self.offer
        if self.approving or not offer or offer["id"] != offer_id or self.clock() < offer["ready"]:
            return
        context = offer.get("selected", offer["context"])
        if context["kind"] == "question":
            return
        self.approving = True

        async def unchanged():
            return self.key(await self.current(require_visible=False)) == offer["key"]

        try:
            if self.key(await self.current()) != offer["key"]:
                self.offer = None
                self.show("receipt", title="Review the current statement" if context["kind"] == "statement"
                          else "Review the current page", subtitle="Cedarbridge ERP",
                          detail="The page or statement changed. Open the source to review it.")
                return

            if context["kind"] == "statement":
                rows = context["rows"] if rows is None else rows
                if not self.editing and rows != context["rows"]:
                    return
                if not isinstance(rows, list) or not all(
                    isinstance(row, list) and all(isinstance(value, str) for value in row) for row in rows
                ):
                    return
                try:
                    approved = read_statement(rows_csv(rows))
                except ValueError as error:
                    offer["error"] = str(error)
                    self.present(offer)
                    return

                self.offer = None
                self.show("working", title="Opening the ERP statement…", subtitle="Cedarbridge ERP", orbMode="pointer")
                approval = {"record": context["record"], "revision": context["revision"], "rows": approved["entries"]}
                trace = offer.get("trace")
                trace_args = {}
                if "workbook_revision" in context:
                    from live_statement import canonical_rows

                    approval.update(
                        rows=canonical_rows(approval["rows"]),
                        workbook_revision=context["workbook_revision"],
                    )
                if trace:
                    self.trace_url = None
                    trace.mark("operator_approval", approved=True, rows=len(approval["rows"]))
                    trace_args["trace"] = trace
                try:
                    result = await self.apply_statement(
                        self.page.context, self.page, self.origin, approval, self,
                        source_is_current=unchanged, **trace_args,
                    )
                except BrowserError:
                    if trace:
                        await self.publish_trace(trace, "failed")
                    raise
                self.receipt_url = context["url"]
                title = {"verified": "Saved and verified", "failed": "Save could not be verified"}.get(
                    result["outcome"], "Review the current statement"
                )
                self.show("receipt", title=title, subtitle=context["record"], detail=result["message"])
                if trace:
                    await self.publish_trace(trace, result["outcome"])
                return

            self.offer = None
            control = self.page.locator(".message-actions").get_by_role("link", name=context["action"], exact=True)
            if await self.click(control, context["action"] + "…", validate=unchanged, navigates=True):
                await self.page.wait_for_url(context["target"], timeout=5000)
                await self.page.get_by_role("heading", name=context["record"], exact=True).wait_for(timeout=5000)
                self.receipt_url = self.page.url
                self.show("receipt", title=REVIEW_TITLES[context["kind"]] + " opened",
                          subtitle=context["record"], detail="Your turn to review the record.")
        except BrowserError:
            self.receipt_url = self.page.url
            self.show("receipt", title="Review the current page", subtitle="Cedarbridge ERP",
                      detail="The browser action could not be confirmed.")
        finally:
            self.approving = False
            if not self.offer:
                self.editing = False
            self.pointer("clear")

    async def publish_trace(self, trace, outcome):
        try:
            self.trace_url = await asyncio.to_thread(trace.publish, outcome)
            print(f"Langfuse trace: {self.trace_url}", flush=True)
        except Exception as error:
            print(f"Langfuse export failed ({type(error).__name__}).", flush=True)

    async def watch(self):
        while not self.page.is_closed():
            try:
                await self.observe()
            except BrowserError:
                # The document can be replaced while following a link.
                pass
            await asyncio.sleep(0.18)


class NativePanel:
    def __init__(self, process):
        self.process = process

    @classmethod
    async def start(cls, browser):
        subprocess.run(["node", str(FAST_FORWARD / "scripts/wb544-companion.cjs"), "--build-panel"], check=True)
        session = await browser.new_browser_cdp_session()
        try:
            info = await session.send("SystemInfo.getProcessInfo")
            pid = next(item["id"] for item in info["processInfo"] if item["type"] == "browser")
        finally:
            await session.detach()
        process = await asyncio.create_subprocess_exec(
            str(FAST_FORWARD / ".langfuse/native/fast-forward-panel"), str(pid),
            "--activate-browser",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        )
        panel = cls(process)
        try:
            if await asyncio.wait_for(process.stdout.readline(), timeout=5) != b"ready\n":
                raise RuntimeError("The Fast Forward panel did not start.")
        except BaseException:
            await panel.close()
            raise
        return panel

    def send(self, state):
        if self.process.returncode is None and not self.process.stdin.is_closing():
            self.process.stdin.write(json.dumps(state, ensure_ascii=False).encode() + b"\n")

    async def receive(self, companion):
        while line := await self.process.stdout.readline():
            packet = json.loads(line)
            action = packet.get("action")
            if action == "quit":
                return
            if action == "dismiss":
                companion.dismiss(packet.get("id"))
            if action == "edit":
                companion.begin_edit(packet.get("id"))
            if action == "choose":
                await companion.choose(packet.get("id"), packet.get("choice"))
            if action == "approve":
                await companion.approve(packet.get("id"), packet.get("rows"))

    async def drive(self, companion, closed):
        tasks = [asyncio.create_task(task) for task in (companion.watch(), self.receive(companion), closed.wait())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def close(self):
        if self.process.returncode is None:
            self.process.stdin.close()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=2)
            except asyncio.TimeoutError:
                self.process.terminate()
                await self.process.wait()
