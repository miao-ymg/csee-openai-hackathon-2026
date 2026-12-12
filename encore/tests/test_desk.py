"""The finance desk mock (desk/), driven through Bridge by role and accessible name."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest
from playwright.async_api import Page, expect

import encore.browser as browser_module
from encore.browser import Bridge

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "desk" / "data"
CASE_IDS = [
    "recon-northwind-oct",
    "recon-vague-pdf",
    "recon-scan-alt",
    "invoice-lookalike",
    "cancellation-lookalike",
]
SOPS = {
    "recon-northwind-oct": "commission_reconciliation",
    "recon-vague-pdf": "commission_reconciliation",
    "recon-scan-alt": "commission_reconciliation",
    "invoice-lookalike": "premium_invoice",
    "cancellation-lookalike": "commission_clawback",
}
EMAIL_TYPES = {
    "commission_statement", "premium_invoice", "cancellation_notice", "dispute_reply", "onboarding", "newsletter",
}
TRACKER_COLUMNS = ["Carrier", "Month", "Policy no.", "Agent", "Premium", "Commission"]
# The header synonyms a commission statement may use for the four standard columns.
SYNONYMS = {
    "policy_no": {"Policy No", "Policy #", "PolicyID", "Pol. number"},
    "agent": {"Agent", "Producer", "Broker", "Sold by"},
    "premium": {"Premium", "Written premium", "GWP", "Premium (USD)"},
    "commission": {"Commission", "Comm.", "Commission due", "Comm amt"},
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


# ------------------------------------------------------------------ helpers

def load_case(case_id: str) -> dict:
    return json.loads((DATA / f"{case_id}.json").read_text(encoding="utf-8"))


def inbox_name(email: dict) -> str:
    return f"{email['from']} — {email['subject']}"


def work_email(case: dict) -> dict:
    return next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])


def money(value: float) -> str:
    return f"{value:,.2f}"


def number(text: str) -> float:
    return float(text.replace("$", "").replace(",", ""))


def period_of(attachment: dict) -> str:
    """The statement month as YYYY-MM, from the title lines or else the file name."""
    for text in [*attachment["title_lines"], attachment["filename"]]:
        found = re.search(r"(?<!\d)(20\d{2})-(0[1-9]|1[0-2])(?!\d)", text)
        if found:
            return f"{found[1]}-{found[2]}"
        found = re.search(rf"\b({'|'.join(MONTHS)}) (20\d{{2}})\b", text)
        if found:
            return f"{found[2]}-{MONTHS.index(found[1]) + 1:02d}"
    raise AssertionError(f"no statement period in {attachment['filename']}")


def standard_rows(sender: str, attachment: dict) -> list[dict]:
    """A statement attachment in the tracker's standard form, mapped by header synonyms only."""
    at = {}
    for field_name, names in SYNONYMS.items():
        hits = [i for i, column in enumerate(attachment["columns"]) if column in names]
        assert len(hits) == 1, f"{attachment['filename']}: {field_name} matches columns {hits}"
        at[field_name] = hits[0]
    month = period_of(attachment)
    return [{
        "carrier": sender, "month": month, "policy_no": row[at["policy_no"]], "agent": row[at["agent"]],
        "premium": number(row[at["premium"]]), "commission": number(row[at["commission"]]),
    } for row in attachment["rows"]]


def button(page: Page, name: str):
    return page.get_by_role("button", name=name, exact=True)


def textbox(page: Page, name: str):
    return page.get_by_role("textbox", name=name, exact=True)


def dropdown(page: Page, name: str):
    return page.get_by_role("combobox", name=name, exact=True)


def status(page: Page):
    return page.get_by_role("main").get_by_role("status")


async def read_table(page: Page, name: str) -> tuple[list[str], list[list[str]]]:
    table = page.get_by_role("table", name=name, exact=True)
    header = [text.strip() for text in await table.get_by_role("columnheader").all_inner_texts()]
    lines = table.get_by_role("row")
    rows = []
    for i in range(1, await lines.count()):
        rows.append([text.strip() for text in await lines.nth(i).get_by_role("cell").all_inner_texts()])
    return header, rows


