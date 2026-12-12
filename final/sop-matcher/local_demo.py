"""Run Cedarbridge ERP with a local Playwright agent."""
import argparse
import asyncio
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import parse_qs, quote, unquote, urlsplit
from zipfile import BadZipFile

from playwright.async_api import Error as BrowserError, async_playwright

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agent"))

from commission import read_statement, rows_csv
from data_loader import DATA_DIR, load_all_scenarios
from matcher import load_corpus
from workspace_data import MODULES, StaleRecord, Workspace

ASSETS = {
    "/assets/desk.css": "text/css",
    "/assets/desk.js": "text/javascript",
    "/assets/reconciliation.js": "text/javascript",
    "/assets/ui.js": "text/javascript",
}
PAGES = ("/mail", *MODULES.values())


class WorkspaceHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, workspace, orb_owns_approval=False, **kwargs):
        self.workspace = workspace
        self.orb_owns_approval = orb_owns_approval
        super().__init__(*args, **kwargs)

    def do_GET(self):
        target = urlsplit(self.path)
        path = target.path.rstrip("/") or "/"
        if path in ASSETS:
            asset = ROOT / "workspace" / Path(path).name
            self.send_content(asset.read_bytes(), ASSETS[path] + "; charset=utf-8")
        elif path == "/" or any(path == page or path.startswith(page + "/") for page in PAGES):
            self.send_content((ROOT / "workspace/index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/workspace":
            data = self.workspace.snapshot()
            if self.orb_owns_approval:
                data["approval_surface"] = "orb"
            self.send_json(data)
        elif path.startswith("/attachments/") and path.endswith(".pdf"):
            parts = path.removeprefix("/attachments/").split("/", 1)
            if len(parts) == 2:
                document = self.workspace.document_files.get(tuple(map(unquote, parts)))
                if document is None:
                    self.send_error(404)
                else:
                    self.send_content(document.read_bytes(), "application/pdf")
                return
            case = parts[0].removesuffix(".pdf")
            email = self.workspace.emails.get(case)
            attachment = Path(DATA_DIR) / email.get("attachment_case", case) / "attachment.pdf" if email else None
            live = self.workspace.live
            if live and case == live.email["id"]:
                self.send_content(live.pdf, "application/pdf")
            elif attachment and attachment.is_file():
                self.send_content(attachment.read_bytes(), "application/pdf")
            else:
                self.send_error(404)
        elif path == "/erp":
            case = parse_qs(target.query).get("record", [""])[0]
            record_id = self.workspace.emails.get(case, {}).get("record")
            record = self.workspace.records.get(record_id)
            if record and record["module"] == "reconciliation":
                self.send_response(302)
                self.send_header("Location", statement_path(record_id))
                self.end_headers()
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path != "/api/commission/parse-csv" and not path.startswith("/api/statements/"):
            self.send_json({"error": "Endpoint not found."}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 256_000:
                raise ValueError("The submitted data is empty or too large.")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("The submitted data must be an object.")
            if path == "/api/commission/parse-csv":
                if not isinstance(payload.get("csv"), str):
                    raise ValueError("Paste the CSV content before importing.")
                self.send_json(read_statement(payload["csv"]))
            else:
                record_id = unquote(path.removeprefix("/api/statements/"))
                self.send_json(self.workspace.save_statement(record_id, payload))
        except StaleRecord as error:
            self.send_json({"error": str(error)}, 409)
        except (ValueError, UnicodeError) as error:
            self.send_json({"error": str(error)}, 400)

    def send_json(self, payload, status=200):
        self.send_content(json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8", status)

    def send_content(self, payload, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        pass


def statement_path(record_id):
    return MODULES["reconciliation"] + "/" + quote(record_id, safe="") + "?tab=policy-lines"


async def approval_is_current(page, url, approval):
    if page.url != url:
        return False
    return await page.evaluate(
        """approval => {
            const card = document.getElementById('handover');
            return Boolean(card && card.checkVisibility() && card.dataset.approval === JSON.stringify(approval));
        }""",
        approval,
    )


async def statement_tab(context, origin, path):
    tab = await context.new_page()
    try:
        await tab.goto(origin + path, wait_until="domcontentloaded")
        await tab.locator("#statement-record").wait_for()
        return tab
    except BrowserError:
        await tab.close()
        raise


def receipt(outcome, message, path=None):
    return {"outcome": outcome, "message": message, "path": path}


async def policy_rows(page):
    return await page.locator("#policy-lines tbody tr").evaluate_all(
        "rows => rows.map(row => Array.from(row.querySelectorAll('input'), field => field.value))"
    )


async def apply_statement(context, page, origin, approval, companion=None, *, source_is_current=None, trace=None):
    async def click(control, title):
        if companion:
            if not await companion.click(control, title):
                raise BrowserError("The statement control is no longer visible.")
        else:
            await control.click()

    try:
        csv = rows_csv(approval["rows"])
        approved = read_statement(csv)
    except ValueError as error:
        return receipt("invalid", str(error))

    source_url = page.url
    async def approval_current():
        if source_is_current is not None:
            return await source_is_current()
        return await approval_is_current(page, source_url, approval)

    if companion:
        await asyncio.sleep(companion.navigation_delay)
    if not await approval_current():
        return receipt("stopped", "Approval is no longer current. Open the source email.")
    record_id, revision = approval["record"], approval["revision"]
    workbook_revision = approval.get("workbook_revision")
    live = companion.workspace.live if workbook_revision and companion else None
    path = statement_path(record_id)
    erp = await statement_tab(context, origin, path + "&entry=assistant")
    try:
        if companion:
            await erp.bring_to_front()
        record = erp.locator("#statement-record")
        revision_matches = (await record.get_attribute("data-record") == record_id
                            and await record.get_attribute("data-revision") == str(revision))
        if trace:
            trace.mark("check_workbook_revision", matches_preview=revision_matches)
        if not revision_matches:
            return receipt("stopped", "The statement changed after the suggestion was opened. Review the current revision.", path)

        await click(erp.get_by_text("CSV import", exact=True), "Opening CSV import…")
        field = erp.get_by_role("textbox", name="Statement CSV")
        if companion:
            await companion.enter_csv(field, csv)
        else:
            await field.fill(csv)
        await click(erp.get_by_role("button", name="Apply CSV to table"), "Applying CSV to policy lines…")
        feedback = erp.get_by_role("status")
        await feedback.filter(has_text="CSV applied to the table").wait_for()
        if trace:
            trace.mark("apply_csv_to_policy_lines", rows=approved["rows"])

        async def can_save():
            return await approval_current() and await policy_rows(erp) == approved["entries"]

        if companion:
            saved = await companion.click(
                erp.get_by_role("button", name="Save statement"), "Saving the statement…",
                validate=can_save,
            )
            if not saved:
                return receipt("stopped", "The approval or policy lines changed before saving.", path)
        else:
            if not await can_save():
                return receipt("stopped", "The approval or policy lines changed before saving.", path)
            await erp.get_by_role("button", name="Save statement").click()
        save_result = erp.locator('#statement-record [data-outcome="saved"], #statement-record [data-outcome="failed"]')
        await save_result.wait_for()
        saved = await save_result.get_attribute("data-outcome") == "saved"
        if trace:
            trace.mark("save_statement_workbook", acknowledged=saved)
        if not saved:
            return receipt("stopped", await save_result.inner_text(), path)

        if companion:
            companion.verify_statement()
            await asyncio.sleep(companion.navigation_delay)
        fresh = await statement_tab(context, origin, path)
        try:
            persisted = fresh.locator("#statement-record")
            erp_matches = (
                await persisted.get_attribute("data-record") == record_id
                and await persisted.get_attribute("data-revision") == str(revision + 1)
                and await policy_rows(fresh) == approved["entries"]
            )
            workbook_matches = True
            if live:
                try:
                    saved_revision, saved_sheet = await asyncio.to_thread(live.snapshot)
                    workbook_matches = saved_revision != workbook_revision and saved_sheet["entries"] == approved["entries"]
                except (OSError, ValueError, BadZipFile):
                    workbook_matches = False
            if trace:
                trace.mark("verify_erp_and_workbook", erp_matches=erp_matches, workbook_matches=workbook_matches,
                           exact_cells_match=erp_matches and workbook_matches)
            if not (erp_matches and workbook_matches):
                return receipt("failed", "Verification failed. The saved revision or policy lines differ from the approval.", path)
        finally:
            await fresh.close()
    finally:
        await erp.close()
        if not page.is_closed():
            await page.bring_to_front()

    destination = "ERP and workbook" if live else "ERP"
    return receipt("verified", f"Verified in {destination} · {approved['rows']} policy lines · ${approved['total']} USD", path)


async def open_desk(context, origin, workspace, companion=None, message=None):
    async def accept(source, approval):
        page = source["page"]
        address = urlsplit(page.url)
        case = address.path.removeprefix("/mail/")
        email = workspace.emails.get(case)
        if (
            source["frame"] != page.main_frame or f"{address.scheme}://{address.netloc}" != origin
            or not address.path.startswith("/mail/") or email is None or email["decision"] != "offer"
            or not isinstance(approval, dict) or not isinstance(approval.get("record"), str)
            or email["record"] != approval["record"] or type(approval.get("revision")) is not int
            or not isinstance(approval.get("token"), str) or not isinstance(approval.get("rows"), list)
            or not all(isinstance(row, list) and all(isinstance(value, str) for value in row) for row in approval["rows"])
        ):
            return receipt("stopped", "The browser approval could not be verified.")
        record = workspace.records.get(approval["record"])
        if not record or record["module"] != "reconciliation":
            return receipt("stopped", "This email has no commission statement to update.")
        try:
            return await apply_statement(context, page, origin, approval)
        except BrowserError:
            return receipt("failed", "Browser operation failed. Review the statement before retrying.")

    if not companion:
        await context.expose_binding("applyApprovedStatement", accept)
    desk = await context.new_page()
    path = "/mail/" + quote(message, safe="") if message else "/"
    await desk.goto(origin + path, wait_until="domcontentloaded")
    if companion:
        companion.page = desk
    return desk


async def run(browser_channel, mode, origin, workspace, message=None, *, tracing=None, expected=None):
    replay_mode = mode.startswith("replay")
    async with async_playwright() as playwright:
        native_mode = mode == "fast-forward"
        browser = await playwright.chromium.launch(
            channel=browser_channel, headless=replay_mode,
            args=["--window-size=1440,940"] if native_mode else [],
        )
        panel = None
        try:
            # Match the visible native window when it is resized.
            context = await browser.new_context(no_viewport=not replay_mode)
            companion = None
            if native_mode:
                from fast_forward import CedarbridgeCompanion, NativePanel

                panel = await NativePanel.start(browser)
                companion = CedarbridgeCompanion(origin, workspace, panel.send, apply_statement, tracing=tracing)
            elif mode in ("replay-fast-forward", "replay-workbook"):
                from fast_forward import CedarbridgeCompanion
                from fast_forward_replay import RecordingPanel

                recording = RecordingPanel()
                companion = CedarbridgeCompanion(
                    origin, workspace, recording.send, apply_statement, clock=lambda: recording.now,
                    pointer_delay=0, tracing=tracing,
                )

            desk = await open_desk(context, origin, workspace, companion, message)
            if mode == "replay":
                from workspace_replay import replay

                await replay(desk, origin)
            elif mode == "replay-fast-forward":
                from fast_forward_replay import replay, replay_standalone

                await replay_standalone(desk, origin, companion, recording)
                await desk.goto(origin + "/")
                await replay(desk, origin, companion, recording)
            elif mode == "replay-workbook":
                from fast_forward_replay import replay_workbook

                await replay_workbook(desk, origin, companion, recording, expected)
                if tracing and not companion.trace_url:
                    raise RuntimeError("The Langfuse trace could not be exported.")
            else:
                closed = asyncio.Event()
                desk.on("close", lambda *_: closed.set())
                browser.on("disconnected", lambda *_: closed.set())
                if panel:
                    await desk.bring_to_front()
                    print("Fast Forward is connected to Cedarbridge ERP.", flush=True)
                    await panel.drive(companion, closed)
                elif not desk.is_closed():
                    await closed.wait()
        finally:
            if panel:
                await panel.close()
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome", help="browser channel, defaults to installed Chrome")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--replay", dest="mode", action="store_const", const="replay",
                       help="run the local browser regression cases headlessly")
    modes.add_argument("--fast-forward", dest="mode", action="store_const", const="fast-forward",
                       help="launch Cedarbridge with the macOS Fast Forward orb")
    modes.add_argument("--replay-fast-forward", dest="mode", action="store_const", const="replay-fast-forward",
                       help="replay Fast Forward decisions and approvals headlessly")
    modes.add_argument("--replay-workbook", dest="mode", action="store_const", const="replay-workbook",
                       help="replay the orb-approved PDF-to-Excel flow headlessly")
    parser.add_argument("--statement-pdf", type=Path, help="a commission PDF to load as inbox mail")
    parser.add_argument("--workbook", type=Path, help="a sandbox .xlsx to create or open")
    parser.add_argument("--env-file", type=Path, help="the Langfuse credentials file")
    parser.add_argument("--expected-workbook", type=Path, help="JSON with independently expected rows and total")
    parser.add_argument("--message", help="open a specific demo message at startup, such as scenario_06")
    parser.set_defaults(mode="")
    args = parser.parse_args()
    live = tracing = expected = None
    if args.statement_pdf or args.workbook or args.mode == "replay-workbook":
        if not (args.statement_pdf and args.workbook and args.mode in ("fast-forward", "replay-workbook")):
            parser.error("Use --statement-pdf and --workbook with --fast-forward or --replay-workbook.")
        if args.mode == "replay-workbook" and not args.expected_workbook:
            parser.error("--replay-workbook requires --expected-workbook.")
        from cedarbridge_tracing import CedarbridgeTracing
        from live_statement import LiveStatement
        from pypdf.errors import PdfReadError

        try:
            live = LiveStatement(args.statement_pdf, args.workbook)
            tracing = CedarbridgeTracing.configure(live, args.env_file)
            if args.env_file and not tracing:
                parser.error("The env file must contain both Langfuse API keys.")
            if args.expected_workbook:
                expected = json.loads(args.expected_workbook.read_text())
        except (ValueError, OSError, PdfReadError) as error:
            parser.error(str(error))
        args.message = args.message or live.email["id"]
    workspace = Workspace(load_all_scenarios(include_envelope=True), load_corpus(), live=live)
    if args.mode in ("fast-forward", "replay-fast-forward"):
        from standalone import load_standalone

        load_standalone(workspace)
    if args.message and args.message not in workspace.emails:
        parser.error("Unknown demo message")
    handler = partial(WorkspaceHandler, workspace=workspace, orb_owns_approval=args.mode in ("fast-forward", "replay-fast-forward", "replay-workbook"))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            print(f"Cedarbridge ERP running at {origin}", flush=True)
            asyncio.run(run(args.channel, args.mode, origin, workspace, args.message,
                            tracing=tracing, expected=expected))
        finally:
            server.shutdown()
            server_thread.join()


if __name__ == "__main__":
    main()
