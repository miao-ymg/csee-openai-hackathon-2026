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
    def __init__(self, *args, workspace, **kwargs):
        self.workspace = workspace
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
            self.send_json(self.workspace.snapshot())
        elif path.startswith("/attachments/") and path.endswith(".pdf"):
            case = path.removeprefix("/attachments/").removesuffix(".pdf")
            attachment = Path(DATA_DIR) / case / "attachment.pdf"
            if case not in self.workspace.emails or not attachment.is_file():
                self.send_error(404)
            else:
                self.send_content(attachment.read_bytes(), "application/pdf")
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


async def apply_statement(context, page, origin, approval):
    try:
        csv = rows_csv(approval["rows"])
        approved = read_statement(csv)
    except ValueError as error:
        return receipt("invalid", str(error))

    source_url = page.url
    if not await approval_is_current(page, source_url, approval):
        return receipt("stopped", "Approval is no longer current. Open the source email.")
    record_id, revision = approval["record"], approval["revision"]
    path = statement_path(record_id)
    erp = await statement_tab(context, origin, path + "&entry=assistant")
    try:
        record = erp.locator("#statement-record")
        if await record.get_attribute("data-record") != record_id or await record.get_attribute("data-revision") != str(revision):
            return receipt("stopped", "The statement changed after the suggestion was opened. Review the current revision.", path)

        await erp.get_by_text("CSV import", exact=True).click()
        await erp.get_by_role("textbox", name="Statement CSV").fill(csv)
        await erp.get_by_role("button", name="Apply CSV to table").click()
        feedback = erp.get_by_role("status")
        await feedback.filter(has_text="CSV applied to the table").wait_for()
        if not await approval_is_current(page, source_url, approval):
            return receipt("stopped", "Approval changed before saving.", path)

        await erp.get_by_role("button", name="Save statement").click()
        save_result = erp.locator('#statement-record [data-outcome="saved"], #statement-record [data-outcome="failed"]')
        await save_result.wait_for()
        if await save_result.get_attribute("data-outcome") == "failed":
            return receipt("stopped", await save_result.inner_text(), path)

        fresh = await statement_tab(context, origin, path)
        try:
            persisted = fresh.locator("#statement-record")
            rows = await fresh.locator("#policy-lines tbody tr").evaluate_all(
                "rows => rows.map(row => Array.from(row.querySelectorAll('input'), field => field.value))"
            )
            if (
                await persisted.get_attribute("data-record") != record_id
                or await persisted.get_attribute("data-revision") != str(revision + 1)
                or rows != approved["entries"]
            ):
                return receipt("failed", "Verification failed. The saved revision or policy lines differ from the approval.", path)
        finally:
            await fresh.close()
    finally:
        await erp.close()
        if not page.is_closed():
            await page.bring_to_front()

    return receipt("verified", f"Verified in ERP · {approved['rows']} policy lines · ${approved['total']} USD", path)


async def open_desk(context, origin, workspace):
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

    await context.expose_binding("applyApprovedStatement", accept)
    desk = await context.new_page()
    await desk.goto(origin + "/", wait_until="domcontentloaded")
    return desk


async def run(browser_channel, replay_mode, origin, workspace):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel=browser_channel, headless=replay_mode)
        try:
            # A fixed viewport can extend past the visible native window when it is resized.
            context = await browser.new_context(no_viewport=not replay_mode)
            desk = await open_desk(context, origin, workspace)
            if replay_mode:
                from workspace_replay import replay

                await replay(desk, origin)
            else:
                closed = asyncio.Event()
                desk.on("close", lambda *_: closed.set())
                browser.on("disconnected", lambda *_: closed.set())
                if not desk.is_closed():
                    await closed.wait()
        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome", help="browser channel, defaults to installed Chrome")
    parser.add_argument("--replay", action="store_true", help="run the local browser regression cases headlessly")
    args = parser.parse_args()
    workspace = Workspace(load_all_scenarios(include_envelope=True), load_corpus())
    handler = partial(WorkspaceHandler, workspace=workspace)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            print(f"Cedarbridge ERP running at {origin}", flush=True)
            asyncio.run(run(args.channel, args.replay, origin, workspace))
        finally:
            server.shutdown()
            server_thread.join()


if __name__ == "__main__":
    main()