async def add_row(page: Page, row: dict, premium: str | None = None, commission: str | None = None) -> None:
    await textbox(page, "Carrier").fill(row["carrier"])
    await textbox(page, "Month").fill(row["month"])
    await textbox(page, "Policy no.").fill(row["policy_no"])
    await textbox(page, "Agent").fill(row["agent"])
    await textbox(page, "Premium").fill(premium if premium is not None else str(row["premium"]))
    await textbox(page, "Commission").fill(commission if commission is not None else str(row["commission"]))
    await button(page, "Add row").click()


async def context(bridge: Bridge) -> dict:
    return (await bridge.facts())["context"]


@pytest.fixture
async def desk(tmp_path, monkeypatch):
    # The desk is tested on its own; the overlay in overlay/ is not part of it.
    monkeypatch.setattr(browser_module, "OVERLAY_DIR", tmp_path / "no-overlay")
    bridge = Bridge(ROOT, headless=True)
    await bridge.start()
    try:
        yield bridge
    finally:
        await bridge.stop()


# -------------------------------------------------------------------- tests

async def test_inbox_lists_the_emails_by_sender_and_subject(desk):
    case = load_case("recon-northwind-oct")
    failed: list[str] = []
    desk.page.on("requestfailed", lambda request: failed.append(request.url))
    requests: list[str] = []
    desk.page.on("request", lambda request: requests.append(request.url))
    page = await desk.open("/desk/index.html")  # no ?case= loads recon-northwind-oct

    assert await page.title() == "Mail — Finance desk"
    for tool in ("Mail", "Sheets", "ERP"):
        await expect(page.get_by_role("navigation").get_by_role("button", name=tool, exact=True)).to_be_visible()

    # One button per email, named "<sender> — <subject>" and nothing else, newest first.
    newest_first = sorted(case["emails"], key=lambda e: e["received"], reverse=True)
    rows = page.get_by_role("main").get_by_role("button")
    await expect(rows).to_have_count(len(case["emails"]))
    for i, email in enumerate(newest_first):
        await expect(rows.nth(i)).to_have_accessible_name(inbox_name(email))
        await expect(button(page, inbox_name(email))).to_be_visible()
    # The date and the unread marker are there to see, but are not part of the name.
    first = await rows.nth(0).inner_text()
    assert "9 Nov" in first and "●" in first

    ctx = await context(desk)
    assert ctx["tool"] == "mail"
    assert ctx["mail"] == {"view": "inbox", "email": None, "attachment": None}
    assert ctx["sheets"] == {"sheet": "Commission tracker", "tracker_rows": len(case["tracker_rows"]), "exports": []}
    assert ctx["erp"] == {"screen": "Commission import", "batches": []}
    assert ctx["status"] == ""
    await expect(status(page)).to_have_count(0)

    # The page asks the server for itself, its style, its script and its case file only.
    assert failed == []
    assert sorted(url.split("/desk/")[1] for url in requests if not url.startswith("data:")) == [
        "data/recon-northwind-oct.json", "desk.css", "desk.js", "index.html",
    ]


async def test_events_carry_the_context_after_the_action(desk):
    case = load_case("recon-scan-alt")
    email = work_email(case)
    attachment = email["attachments"][0]
    events = []
    desk.on_event(events.append)
    page = await desk.open("/desk/index.html?case=recon-scan-alt")

    async def click_event(target: str):
        for _ in range(250):
            for event in events:
                if event.type == "click" and event.target == target:
                    return event
            await asyncio.sleep(0.02)
        raise AssertionError(f"no click on {target!r}; got {[(e.type, e.target) for e in events]}")

    await button(page, inbox_name(email)).click()
    opened = await click_event(inbox_name(email))  # the whole name, not a clipped one
    assert opened.role == "button" and opened.title == "Mail — Finance desk"
    assert opened.facts["context"]["mail"]["view"] == "message"
    assert opened.facts["context"]["mail"]["email"]["id"] == email["id"]
    assert await page.locator(opened.selector).count() == 1

    await button(page, f"Open {attachment['filename']}").click()
    shown = (await click_event(f"Open {attachment['filename']}")).facts["context"]["mail"]["attachment"]
    assert shown["kind"] == "scan" and shown["columns"] == attachment["columns"]
    assert shown["title_lines"][2] == "Statement period: September 2026"
    assert standard_rows(email["from"], shown) == case["work_item"]["expected"]["rows"]

    await button(page, "Sheets").click()
    switched = await click_event("Sheets")
    assert switched.facts["context"]["tool"] == "sheets" and switched.facts["title"] == "Sheets — Finance desk"
    # The mail tool keeps its place while another tool is in front.
    assert switched.facts["context"]["mail"]["attachment"]["filename"] == attachment["filename"]


