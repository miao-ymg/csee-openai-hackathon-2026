"""Load the two standalone Fast Forward demo scenarios into Cedarbridge."""
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re

from pypdf import PdfReader

from commission import MONEY, verify_pdf_statement


DATA = Path(__file__).resolve().parents[2] / "data/standalone_scenarios"
CLOSEOUT = "scenario_12"
REFUND = "scenario_13"


def field(text, label):
    return re.search(rf"^{re.escape(label)}:\s*(.+)$", text, re.MULTILINE)[1].strip()


def amount(value):
    return Decimal(value.replace("$", "").replace(",", "").removesuffix(" USD"))


def invoice_record(text, order):
    reference = field(text, "Purchase order")
    if reference != order["id"] or order["supplier"] != text.splitlines()[0] or order["currency"] != field(text, "Currency"):
        raise ValueError("The Harborline invoice and purchase order must describe the same supplier and order.")
    line = re.search(rf"^(.+?)\s+(\d+) h\s+({MONEY})\s+({MONEY})\s*$", text, re.MULTILINE)
    description, hours, rate, line_total = line.groups()
    total = amount(field(text, "Invoice total"))
    if description != order["description"] or total != amount(line_total) or total != int(hours) * amount(rate):
        raise ValueError("The Harborline invoice line and total must agree.")
    return {
        "id": field(text, "Invoice number"), "module": "payables", "party": order["supplier"],
        "reference": reference, "description": description, "due": field(text, "Due date"),
        "amount": f"{total:,.2f}", "status": "Pending review",
        "invoice_hours": int(hours), "invoice_rate": f"{amount(rate):,.2f}",
        "po_hours": order["hours"], "po_rate": f"{Decimal(order['hourly_rate']):,.2f}",
        "po_amount": f"{order['hours'] * Decimal(order['hourly_rate']):,.2f}",
    }


def load_standalone(workspace):
    root = DATA / "harborline-three-document-closeout"
    email = json.loads((root / "email.json").read_text())
    order = json.loads((root / "purchase_order.json").read_text())
    documents = []
    for filename in email["attachments"]:
        path = root / filename
        source = "\n".join(page.extract_text(extraction_mode="layout") for page in PdfReader(path).pages).strip()
        if re.search(r"^Statement number:", source, re.MULTILINE):
            record = {
                "id": field(source, "Statement number"), "module": "reconciliation", "party": source.splitlines()[0],
                "period": datetime.strptime(field(source, "Commission period"), "%B %Y").strftime("%Y-%m"),
                "sheet": {"entries": [], "rows": 0, "total": "0.00", "missing": 0}, "issue": None,
                "proposed_sheet": verify_pdf_statement(source), "revision": 0, "status": "Draft", "activity": [],
            }
        else:
            record = invoice_record(source, order)
        record["source"] = CLOSEOUT
        workspace.records[record["id"]] = record
        workspace.document_files[(CLOSEOUT, filename)] = path
        documents.append({"filename": filename, "record": record["id"], "summary": source})
    workspace.emails[CLOSEOUT] = {
        **email, "id": CLOSEOUT, "subject": "Harborline Three-Document Closeout",
        "record": None, "decision": "quiet", "attachment_summary": None, "documents": documents,
    }

    root = DATA / "damaged-blender-refund-handoff"
    initial = json.loads((root / "initial_state.json").read_text())
    if source := workspace.emails.get(initial["source_scenario_id"]):
        workspace.emails[REFUND] = {
            **source, "id": REFUND, "subject": "Damaged Blender Refund Handoff", "decision": "quiet",
            "attachment_case": source["id"], "refund_handoff": True,
        }
        source["hidden_from_inbox"] = True
        workspace.records[source["record"]]["source"] = REFUND
        workspace.refund_handoff = {**initial["gate"], "templates": root / "draft_templates.json"}


def receipt_matches(text, body, record):
    if not text:
        return False

    printed_order = re.search(r"^Order number\s+#?(\d+)$", text, re.MULTILINE)
    printed_customer = re.search(r"^Customer\s+(.+)$", text, re.MULTILINE)
    printed_total = re.search(rf"^TOTAL PAID\s+({MONEY})$", text, re.MULTILINE)
    return bool(printed_order and printed_order[1] == record["reference"]
                and f"#{record['reference']}" in body
                and printed_customer and printed_customer[1] == record["party"]
                and printed_total and amount(printed_total[1]) == amount(record["amount"])
                and f"${record['amount']}" in body)