async def test_reconciliation_of_the_vague_pdf_by_hand(desk):
    case = load_case("recon-vague-pdf")
    email = work_email(case)
    attachment = email["attachments"][0]
    want = case["work_item"]["expected"]
    page = await desk.open("/desk/index.html?case=recon-vague-pdf")
    reloads: list[str] = []
    page.on("framenavigated", lambda frame: reloads.append(frame.url))

    # Mail: open the email and its attachment.
    assert email["subject"] == "October documents" and attachment["kind"] == "pdf"
    await button(page, inbox_name(email)).click()
    await expect(page.get_by_role("heading", level=2, name=email["subject"], exact=True)).to_be_visible()
    await expect(page.get_by_text(f"<{email['from_email']}>")).to_be_visible()
    ctx = await context(desk)
    assert ctx["mail"]["view"] == "message"
    assert ctx["mail"]["email"] == {
        "id": email["id"], "from": email["from"], "from_email": email["from_email"], "subject": email["subject"],
        "received": email["received"], "body": email["body"], "attachments": [attachment["filename"]],
        "answered": False,
    }
    assert ctx["mail"]["attachment"] is None

    await button(page, f"Open {attachment['filename']}").click()
    await expect(page.get_by_role("heading", level=3, name=attachment["filename"], exact=True)).to_be_visible()
    await expect(page.get_by_text("PDF", exact=True)).to_be_visible()
    on_screen = await page.get_by_role("main").inner_text()
    for line in attachment["title_lines"] + [attachment["total_line"]]:
        assert line in on_screen
    shown = (await context(desk))["mail"]["attachment"]
    assert shown == {key: attachment[key] for key in
                     ("filename", "kind", "title_lines", "columns", "rows", "total_line")}
    assert shown["columns"] == ["Producer", "PolicyID", "Line of business", "GWP", "Comm amt"]
    assert shown["rows"][0] == ["Priya Raman", "BWL0093417", "Term life", "2,450.00", "245.00"]
    assert await read_table(page, attachment["filename"]) == (attachment["columns"], attachment["rows"])

    # What a clerk reads off the attachment is exactly what the case expects.
    rows = standard_rows(shown_sender := ctx["mail"]["email"]["from"], shown)
    assert rows == want["rows"] and 5 <= len(rows) <= 7

    # Sheets: enter every row, then export the month.
    await button(page, "Sheets").click()
    assert await page.title() == "Sheets — Finance desk"
    header, before = await read_table(page, "Commission tracker")
    assert header == TRACKER_COLUMNS and len(before) == len(case["tracker_rows"])
    for i, row in enumerate(rows):
        # Amounts are typed the way the statement prints them, or as plain numbers.
        cells = shown["rows"][i]
        await add_row(page, row, premium=cells[3] if i % 2 == 0 else None, commission=cells[4] if i % 2 else None)
        await expect(status(page)).to_have_text("Row added")
        await expect(textbox(page, "Carrier")).to_have_value("")
    _, after = await read_table(page, "Commission tracker")
    assert after[:len(before)] == before
    assert after[len(before):] == [
        [r["carrier"], r["month"], r["policy_no"], r["agent"], money(r["premium"]), money(r["commission"])]
        for r in want["rows"]
    ]

    await dropdown(page, "Export carrier").select_option(shown_sender)
    await dropdown(page, "Export month").select_option(rows[0]["month"])
    await button(page, "Export as CSV").click()
    await expect(status(page)).to_have_text(f"Exported {want['csv']}")
    await expect(page.get_by_role("heading", name="Exports", exact=True)).to_be_visible()
    export_line = f"{want['csv']} · {len(rows)} rows · total {money(want['total_commission'])}"
    await expect(page.get_by_role("listitem").filter(has_text=want["csv"])).to_have_text(export_line)

    # ERP: upload the export.
    await button(page, "ERP").click()
    assert await page.title() == "ERP — Finance desk"
    await dropdown(page, "Export file").select_option(want["csv"])
    await button(page, "Upload").click()
    imported = f"Imported {len(rows)} rows · total commission {money(want['total_commission'])}"
    await expect(status(page)).to_have_text(imported)
    assert imported == "Imported 6 rows · total commission 1,866.29"
    assert await read_table(page, "Import batches") == (
        ["File", "Rows", "Total commission", "Status"],
        [[want["csv"], str(len(rows)), money(want["total_commission"]), "Imported"]],
    )

    # Mail: the message is still open. Reply, then archive.
    await button(page, "Mail").click()
    assert await page.title() == "Mail — Finance desk"
    await expect(page.get_by_role("heading", level=2, name=email["subject"], exact=True)).to_be_visible()
    await expect(textbox(page, "Reply")).to_have_count(0)
    await button(page, "Reply").click()
    await textbox(page, "Reply").fill("Received and booked, thank you.")
    await button(page, "Send").click()
    await expect(status(page)).to_have_text(f"Reply sent to {want['reply_to']}")
    await expect(status(page)).to_have_count(1)
    await expect(textbox(page, "Reply")).to_have_count(0)
    assert (await context(desk))["mail"]["email"]["answered"] is True

    await button(page, "Archive").click()
    await expect(status(page)).to_have_text("Archived")
    await expect(button(page, inbox_name(email))).to_have_count(0)
    await expect(page.get_by_role("main").get_by_role("button")).to_have_count(len(case["emails"]) - 1)

    batch = {"file": want["csv"], "rows": len(rows), "total": want["total_commission"]}
    ctx = await context(desk)
    assert ctx["tool"] == "mail"
    assert ctx["mail"] == {"view": "inbox", "email": None, "attachment": None}
    assert ctx["sheets"] == {
        "sheet": "Commission tracker", "tracker_rows": len(case["tracker_rows"]) + len(rows), "exports": [batch],
    }
    assert ctx["erp"] == {"screen": "Commission import", "batches": [batch]}
    assert ctx["status"] == "Archived"
    assert reloads == []  # one page, never reloaded

    done = await page.evaluate("() => window.__deskState()")
    assert done["archived"] == [email["id"]]
    assert done["replies"] == [{
        "email_id": email["id"], "to": email["from"], "to_email": email["from_email"],
        "text": "Received and booked, thank you.",
    }]
    assert done["tracker_rows"][len(case["tracker_rows"]):] == want["rows"]


async def test_duplicate_row_and_duplicate_upload_are_rejected(desk):
    case = load_case("recon-northwind-oct")
    page = await desk.open("/desk/index.html?case=recon-northwind-oct")
    known = case["tracker_rows"][0]
    count = len(case["tracker_rows"])

    # Nothing to upload yet.
    await button(page, "ERP").click()
    await button(page, "Upload").click()
    await expect(status(page)).to_have_text("Choose an export file")

    await button(page, "Sheets").click()
    # Same carrier, month and policy number as a row that is already there.
    await add_row(page, {**known, "agent": "Someone Else"}, premium="1", commission="1")
    await expect(status(page)).to_have_text("Row already exists")
    await expect(textbox(page, "Policy no.")).to_have_value(known["policy_no"])  # the form is kept for a fix
    assert (await context(desk))["sheets"]["tracker_rows"] == count

    # All six fields are needed, and the amounts must be numbers.
    await textbox(page, "Agent").fill("")
    await button(page, "Add row").click()
    await expect(status(page)).not_to_have_text("Row added")
    new = {"carrier": "Northwind Mutual", "month": "2026-10", "policy_no": "NW-48213", "agent": "Maya Okafor"}
    await add_row(page, new, premium="about 1240", commission="155")
    await expect(status(page)).not_to_have_text("Row added")
    assert (await context(desk))["sheets"]["tracker_rows"] == count

    # "1240", "1240.5" and "1,240.50" are all numbers.
    await add_row(page, new, premium="1,240.50", commission="155")
    await expect(status(page)).to_have_text("Row added")
    await add_row(page, {**new, "policy_no": "NW-48377"}, premium="1240", commission="1240.5")
    await expect(status(page)).to_have_text("Row added")
    _, rows = await read_table(page, "Commission tracker")
    assert rows[-2:] == [
        ["Northwind Mutual", "2026-10", "NW-48213", "Maya Okafor", "1,240.50", "155.00"],
        ["Northwind Mutual", "2026-10", "NW-48377", "Maya Okafor", "1,240.00", "1,240.50"],
    ]
    await add_row(page, new, premium="1240.50", commission="155")
    await expect(status(page)).to_have_text("Row already exists")
    assert (await context(desk))["sheets"]["tracker_rows"] == count + 2

    # Export, then export again after one more row: the export of the same name is replaced.
    name = "commissions_nwm_2026-10.csv"
    await dropdown(page, "Export carrier").select_option("Northwind Mutual")
    await dropdown(page, "Export month").select_option("2026-10")
    await button(page, "Export as CSV").click()
    await expect(status(page)).to_have_text(f"Exported {name}")
    await expect(page.get_by_role("listitem")).to_have_text([f"{name} · 2 rows · total 1,395.50"])
    await add_row(page, {**new, "policy_no": "NW-48402"}, premium="915.20", commission="114.40")
    await button(page, "Export as CSV").click()
    await expect(page.get_by_role("listitem")).to_have_text([f"{name} · 3 rows · total 1,509.90"])
    assert (await context(desk))["sheets"]["exports"] == [{"file": name, "rows": 3, "total": 1509.9}]

    # Upload once, then again.
    await button(page, "ERP").click()
    await dropdown(page, "Export file").select_option(name)
    await button(page, "Upload").click()
    await expect(status(page)).to_have_text("Imported 3 rows · total commission 1,509.90")
    await button(page, "Upload").click()
    await expect(status(page)).to_have_text("Already imported")
    await expect(status(page)).to_have_count(1)
    _, batches = await read_table(page, "Import batches")
    assert batches == [[name, "3", "1,509.90", "Imported"]]
    assert (await context(desk))["erp"]["batches"] == [{"file": name, "rows": 3, "total": 1509.9}]


async def test_the_other_sheets_and_erp_screens(desk):
    case = load_case("recon-northwind-oct")
    page = await desk.open("/desk/index.html?case=recon-northwind-oct")

    await button(page, "Sheets").click()
    await button(page, "Disputes log").click()
    header, rows = await read_table(page, "Disputes log")
    assert header == ["Carrier", "Month", "Policy no.", "Issue", "Amount"] and len(rows) == len(case["disputes"])
    await textbox(page, "Dispute carrier").fill("Tessaly General")
    await textbox(page, "Dispute month").fill("2026-09")
    await textbox(page, "Dispute policy no.").fill("TG/22-0458")
    await textbox(page, "Issue").fill("Commission short by one line")
    await textbox(page, "Disputed amount").fill("168.09")
    await button(page, "Log dispute").click()
    await expect(status(page)).to_have_text("Dispute logged")
    _, rows = await read_table(page, "Disputes log")
    assert rows[-1] == ["Tessaly General", "2026-09", "TG/22-0458", "Commission short by one line", "168.09"]
    assert (await context(desk))["sheets"]["sheet"] == "Disputes log"

    await button(page, "Payables schedule").click()
    header, rows = await read_table(page, "Payables schedule")
    assert header == ["Carrier", "Invoice no.", "Amount", "Due date", "Status"] and len(rows) == len(case["payables"])
    await expect(page.get_by_role("main").get_by_role("textbox")).to_have_count(0)  # read only

    await button(page, "ERP").click()
    await button(page, "Payables").click()
    await textbox(page, "Payable carrier").fill("Ironbridge Underwriters")
    await textbox(page, "Invoice no.").fill("INV-20931")
    await textbox(page, "Amount").fill("3,420.00")
    await textbox(page, "Due date").fill("2026-11-20")
    await button(page, "Schedule payment").click()
    await expect(status(page)).to_have_text("Payment scheduled")
    _, rows = await read_table(page, "Scheduled payments")
    assert rows[-1][:4] == ["Ironbridge Underwriters", "INV-20931", "3,420.00", "2026-11-20"]
    assert len(rows) == len(case["scheduled_payments"]) + 1

    await button(page, "Carriers").click()
    header, rows = await read_table(page, "Carriers")
    assert header == ["Name", "Code", "Contact email", "Commission rate"]
    assert [row[:3] for row in rows] == [[c["name"], c["code"], c["email"]] for c in case["carriers"]]
    await textbox(page, "Carrier name").fill("Vantage Pier Insurance")
    await textbox(page, "Carrier code").fill("VPI")
    await textbox(page, "Contact email").fill("statements@vantagepier.example")
    await button(page, "Add carrier").click()
    await expect(status(page)).to_have_text("Carrier added")
    await expect(status(page)).to_have_count(1)
    _, rows = await read_table(page, "Carriers")
    assert rows[-1][:3] == ["Vantage Pier Insurance", "VPI", "statements@vantagepier.example"]
    assert (await context(desk))["erp"]["screen"] == "Carriers"

    # Nothing is lost by switching tools: the sheet and the screen are where they were left.
    await button(page, "Sheets").click()
    await expect(page.get_by_role("table", name="Payables schedule", exact=True)).to_be_visible()
    await button(page, "ERP").click()
    await expect(page.get_by_role("table", name="Carriers", exact=True)).to_be_visible()


@pytest.mark.parametrize("case_id", CASE_IDS)
async def test_every_case_loads_and_holds_its_work_item(desk, case_id):
    case = load_case(case_id)
    email = work_email(case)
    page = await desk.open(f"/desk/index.html?case={case_id}")

    await expect(page.get_by_role("main").get_by_role("button")).to_have_count(len(case["emails"]))
    assert (await context(desk))["sheets"]["tracker_rows"] == len(case["tracker_rows"])
    await button(page, inbox_name(email)).click()
    ctx = await context(desk)
    assert ctx["mail"]["email"]["id"] == case["work_item"]["email_id"]
    assert ctx["mail"]["email"]["attachments"] == [a["filename"] for a in email["attachments"]]

    attachment = email["attachments"][0]
    await button(page, f"Open {attachment['filename']}").click()
    await expect(page.get_by_role("heading", level=3, name=attachment["filename"], exact=True)).to_be_visible()
    badge = {"csv": "CSV", "pdf": "PDF", "scan": "Scan"}[attachment["kind"]]
    await expect(page.get_by_text(badge, exact=True)).to_be_visible()
    # The text is in the DOM whatever the attachment is styled as.
    assert await read_table(page, attachment["filename"]) == (attachment["columns"], attachment["rows"])
    ctx = await context(desk)
    assert ctx["mail"]["attachment"]["kind"] == attachment["kind"]
    assert ctx["mail"]["attachment"]["rows"] == attachment["rows"]

    # The kind of email is never given away, on the page or in the context.
    text = (await page.content()) + json.dumps(ctx)
    for hidden in EMAIL_TYPES | set(SOPS.values()):
        assert hidden not in text
    assert "type" not in ctx["mail"]["email"]

    # The table fits the window at 1280x860.
    box = await page.get_by_role("table", name=attachment["filename"], exact=True).bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 1280


async def test_every_case_file_in_the_folder_loads(desk):
    """All of desk/data, also the cases written by others: the page loads each and finds its work item."""
    paths = sorted(DATA.glob("*.json"))
    assert set(CASE_IDS) <= {path.stem for path in paths}
    for path in paths:
        case = json.loads(path.read_text(encoding="utf-8"))
        assert case["case_id"] == path.stem
        email = next((e for e in case["emails"] if e["id"] == case["work_item"]["email_id"]), None)
        assert email is not None, f"{path.stem}: work item {case['work_item']['email_id']} is not in the inbox"
        page = await desk.open(f"/desk/index.html?case={path.stem}")
        await expect(page.get_by_role("main").get_by_role("button")).to_have_count(len(case["emails"]))
        await button(page, inbox_name(email)).click()
        ctx = await context(desk)
        assert ctx["mail"]["email"]["id"] == email["id"], path.stem
        assert ctx["sheets"]["tracker_rows"] == len(case["tracker_rows"]), path.stem
        for attachment in email["attachments"][:1]:
            await button(page, f"Open {attachment['filename']}").click()
            shown = (await context(desk))["mail"]["attachment"]
            assert shown["columns"] == attachment["columns"] and shown["rows"] == attachment["rows"], path.stem
            box = await page.get_by_role("table", name=attachment["filename"], exact=True).bounding_box()
            assert box["x"] + box["width"] <= 1280, path.stem


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_case_file_follows_the_data_contract(case_id):
    case = load_case(case_id)
    assert set(case) - {"split"} == {"case_id", "company", "today", "carriers", "emails", "tracker_rows", "disputes",
                                     "payables", "scheduled_payments", "work_item"}
    assert case.get("split", "tune") in ("tune", "heldout")
    assert case["case_id"] == case_id
    assert case["company"] == "Harbour Insurance Brokers" and case["today"] == "2026-11-09"

    carriers = {c["name"]: c for c in case["carriers"]}
    assert 8 <= len(carriers) <= 10
    for carrier in case["carriers"]:
        assert set(carrier) == {"name", "code", "email", "rate"}
        assert re.fullmatch(r"[A-Z]{3}", carrier["code"])

    # The inbox: 8 to 10 emails of mixed kinds, each with its own name.
    emails = case["emails"]
    assert 8 <= len(emails) <= 10
    assert len({e["id"] for e in emails}) == len(emails)
    names = [inbox_name(e) for e in emails]
    assert len(set(names)) == len(names)
    for email, name in zip(emails, names):
        assert set(email) == {"id", "from", "from_email", "subject", "received", "unread", "body", "type",
                              "attachments"}
        assert email["type"] in EMAIL_TYPES
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", email["received"])
        assert name.count(" — ") == 1 and len(name) <= 80
        # A name must not be mistaken for a rail button by a loose match.
        assert not re.search(r"mail|sheets|erp", name, re.IGNORECASE)
        # Nor for another email: no name is contained in another one.
        assert [other for other in names if name.lower() in other.lower()] == [name]
        for attachment in email["attachments"]:
            assert set(attachment) == {"filename", "kind", "title_lines", "columns", "rows", "total_line"}
            assert not re.search(r"mail|sheets|erp", attachment["filename"], re.IGNORECASE)
            assert attachment["kind"] in {"csv", "pdf", "scan"}
            assert all(len(row) == len(attachment["columns"]) for row in attachment["rows"])
            assert all(isinstance(cell, str) for row in attachment["rows"] for cell in row)
    kinds = [e["type"] for e in emails]
    assert EMAIL_TYPES <= set(kinds)
    statements = [e for e in emails if e["type"] == "commission_statement"]
    assert len({e["from"] for e in statements}) >= 2
    assert 1 < sum(e["unread"] for e in emails) < len(emails)  # unread does not single out the work item

    # Every statement maps to the standard columns by header synonyms, with a column or two to spare.
    for email in statements:
        attachment = email["attachments"][0]
        rows = standard_rows(email["from"], attachment)
        assert 5 <= len(rows) <= 7
        assert 1 <= len(attachment["columns"]) - 4 <= 2
        assert email["from"] in carriers
    assert len({tuple(e["attachments"][0]["columns"]) for e in statements}) == len(statements)

    assert 10 <= len(case["tracker_rows"]) <= 14
    for row in case["tracker_rows"]:
        assert set(row) == {"carrier", "month", "policy_no", "agent", "premium", "commission"}
        assert re.fullmatch(r"\d{4}-\d{2}", row["month"])
    assert case["disputes"] and case["payables"] and case["scheduled_payments"]

    # The work item.
    work = case["work_item"]
    # "hard" is an extra beyond the contract: set when the email alone does not say what it is.
    assert {"email_id", "sop", "expected"} <= set(work) <= {"email_id", "sop", "expected", "hard"}
    assert work["sop"] == SOPS[case_id]
    email = work_email(case)
    assert work.get("hard", False) is (email["subject"] == "October documents")
    attachment = email["attachments"][0]
    want = work["expected"]
    assert want["reply_to"] == email["from"]
    # "mapping" is an extra too: which header of the attachment holds which value of a row.
    assert set(want["mapping"].values()) <= set(attachment["columns"])
    assert len(want["rows"]) == len(attachment["rows"])
    for row, cells in zip(want["rows"], attachment["rows"]):
        for field_name, column in want["mapping"].items():
            cell = cells[attachment["columns"].index(column)]
            assert row[field_name] == (number(cell) if isinstance(row[field_name], float) else cell)
    if work["sop"] != "commission_reconciliation":
        assert email["type"] == {"premium_invoice": "premium_invoice",
                                 "commission_clawback": "cancellation_notice"}[work["sop"]]
        assert set(want) == {"rows", "reply_to", "mapping"}
        return
    assert email["type"] == "commission_statement"
    assert set(want) == {"rows", "csv", "total_commission", "reply_to", "mapping"}
    assert set(want["mapping"]) == set(SYNONYMS)
    assert want["rows"] == standard_rows(email["from"], attachment)
    month = want["rows"][0]["month"]
    assert want["csv"] == f"commissions_{carriers[email['from']]['code'].lower()}_{month}.csv"
    assert want["total_commission"] == round(sum(r["commission"] for r in want["rows"]), 2)
    # None of these rows is in the tracker yet.
    present = {(r["carrier"], r["month"], r["policy_no"]) for r in case["tracker_rows"]}
    assert not present & {(r["carrier"], r["month"], r["policy_no"]) for r in want["rows"]}


def test_the_cases_differ_where_the_story_needs_them_to():
    cases = {case_id: load_case(case_id) for case_id in CASE_IDS}
    work = {case_id: work_email(case) for case_id, case in cases.items()}
    files = {case_id: email["attachments"][0] for case_id, email in work.items()}

    assert work["recon-northwind-oct"]["subject"] == "October commission statement"
    assert files["recon-northwind-oct"]["kind"] == "csv"
    assert period_of(files["recon-northwind-oct"]) == "2026-10"  # from the file name

    # The main demo case: only the attachment says what it is.
    vague = work["recon-vague-pdf"]
    assert files["recon-vague-pdf"]["kind"] == "pdf"
    for text in (vague["subject"], vague["body"], files["recon-vague-pdf"]["filename"]):
        assert not re.search(r"commission|statement", text, re.IGNORECASE)

    assert files["recon-scan-alt"]["kind"] == "scan"
    assert "Statement period: September 2026" in files["recon-scan-alt"]["title_lines"]
    assert period_of(files["recon-scan-alt"]) == "2026-09"

    invoice = files["invoice-lookalike"]
    assert work["invoice-lookalike"]["subject"] == "October documents" and invoice["kind"] == "pdf"
    assert {"Invoice no.", "Policy no.", "Premium due", "Due date"} <= set(invoice["columns"])
    # The same subject also arrives from a carrier whose attachment is a statement.
    same_subject = [e for e in cases["invoice-lookalike"]["emails"] if e["subject"] == "October documents"]
    assert sorted(e["type"] for e in same_subject) == ["commission_statement", "premium_invoice"]

    assert files["cancellation-lookalike"]["kind"] == "csv"
    assert "clawed back" in work["cancellation-lookalike"]["body"]

    # Statements vary the headers, their order and the way amounts are written.
    statement_files = [files[c] for c in ("recon-northwind-oct", "recon-vague-pdf", "recon-scan-alt")]
    assert len({tuple(f["columns"]) for f in statement_files}) == 3
    assert [f["rows"][0][-2][0] == "$" for f in statement_files] == [False, False, True]
